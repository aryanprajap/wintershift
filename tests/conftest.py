import os
from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.rate_limit import api_rate_limiter, auth_rate_limiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402

# Keep automated tests deterministic, free, and independent of external LLM keys
settings.COPILOT_LLM_PROVIDER = ""
settings.COPILOT_API_KEY = ""
settings.ENABLE_BEDROCK_COPILOT = False

TEST_DB_URL = os.environ.get(
    "WINTERSHIFT_TEST_DB_URL",
    f"sqlite:///{Path(__file__).resolve().parent / 'test_wintershift.db'}",
)


@pytest.fixture(scope="session")
def test_engine():
    connect_args = {"check_same_thread": False} if TEST_DB_URL.startswith("sqlite") else {}
    engine = create_engine(TEST_DB_URL, connect_args=connect_args, future=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if TEST_DB_URL.startswith("sqlite:///"):
        db_file = Path(TEST_DB_URL.replace("sqlite:///", ""))
        if db_file.exists():
            db_file.unlink()


@pytest.fixture(scope="function")
def db_session(test_engine):
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


@pytest.fixture(scope="function")
def client(db_session):
    auth_rate_limiter._hits.clear()
    api_rate_limiter._hits.clear()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_manager_and_site(client: TestClient, suffix: str = "a"):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Winter Org {suffix}",
            "industry_type": "construction",
            "full_name": f"Manager {suffix}",
            "email": f"mgr_{suffix}@wintershift.demo",
            "password": "StrongPassword#1",
            "preferred_language": "en",
        },
    )
    assert reg.status_code == 201, reg.text
    tokens = reg.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    site_res = client.post(
        "/api/v1/sites",
        headers=headers,
        json={
            "name": f"North Ridge {suffix}",
            "code": f"NR-{suffix.upper()}",
            "city": "Manali",
            "latitude": 32.2432,
            "longitude": 77.1892,
            "industry_type": "construction",
            "elevation_m": 2100,
        },
    )
    assert site_res.status_code == 201, site_res.text
    return headers, site_res.json()
