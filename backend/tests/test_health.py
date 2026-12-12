from collections.abc import AsyncIterator

from fastapi.testclient import TestClient

from caigou.db.session import get_session
from caigou.main import app


class FakeResult:
    def scalar_one_or_none(self) -> str:
        return "20261212_0001"


class FakeSession:
    async def execute(self, *_: object, **__: object) -> FakeResult:
        return FakeResult()


class EmptyResult:
    def scalar_one_or_none(self) -> None:
        return None


class EmptySession:
    async def execute(self, *_: object, **__: object) -> EmptyResult:
        return EmptyResult()


async def override_session() -> AsyncIterator[FakeSession]:
    yield FakeSession()


async def override_empty_session() -> AsyncIterator[EmptySession]:
    yield EmptySession()


def test_liveness_returns_ok_and_trace_id() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health/live", headers={"X-Trace-Id": "trace-test-1"})

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert set(response.json()) == {"status", "service", "version"}
    assert response.headers["X-Trace-Id"] == "trace-test-1"


def test_readiness_reports_migration_revision() -> None:
    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "revision": "20261212_0001"}


def test_readiness_requires_migration_revision() -> None:
    app.dependency_overrides[get_session] = override_empty_session
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "NOT_READY"
    assert response.json()["traceId"]


def test_not_found_uses_problem_json() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/not-found")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "RESOURCE_NOT_FOUND"
    assert response.json()["traceId"]


def test_openapi_contains_versioned_health_routes() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/health/live" in paths
    assert "/api/v1/health/ready" in paths
