import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.permissions import require_crm_access
from app.db.base import Base
from app.db.session import get_db
from app.db import models  # noqa: F401
from main import app


def run_tests():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            # Confirm that the real authentication dependency is active.
            response = client.get("/api/v1/services")
            assert response.status_code == 401, response.text
            print("PASS: unauthenticated Services access rejected")

            # Isolate business-logic tests from the authentication system.
            app.dependency_overrides[require_crm_access] = lambda: None

            # Create a service.
            response = client.post(
                "/api/v1/services",
                json={
                    "code": "web-basic",
                    "division": "Web Development",
                    "name": "Website Development",
                    "description": "Custom business website development.",
                },
            )
            assert response.status_code == 201, response.text

            service = response.json()
            service_id = service["id"]

            assert service["code"] == "WEB-BASIC"
            assert service["is_active"] is True
            print("PASS: service creation and code normalization")

            # Duplicate service codes must be rejected.
            response = client.post(
                "/api/v1/services",
                json={
                    "code": "WEB-BASIC",
                    "division": "Web Development",
                    "name": "Duplicate Service",
                },
            )
            assert response.status_code == 409, response.text
            print("PASS: duplicate service code protection")

            # Create another service for filtering tests.
            response = client.post(
                "/api/v1/services",
                json={
                    "code": "AI-AUTO",
                    "division": "AI Workflows and Automation",
                    "name": "Workflow Automation",
                },
            )
            assert response.status_code == 201, response.text
            print("PASS: multiple services created")

            # Search by service name.
            response = client.get(
                "/api/v1/services",
                params={"search": "Website"},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["total"] == 1
            assert data["items"][0]["id"] == service_id
            print("PASS: service search")

            # Filter by division.
            response = client.get(
                "/api/v1/services",
                params={"division": "Web Development"},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["total"] == 1
            assert data["items"][0]["division"] == "Web Development"
            print("PASS: division filtering")

            # Retrieve one service.
            response = client.get(f"/api/v1/services/{service_id}")
            assert response.status_code == 200, response.text
            assert response.json()["id"] == service_id
            print("PASS: retrieve service")

            # Update service information.
            response = client.patch(
                f"/api/v1/services/{service_id}",
                json={"name": "Business Website Development"},
            )
            assert response.status_code == 200, response.text
            assert response.json()["name"] == "Business Website Development"
            print("PASS: service update")

            # Deactivate without deleting.
            response = client.patch(
                f"/api/v1/services/{service_id}",
                json={"is_active": False},
            )
            assert response.status_code == 200, response.text
            assert response.json()["is_active"] is False
            print("PASS: service deactivation")

            # Active-only filtering.
            response = client.get(
                "/api/v1/services",
                params={"is_active": True},
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 1
            print("PASS: active service filtering")

            # Confirm deactivated service remains retrievable.
            response = client.get(f"/api/v1/services/{service_id}")
            assert response.status_code == 200, response.text
            assert response.json()["is_active"] is False
            print("PASS: deactivated service preserved")

            # Reactivate service.
            response = client.patch(
                f"/api/v1/services/{service_id}",
                json={"is_active": True},
            )
            assert response.status_code == 200, response.text
            assert response.json()["is_active"] is True
            print("PASS: service reactivation")

            # Missing service.
            response = client.get("/api/v1/services/999999")
            assert response.status_code == 404
            print("PASS: missing service returns 404")

            # Invalid empty update.
            response = client.patch(
                f"/api/v1/services/{service_id}",
                json={},
            )
            assert response.status_code == 422
            print("PASS: empty update rejected")

            print("\nALL SERVICES INTEGRATION TESTS PASSED")

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


if __name__ == "__main__":
    run_tests()
