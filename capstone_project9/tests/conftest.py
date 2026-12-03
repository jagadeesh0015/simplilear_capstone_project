import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as app_module
from app.db.database import get_session, session_scope
from app.db.models import UserRow
from app.main import app
from app.security import create_access_token


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'api.db'}", connect_args={"check_same_thread": False})
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(app_module, "engine", engine)

    def test_session():
        with session_scope(factory) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    try:
        with TestClient(app) as test_client:
            with session_scope(factory) as session:
                user = UserRow(username='fixture-admin', hashed_password='not-a-real-hash', role='admin')
                session.add(user)
                session.flush()
                token = create_access_token(user.id)
            test_client.headers['Authorization'] = f'Bearer {token}'
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()