from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import subprocess
import sys

import jwt
import pytest

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.database import get_session
from app.db.models import UserRow
from app.main import app
from app.security import create_access_token, hash_password
from scripts.seed_users import seed_users, validate_passwords

TEST_PASSWORD = 'isolated-test-password-only'
DEVICE = {'device_id': 'SEC-101', 'name': 'Test Router', 'device_type': 'router',
          'ip_address': '192.168.10.1', 'status': 'online'}


@pytest.fixture(scope='session')
def test_hash():
    return hash_password(TEST_PASSWORD)


@pytest.fixture
def users(client, test_hash):
    with contextmanager(app.dependency_overrides[get_session])() as session:
        admin = UserRow(username='security-admin', hashed_password=test_hash, role='admin')
        viewer = UserRow(username='security-viewer', hashed_password=test_hash, role='viewer')
        session.add_all([admin, viewer])
        session.flush()
        return {'admin': admin.id, 'viewer': viewer.id}


def bearer(user_id):
    return {'Authorization': f'Bearer {create_access_token(user_id)}'}


def test_login_profile_and_generic_failures(client, users):
    response = client.post('/auth/login', json={'username': 'security-viewer', 'password': TEST_PASSWORD})
    assert response.status_code == 200 and response.json()['token_type'] == 'bearer'
    profile = client.get('/auth/me', headers={'Authorization': f"Bearer {response.json()['access_token']}"})
    assert profile.status_code == 200 and profile.json()['role'] == 'viewer'
    assert set(profile.json()) == {'id', 'username', 'role', 'is_active', 'created_at'}
    for username, password in [('security-viewer', 'wrong'), ('missing', 'wrong'), ("' OR 1=1 --", 'wrong')]:
        failure = client.post('/auth/login', json={'username': username, 'password': password})
        assert failure.status_code == 401 and failure.json() == {'detail': 'Invalid credentials'}
        assert failure.headers['WWW-Authenticate'] == 'Bearer'
        assert password not in failure.text
    invalid = client.post('/auth/login', json={'username': '', 'password': 'FAKE-DO-NOT-LOG'})
    assert invalid.status_code == 422 and 'FAKE-DO-NOT-LOG' not in invalid.text


@pytest.mark.parametrize('path', ['/devices', '/devices/summary', '/devices/missing',
                                  '/devices/missing/probe', '/alerts', '/analytics/devices', '/auth/me'])
def test_protected_reads_require_token(client, path):
    response = client.get(path, headers={'Authorization': ''})
    assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Bearer'


def test_invalid_expired_tampered_and_missing_claim_tokens(client, users):
    now = datetime.now(timezone.utc)
    expired = jwt.encode({'sub': str(users['admin']), 'iat': now - timedelta(hours=1),
                          'exp': now - timedelta(minutes=1)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    tampered = jwt.encode({'sub': str(users['admin']), 'iat': now, 'exp': now + timedelta(minutes=1)},
                          'different-test-signing-key-not-valid', algorithm=JWT_ALGORITHM)
    missing_claim = jwt.encode({'sub': str(users['admin']), 'exp': now + timedelta(minutes=1)},
                               JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    huge_id = jwt.encode({'sub': '9' * 100, 'iat': now, 'exp': now + timedelta(minutes=1)},
                         JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    wrong_algorithm = jwt.encode({'sub': str(users['admin']), 'iat': now, 'exp': now + timedelta(minutes=1)},
                                 JWT_SECRET_KEY, algorithm='HS512')
    for token in ('malformed', expired, tampered, missing_claim, huge_id, wrong_algorithm):
        response = client.get('/devices', headers={'Authorization': f'Bearer {token}'})
        assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Bearer'


def test_viewer_reads_and_admin_writes(client, users):
    admin_headers = bearer(users['admin'])
    viewer_headers = bearer(users['viewer'])
    assert client.post('/devices', json=DEVICE, headers=admin_headers).status_code == 201
    for path in ['/devices', '/devices/summary', '/devices/SEC-101', '/devices/SEC-101/probe',
                 '/alerts', '/analytics/devices']:
        assert client.get(path, headers=viewer_headers).status_code == 200
    assert client.post('/devices', json={**DEVICE, 'device_id': 'SEC-102'}, headers=viewer_headers).status_code == 403
    assert client.patch('/devices/SEC-101/status', json={'status': 'offline'}, headers=viewer_headers).status_code == 403
    assert client.patch('/devices/SEC-101/status', json={'status': 'offline'}, headers=admin_headers).status_code == 200
    assert len(client.get('/alerts', headers=viewer_headers).json()) == 1
    assert client.get('/devices/SEC-101', headers=viewer_headers).json()['status'] == 'offline'


def test_inactive_deleted_users_and_current_role(client, users):
    headers = bearer(users['admin'])
    with contextmanager(app.dependency_overrides[get_session])() as session:
        user = session.get(UserRow, users['admin'])
        user.role = 'viewer'
    assert client.post('/devices', json=DEVICE, headers=headers).status_code == 403
    with contextmanager(app.dependency_overrides[get_session])() as session:
        session.get(UserRow, users['admin']).is_active = False
    assert client.get('/devices', headers=headers).status_code == 401
    with contextmanager(app.dependency_overrides[get_session])() as session:
        session.delete(session.get(UserRow, users['admin']))
    assert client.get('/devices', headers=headers).status_code == 401


def test_public_routes_security_headers_and_cors(client):
    for path in ['/health', '/docs', '/openapi.json']:
        response = client.get(path, headers={'Authorization': ''})
        assert response.status_code == 200
        assert response.headers['X-Content-Type-Options'] == 'nosniff'
        assert response.headers['X-Frame-Options'] == 'DENY'
        assert response.headers['Referrer-Policy'] == 'strict-origin-when-cross-origin'
    response = client.get('/devices', headers={'Authorization': ''})
    assert response.status_code == 401 and response.headers['X-Frame-Options'] == 'DENY'
    for origin in ['http://localhost:5173', 'http://127.0.0.1:5173']:
        response = client.options('/devices', headers={
            'Origin': origin, 'Access-Control-Request-Method': 'GET',
            'Access-Control-Request-Headers': 'authorization',
        })
        assert response.status_code == 200 and response.headers['Access-Control-Allow-Origin'] == origin
        assert response.headers['X-Content-Type-Options'] == 'nosniff'
    denied = client.options('/devices', headers={'Origin': 'http://evil.example', 'Access-Control-Request-Method': 'GET'})
    assert denied.status_code == 400 and 'Access-Control-Allow-Origin' not in denied.headers


def test_malformed_password_hash_fails_safely(client):
    response = client.post('/auth/login', json={'username': 'fixture-admin', 'password': TEST_PASSWORD})
    assert response.status_code == 401 and response.json() == {'detail': 'Invalid credentials'}


def test_validation_errors_do_not_echo_submitted_values(client):
    response = client.post('/devices', json={**DEVICE, 'device_type': 'FAKE-DO-NOT-LOG'})
    assert response.status_code == 422 and 'FAKE-DO-NOT-LOG' not in response.text
    assert response.json()['detail'][0]['loc'] == ['body', 'device_type']


def test_placeholder_signing_secret_is_rejected():
    environment = {**os.environ, 'JWT_SECRET_KEY': 'replace-with-a-private-random-secret-at-least-32-characters'}
    result = subprocess.run([sys.executable, '-c', 'import app.config'], env=environment,
                            capture_output=True, text=True, check=False)
    assert result.returncode != 0
    assert 'Configure a private JWT_SECRET_KEY' in result.stderr


def test_seed_users_is_idempotent_and_preserves_existing(client, test_hash):
    with contextmanager(app.dependency_overrides[get_session])() as session:
        existing = UserRow(username='admin', hashed_password=test_hash, role='viewer', is_active=False)
        session.add(existing)
    with contextmanager(app.dependency_overrides[get_session])() as session:
        assert seed_users(session, 'local-admin-test-password', 'local-viewer-test-password') == (1, 1)
    with contextmanager(app.dependency_overrides[get_session])() as session:
        assert seed_users(session, 'different-admin-test-password', 'different-viewer-test-password') == (0, 2)
        existing = session.query(UserRow).filter_by(username='admin').one()
        viewer = session.query(UserRow).filter_by(username='viewer').one()
        assert existing.hashed_password == test_hash and existing.role == 'viewer' and not existing.is_active
        assert viewer.role == 'viewer' and viewer.is_active and viewer.hashed_password.startswith('$argon2')


def test_seeded_users_can_log_in_with_their_roles(client):
    admin_password = 'local-admin-test-password'
    viewer_password = 'local-viewer-test-password'
    with contextmanager(app.dependency_overrides[get_session])() as session:
        assert seed_users(session, admin_password, viewer_password) == (2, 0)
    with contextmanager(app.dependency_overrides[get_session])() as session:
        assert seed_users(session, admin_password, viewer_password) == (0, 2)
    for username, password, role in [('admin', admin_password, 'admin'), ('viewer', viewer_password, 'viewer')]:
        login = client.post('/auth/login', json={'username': username, 'password': password})
        assert login.status_code == 200
        profile = client.get('/auth/me', headers={'Authorization': f"Bearer {login.json()['access_token']}"})
        assert profile.status_code == 200 and profile.json()['role'] == role
        assert 'hashed_password' not in profile.json()


@pytest.mark.parametrize('admin,viewer', [('', 'a-long-test-password'), ('a-long-test-password', ''),
                                          ('same-test-password', 'same-test-password'),
                                          ('replace-with-local-password', 'another-long-password')])
def test_seed_rejects_missing_or_unsafe_passwords(admin, viewer):
    with pytest.raises(ValueError):
        validate_passwords(admin, viewer)