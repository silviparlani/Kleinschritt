"""Local preview or authenticated, owner-scoped Firebase application."""
import os
from pathlib import Path
import secrets
from urllib.parse import urlparse
from starlette.concurrency import run_in_threadpool
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, Request, Depends, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tools.compile_unit import ROOT
from tools.curriculum import InvalidCurriculum
from backend.app.service import AppError, LearningService
from backend.app.store import PreviewStore
from backend.app.settings import Settings
from backend.app.firebase_runtime import FirebaseRuntime, SESSION_SECONDS, SESSION_COOKIE, CSRF_COOKIE, csrf_matches
from backend.app.firestore_store import StoreConflict
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPICallError


class SessionLoginRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    idToken: str = Field(min_length=1, max_length=10000)


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    requestId: UUID
    regenerate: bool = False
    topicId: str | None = Field(default=None, max_length=160)
    level: Literal['A1', 'A2', 'B1'] = 'A1'


class CompleteIntroductionRequest(PlanRequest):
    lessonId: UUID


class IntroductionQuestionRequest(CompleteIntroductionRequest):
    question: str = Field(min_length=1, max_length=1200)


class ChangeRequest(PlanRequest):
    expectedVersion: int = Field(ge=1)
    draft: str = Field(default='', max_length=4000)
    opportunityId: str | None = Field(default=None, max_length=80)
    answers: dict[str, str] = Field(default_factory=dict, max_length=6)
    audioBase64: str | None = Field(default=None, max_length=8_000_000)
    audioMimeType: str | None = Field(default=None, max_length=40)

    @field_validator('answers')
    @classmethod
    def bound_answers(cls, value):
        if any(len(k) > 40 or len(v) > 2000 for k, v in value.items()):
            raise ValueError('Answer is too long')
        return value

    @field_validator('audioMimeType')
    @classmethod
    def bound_audio_type(cls, value):
        allowed = {'audio/webm', 'audio/mp4', 'audio/ogg', 'audio/wav', 'audio/mpeg'}
        if value is not None and value not in allowed:
            raise ValueError('Unsupported audio format')
        return value


def create_app(path=None, now=None, testing=False, settings=None, runtime=None):
    settings = settings or (Settings() if testing else Settings.load())
    settings.validate()
    cloud = runtime or (FirebaseRuntime(settings) if settings.cloud else None)
    service = None if settings.cloud else LearningService(PreviewStore(path or os.environ.get('GERMAN_PREVIEW_DB') or ROOT / '.local/preview.sqlite3'), now)
    app = FastAPI(title='Kleinschritt', docs_url='/api/docs' if testing else None, redoc_url=None)
    app.state.service, app.state.runtime, app.state.settings = service, cloud, settings
    hosts = ({urlparse(settings.base_url).hostname} if settings.cloud else {'127.0.0.1', 'localhost', '::1'}) | ({'testserver'} if testing else set())
    origins = {settings.base_url} if settings.cloud else {f'http://{host}:{port}' for host in ('127.0.0.1', 'localhost') for port in (5173, 8765)}
    if testing:
        origins.add('http://testserver')
    public_api = {'/api/health', '/api/auth/session', '/api/auth/session-login', '/api/auth/logout'}

    def request_service(request: Request):
        return cloud.service(request.state.identity['uid']) if settings.cloud else service

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        host = request.url.hostname
        if host not in hosts:
            return JSONResponse({'code': 'LOCAL_ONLY', 'safeMessage': 'Open the configured app address to continue.'}, status_code=403)
        if request.headers.get('sec-fetch-site') == 'cross-site':
            return JSONResponse({'code': 'ORIGIN_DENIED', 'safeMessage': 'Open the app directly to continue.'}, status_code=403)
        origin = request.headers.get('origin')
        if origin and origin not in origins:
            return JSONResponse({'code': 'ORIGIN_DENIED', 'safeMessage': 'Open the app directly to continue.'}, status_code=403)
        if request.method in {'POST', 'PATCH', 'DELETE'}:
            if request.headers.get('x-learning-request') != '1':
                return JSONResponse({'code': 'REQUEST_DENIED', 'safeMessage': 'Reload the app before trying again.'}, status_code=403)
            try:
                limit = 8_500_000 if request.url.path.endswith('/submit') else 12000
                too_large = int(request.headers.get('content-length', '0')) > limit
            except ValueError:
                too_large = True
            if too_large:
                return JSONResponse({'code': 'TOO_LARGE', 'safeMessage': 'Please use a shorter answer.'}, status_code=413)
        if settings.cloud and request.method in {'POST', 'PATCH', 'DELETE'}:
            if origin not in origins or not csrf_matches(request.cookies.get(CSRF_COOKIE), request.headers.get('x-csrf-token')):
                return JSONResponse({'code': 'CSRF_DENIED', 'safeMessage': 'Reload the app before trying again.'}, status_code=403)
        if settings.cloud and request.url.path.startswith('/api/') and request.url.path not in public_api:
            try:
                request.state.identity = await run_in_threadpool(cloud.verify, request.cookies.get(SESSION_COOKIE))
            except AppError as error:
                return JSONResponse({'code': error.code, 'safeMessage': error.message}, status_code=error.status)
            except (FirebaseError, GoogleAPICallError):
                return JSONResponse({'code': 'SERVICE_UNAVAILABLE', 'safeMessage': 'Sign-in is temporarily unavailable. Please try again.'}, status_code=503)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.exception_handler(AppError)
    async def application_error(request, error):
        return JSONResponse({'code': error.code, 'safeMessage': error.message, 'retryable': False}, status_code=error.status)

    @app.exception_handler(InvalidCurriculum)
    async def invalid_answer(request, error):
        return JSONResponse({'code': 'INVALID_ANSWER', 'safeMessage': 'That answer format was not recognised. Please try again.'}, status_code=422)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        # FastAPI's default validation body can echo raw learner input.
        return JSONResponse({'code': 'INVALID_REQUEST', 'safeMessage': 'The request was incomplete. Reload the lesson and try again.'}, status_code=422)

    @app.exception_handler(StoreConflict)
    async def storage_conflict(request, error):
        return JSONResponse({'code': 'STORE_CONFLICT', 'safeMessage': 'Progress changed in another request. Please retry.', 'retryable': True}, status_code=409)

    @app.exception_handler(GoogleAPICallError)
    @app.exception_handler(FirebaseError)
    async def provider_failure(request, error):
        return JSONResponse({'code': 'SERVICE_UNAVAILABLE', 'safeMessage': 'The account service is temporarily unavailable. Please try again.'}, status_code=503)

    @app.get('/api/auth/session')
    def session(request: Request, response: Response):
        if not settings.cloud:
            return {'mode': 'local-preview', 'authenticated': True, 'user': None}
        csrf = request.cookies.get(CSRF_COOKIE)
        if not csrf or len(csrf) != 64:
            csrf = secrets.token_hex(32)
        response.set_cookie(CSRF_COOKIE, csrf, max_age=SESSION_SECONDS, httponly=True,
                            secure=settings.secure_cookies, samesite='strict', path='/')
        user = None
        if request.cookies.get(SESSION_COOKIE):
            try:
                user = cloud.verify(request.cookies[SESSION_COOKIE])
            except AppError:
                pass
        return {'mode': settings.mode, 'authenticated': user is not None, 'user': user,
                'csrfToken': csrf, 'firebase': settings.firebase_config,
                'authEmulatorUrl': 'http://' + settings.auth_emulator if settings.mode == 'firebase-emulator' else None}

    @app.post('/api/auth/session-login')
    def session_login(body: SessionLoginRequest, response: Response):
        if not settings.cloud:
            raise AppError('LOCAL_PREVIEW', 'Sign-in is not configured in the local preview.', 409)
        cookie, user = cloud.login(body.idToken)
        response.set_cookie(SESSION_COOKIE, cookie, max_age=SESSION_SECONDS, httponly=True,
                            secure=settings.secure_cookies, samesite='strict', path='/')
        return {'authenticated': True, 'user': user}

    @app.post('/api/auth/logout')
    def logout(request: Request, response: Response):
        if settings.cloud:
            cloud.logout(request.cookies.get(SESSION_COOKIE))
        response.delete_cookie(SESSION_COOKIE, path='/', secure=settings.secure_cookies, httponly=True, samesite='strict')
        return {'authenticated': False}

    @app.get('/api/health')
    def health():
        return {'ok': True, 'mode': settings.mode, 'storage': 'firestore' if settings.cloud else 'sqlite'}

    @app.get('/api/home')
    def home(service=Depends(request_service)):
        return service.home()

    @app.get('/api/course')
    def course(service=Depends(request_service)):
        return service.course_view()

    @app.get('/api/topics/{topic_id}/introduction')
    def introduction(topic_id: str, service=Depends(request_service)):
        return service.introduction(topic_id)

    @app.post('/api/topics/{topic_id}/introduction/prepare')
    def prepare_introduction(topic_id: str, body: PlanRequest, service=Depends(request_service)):
        return service.prepare_introduction(topic_id, body.model_dump(mode='json'))

    @app.post('/api/topics/{topic_id}/introduction/complete')
    def complete_introduction(topic_id: str, body: CompleteIntroductionRequest, service=Depends(request_service)):
        return service.complete_introduction(topic_id, body.model_dump(mode='json'))

    @app.post('/api/topics/{topic_id}/introduction/ask')
    def ask_introduction(topic_id: str, body: IntroductionQuestionRequest, service=Depends(request_service)):
        return service.ask_introduction(topic_id, body.model_dump(mode='json'))

    @app.post('/api/topics/{topic_id}/practice/plan')
    def topic_practice(topic_id: str, body: PlanRequest, service=Depends(request_service)):
        payload = body.model_dump(mode='json')
        payload['topicId'] = topic_id
        return service.mutate('plan-reading', payload)

    @app.post('/api/topics/{topic_id}/mastery-test/plan')
    def mastery_test(topic_id: str, body: PlanRequest, service=Depends(request_service)):
        payload = body.model_dump(mode='json'); payload['topicId'] = topic_id
        return service.mutate('plan-mastery', payload)

    @app.get('/api/progress')
    def progress(service=Depends(request_service)):
        return service.progress()

    @app.get('/api/concepts')
    def concepts(service=Depends(request_service)):
        return {'vocabulary': service.spec['lexicon'],
                'grammar': [{'id': t['id'], 'title': t['label'], 'description': t['scope']}
                            for t in service.spec['targets'] if t['id'] in {'present-ich', 'present-other', 'question', 'statement', 'reference'}],
                'note': 'Reference material. Browsing does not award progress.'}

    @app.post('/api/lessons/plan')
    def plan(body: PlanRequest, service=Depends(request_service)):
        return service.mutate('plan', body.model_dump(mode='json'))

    @app.post('/api/reading/plan')
    def reading_plan(body: PlanRequest, service=Depends(request_service)):
        return service.mutate('plan-reading', body.model_dump(mode='json'))

    @app.post('/api/practice/{skill}/plan')
    def skill_plan(skill: Literal['listening', 'writing', 'speaking', 'vocabulary'], body: PlanRequest,
                   service=Depends(request_service)):
        return service.plan_skill(skill, body.model_dump(mode='json'))

    @app.get('/api/blocks/{bid}')
    def block(bid: UUID, service=Depends(request_service)):
        return service.block(str(bid))

    @app.post('/api/blocks/{bid}/{operation}')
    def change(bid: UUID, operation: Literal['advance', 'submit', 'hint', 'pause', 'finish', 'continue', 'smaller', 'resume'], body: ChangeRequest, service=Depends(request_service)):
        return service.mutate(operation, body.model_dump(mode='json'), str(bid))

    dist = ROOT / 'frontend/dist'
    if (dist / 'assets').is_dir():
        app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

    @app.get('/{path:path}')
    def frontend(path: str):
        if path.startswith('api/'):
            return JSONResponse({'code': 'NOT_FOUND', 'safeMessage': 'This endpoint is not available.'}, status_code=404)
        if path in {'manifest.webmanifest', 'icon.svg', 'apple-touch-icon.png', 'icon-192.png', 'icon-512.png'} and (dist / path).is_file():
            return FileResponse(dist / path)
        if not (dist / 'index.html').is_file():
            return JSONResponse({'message': 'Build the frontend or open the Vite development preview.'}, status_code=503)
        return FileResponse(dist / 'index.html')

    return app


# --factory avoids creating a database simply by importing this module in tests.
