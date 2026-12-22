from pathlib import Path as FilePath
import sys

sys.path.insert(0, str(FilePath(__file__).resolve().parents[1]))

from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main
from app.db.base import Base
from app.db.session import get_db
from app.core.permissions import get_current_user, require_crm_access


# Load all registered SQLAlchemy models.
import app.db.models  # noqa: F401
import app.modules.crm.models  # noqa: F401


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSession = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)

Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


main.app.dependency_overrides[get_db] = override_get_db

fake_user = SimpleNamespace(id=1)


def override_user():
    return fake_user


try:
    with TestClient(main.app) as client:

        # 1. Verify protected CRM endpoints reject anonymous access.
        response = client.get("/api/v1/crm/leads")
        assert response.status_code == 401, response.text
        print("PASS: unauthenticated access rejected")

        # Use a test identity for isolated integration testing.
        main.app.dependency_overrides[get_current_user] = override_user
        main.app.dependency_overrides[require_crm_access] = override_user

        # 2. Create a lead.
        response = client.post(
            "/api/v1/crm/leads",
            json={
                "first_name": "Integration",
                "last_name": "Test",
                "email": "integration@example.com",
                "source": "integration_test",
            },
        )
        assert response.status_code == 201, response.text
        lead = response.json()
        lead_id = lead["id"]
        print("PASS: lead creation")

        # 3. Create an inquiry associated with the lead.
        response = client.post(
            "/api/v1/crm/inquiries",
            json={
                "lead_id": lead_id,
                "subject": "Integration test inquiry",
                "message": "Testing inquiry creation.",
            },
        )
        assert response.status_code == 201, response.text
        inquiry_id = response.json()["id"]
        print("PASS: inquiry creation")

        # 4. Reject an inquiry with no associated contact.
        response = client.post(
            "/api/v1/crm/inquiries",
            json={
                "subject": "Invalid inquiry",
                "message": "This has no contact.",
            },
        )
        assert response.status_code == 422, response.text
        print("PASS: inquiry contact validation")

        # 5. Create an interaction.
        response = client.post(
            "/api/v1/crm/interactions",
            json={
                "lead_id": lead_id,
                "inquiry_id": inquiry_id,
                "interaction_type": "note",
                "body": "Integration test interaction.",
            },
        )
        assert response.status_code == 201, response.text
        interaction_id = response.json()["id"]
        print("PASS: interaction creation")

        # 6. Convert the lead into a client.
        response = client.post(
            f"/api/v1/crm/leads/{lead_id}/convert"
        )
        assert response.status_code == 201, response.text
        converted_client = response.json()
        client_id = converted_client["id"]
        assert converted_client["converted_from_lead_id"] == lead_id
        print("PASS: lead conversion")

        # 7. Verify duplicate conversion is rejected.
        response = client.post(
            f"/api/v1/crm/leads/{lead_id}/convert"
        )
        assert response.status_code == 409, response.text
        print("PASS: duplicate conversion protection")

        # 8. Verify inquiry and interaction relationships were preserved.
        response = client.get(
            f"/api/v1/crm/inquiries/{inquiry_id}"
        )
        assert response.status_code == 200, response.text
        assert response.json()["client_id"] == client_id

        response = client.get(
            f"/api/v1/crm/interactions/{interaction_id}"
        )
        assert response.status_code == 200, response.text
        assert response.json()["client_id"] == client_id
        print("PASS: CRM relationships preserved")

        # 9. Verify the client is retrievable.
        response = client.get(
            f"/api/v1/crm/clients/{client_id}"
        )
        assert response.status_code == 200, response.text
        print("PASS: client retrieval")

        print("\nALL CRM INTEGRATION TESTS PASSED")

finally:
    main.app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
