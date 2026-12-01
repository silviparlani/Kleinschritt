"""Firebase identity, server sessions and per-account learning services."""
import hashlib
import json
import secrets
import time
from datetime import datetime, timedelta, timezone
from threading import Lock

import firebase_admin
from firebase_admin import auth, credentials, firestore
from google.auth.credentials import AnonymousCredentials

from backend.app.firestore_store import FirestoreStore
from backend.app.service import AppError, LearningService

SESSION_SECONDS = 5 * 24 * 60 * 60
SESSION_COOKIE = 'ks_session'
CSRF_COOKIE = 'ks_csrf'


class EmulatorCredentials(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()


class FirebaseRuntime:
    def __init__(self, settings):
        self.settings = settings
        if settings.mode == 'firebase-emulator':
            import os
            os.environ['FIREBASE_AUTH_EMULATOR_HOST'] = settings.auth_emulator
            os.environ['FIRESTORE_EMULATOR_HOST'] = settings.firestore_emulator
            credential = EmulatorCredentials()
        elif settings.credentials_json:
            try:
                credential = credentials.Certificate(json.loads(settings.credentials_json))
            except (TypeError, ValueError) as error:
                raise ValueError('FIREBASE_SERVICE_ACCOUNT_JSON must contain one valid service-account JSON object.') from error
            if credential.project_id != settings.project_id:
                raise ValueError('Service-account project must match the selected Firebase project.')
        elif settings.credentials_path:
            credential = credentials.Certificate(settings.credentials_path)
            if credential.project_id != settings.project_id:
                raise ValueError('Service-account project must match the selected Firebase project.')
        else:
            credential = credentials.ApplicationDefault()
        name = 'kleinschritt-' + hashlib.sha256((settings.mode + settings.project_id).encode()).hexdigest()[:16]
        try:
            self.app = firebase_admin.get_app(name)
        except ValueError:
            self.app = firebase_admin.initialize_app(credential, {'projectId': settings.project_id}, name=name)
        self.client = firestore.client(self.app)
        self.services, self.lock = {}, Lock()

    def permitted(self, claims):
        uid = claims.get('uid') or claims.get('sub')
        email = str(claims.get('email', '')).casefold()
        if not isinstance(uid, str) or not uid or '/' in uid or len(uid) > 128:
            raise AppError('SIGN_IN_REQUIRED', 'Please sign in again.', 401)
        if claims.get('email_verified') is not True:
            raise AppError('EMAIL_UNVERIFIED', 'Verify your email before signing in.', 403)
        if uid not in self.settings.allowed_uids and email not in self.settings.allowed_emails:
            raise AppError('ACCOUNT_NOT_ALLOWED', 'This account is not enabled for Kleinschritt.', 403)
        return {'uid': uid, 'email': email}

    def session_reference(self, cookie):
        return self.client.collection('kleinschrittSessions').document(hashlib.sha256(cookie.encode()).hexdigest())

    def login(self, token):
        try:
            claims = auth.verify_id_token(token, app=self.app, check_revoked=True)
            identity = self.permitted(claims)
            auth_time = claims.get('auth_time', 0)
            if not isinstance(auth_time, (int, float)) or not -60 <= time.time() - auth_time <= 300:
                raise AppError('RECENT_SIGN_IN_REQUIRED', 'Please sign in again to start a fresh session.', 401)
            cookie = auth.create_session_cookie(token, expires_in=timedelta(seconds=SESSION_SECONDS), app=self.app)
        except AppError:
            raise
        except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError, auth.UserNotFoundError):
            raise AppError('SIGN_IN_REQUIRED', 'Sign-in could not be verified. Please try again.', 401) from None
        self.session_reference(cookie).set({'uid': identity['uid'],
            'expiresAt': (datetime.now(timezone.utc) + timedelta(seconds=SESSION_SECONDS)).isoformat()})
        return cookie, identity

    def verify(self, cookie):
        if not cookie or len(cookie) > 10000:
            raise AppError('SIGN_IN_REQUIRED', 'Sign in to continue.', 401)
        try:
            claims = auth.verify_session_cookie(cookie, check_revoked=True, app=self.app)
            identity = self.permitted(claims)
        except AppError:
            raise
        except (ValueError, auth.InvalidSessionCookieError, auth.RevokedSessionCookieError, auth.UserDisabledError, auth.UserNotFoundError):
            raise AppError('SIGN_IN_REQUIRED', 'Your session ended. Please sign in again.', 401) from None
        record = self.session_reference(cookie).get().to_dict()
        if not record or record['uid'] != identity['uid'] or datetime.fromisoformat(record['expiresAt']) <= datetime.now(timezone.utc):
            raise AppError('SIGN_IN_REQUIRED', 'Your session ended. Please sign in again.', 401)
        return identity

    def logout(self, cookie):
        if cookie:
            self.session_reference(cookie).delete()

    def service(self, uid):
        with self.lock:
            if uid not in self.services:
                self.services[uid] = LearningService(FirestoreStore(self.client, uid), owner_id=uid)
            return self.services[uid]


def csrf_matches(cookie, header):
    return bool(cookie and header and len(cookie) == 64 and secrets.compare_digest(cookie, header))
