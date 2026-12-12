import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.database.session import Base, get_db
from app.main import app
from app.models import User


@pytest.fixture()
def db_session_factory():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Seed an admin user for authenticated admin test requests
    db = TestingSession()
    try:
        admin = User(
            email="admin@schedulix.edu",
            full_name="Test Admin",
            password_hash=hash_password("TestAdmin#123"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
    finally:
        db.close()

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSession
    app.dependency_overrides.clear()


@pytest.fixture()
def anon_client(db_session_factory):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def client(db_session_factory):
    with TestClient(app) as test_client:
        login_res = test_client.post(
            "/api/auth/login",
            json={
                "email": "admin@schedulix.edu",
                "password": "TestAdmin#123",
                "expected_role": "admin",
            },
        )
        assert login_res.status_code == 200, login_res.text
        token = login_res.json()["access_token"]
        test_client.headers.update({"Authorization": f"Bearer {token}"})
        yield test_client
