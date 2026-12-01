"""Explicit local/cloud configuration. Never expose server secrets in bootstrap."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlparse

from tools.compile_unit import ROOT


def environment_values():
    values = {}
    path = ROOT / '.env.local'
    if path.exists():
        for line in path.read_text().splitlines():
            key, separator, value = line.strip().partition('=')
            if separator and not key.startswith('#'):
                values[key] = value.strip().strip('\"\'')
    values.update(os.environ)
    return values


@dataclass
class Settings:
    mode: str = 'local-preview'
    base_url: str = 'http://127.0.0.1:8765'
    project_id: str = ''
    firebase_config: dict = field(default_factory=dict)
    allowed_emails: frozenset = frozenset()
    allowed_uids: frozenset = frozenset()
    credentials_path: str = ''
    credentials_json: str = ''
    auth_emulator: str = ''
    firestore_emulator: str = ''

    @property
    def cloud(self):
        return self.mode in {'firebase', 'firebase-emulator'}

    @property
    def secure_cookies(self):
        return self.base_url.startswith('https://')

    @classmethod
    def load(cls):
        env = environment_values()
        project = env.get('FIREBASE_PROJECT_ID', '')
        settings = cls(mode=env.get('APP_MODE', 'local-preview'),
            base_url=env.get('APP_BASE_URL', 'http://127.0.0.1:8765').rstrip('/'), project_id=project,
            firebase_config={'projectId': project, 'apiKey': env.get('FIREBASE_WEB_API_KEY', ''),
                             'authDomain': env.get('FIREBASE_AUTH_DOMAIN', ''), 'appId': env.get('FIREBASE_WEB_APP_ID', '')},
            allowed_emails=frozenset(x.strip().casefold() for x in env.get('FIREBASE_ALLOWED_EMAILS', '').split(',') if x.strip()),
            allowed_uids=frozenset(x.strip() for x in env.get('FIREBASE_ALLOWED_UIDS', '').split(',') if x.strip()),
            credentials_path=env.get('GOOGLE_APPLICATION_CREDENTIALS', ''),
            credentials_json=env.get('FIREBASE_SERVICE_ACCOUNT_JSON', ''),
            auth_emulator=env.get('FIREBASE_AUTH_EMULATOR_HOST', ''),
            firestore_emulator=env.get('FIRESTORE_EMULATOR_HOST', ''))
        settings.validate()
        return settings

    def validate(self):
        if self.mode not in {'local-preview', 'firebase', 'firebase-emulator'}:
            raise ValueError('APP_MODE must be local-preview, firebase, or firebase-emulator.')
        url = urlparse(self.base_url)
        if url.scheme not in {'http', 'https'} or not url.hostname or url.path or url.username or url.query or url.fragment:
            raise ValueError('APP_BASE_URL must be an origin without a path.')
        local = url.hostname in {'127.0.0.1', 'localhost', '::1'}
        if not local and not self.secure_cookies:
            raise ValueError('Remote hosting requires HTTPS.')
        if self.cloud:
            if not self.project_id or any(not self.firebase_config.get(k) for k in ('apiKey', 'authDomain', 'projectId', 'appId')):
                raise ValueError('Complete the separate Firebase project configuration first.')
            if self.firebase_config['projectId'] != self.project_id:
                raise ValueError('Firebase project IDs must match.')
            if not (self.allowed_emails or self.allowed_uids):
                raise ValueError('Set the learner email or UID allowlist first.')
        if self.mode == 'firebase' and (self.auth_emulator or self.firestore_emulator):
            raise ValueError('Emulator credentials cannot be used in Firebase cloud mode.')
        if self.mode == 'firebase-emulator':
            if not local or not self.project_id.startswith('demo-'):
                raise ValueError('Emulator mode requires a demo- project and localhost.')
            for endpoint in (self.auth_emulator, self.firestore_emulator):
                parsed = urlparse('http://' + endpoint)
                if parsed.hostname not in {'127.0.0.1', 'localhost'} or not parsed.port or parsed.path:
                    raise ValueError('Set both emulators to loopback host:port addresses.')
