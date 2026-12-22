import sys
from pathlib import Path
from decimal import Decimal

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.permissions import get_current_user
from app.db.base import Base
import app.db.models  # noqa: F401
from app.db.session import get_db
from app.modules.crm.models import Client
from app.modules.identity.models import User
from app.modules.organizations.models import Organization, OrganizationMembership
from main import app


def run_tests():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=engine)
    db = TestingSession()

    try:
        owner = User(
            full_name="ZAPTRUV Projects Owner",
            email="projects-owner@example.test",
            account_status="active",
            email_verified=True,
            is_active=True,
        )
        outsider = User(
            full_name="ZAPTRUV Projects Outsider",
            email="projects-outsider@example.test",
            account_status="active",
            email_verified=True,
            is_active=True,
        )
        db.add_all([owner, outsider])
        db.flush()

        organization = Organization(
            name="ZAPTRUV Test Organization",
            slug="zaptruv-projects-test",
            status="active",
        )
        other_organization = Organization(
            name="Other Test Organization",
            slug="other-projects-test",
            status="active",
        )
        db.add_all([organization, other_organization])
        db.flush()

        membership = OrganizationMembership(
            organization_id=organization.id,
            user_id=owner.id,
            member_type="staff",
            status="active",
        )
        db.add(membership)

        client = Client(
            first_name="Grace",
            last_name="Wanjiku",
            email="grace-projects@example.test",
            company_name="Grace Enterprises",
        )
        db.add(client)
        db.commit()

        owner_id = owner.id
        outsider_id = outsider.id
        organization_id = organization.id
        other_organization_id = other_organization.id
        client_id = client.id

    finally:
        db.close()

    current_user_id = {"value": owner_id}

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    def override_current_user():
        session = TestingSession()
        try:
            return session.get(User, current_user_id["value"])
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:

            # 1. Authentication protection
            response = test_client.get(
                f"/api/v1/projects?organization_id={organization_id}"
            )
            assert response.status_code == 401, response.text
            print("PASS: unauthenticated Projects access rejected")

            app.dependency_overrides[get_current_user] = override_current_user

            # 2. Reject a user without organization membership
            current_user_id["value"] = outsider_id
            response = test_client.get(
                f"/api/v1/projects?organization_id={organization_id}"
            )
            assert response.status_code == 403, response.text
            print("PASS: non-member organization access rejected")

            # Switch to the active organization member.
            current_user_id["value"] = owner_id

            # 3. Create a project
            response = test_client.post(
                "/api/v1/projects",
                json={
                    "organization_id": organization_id,
                    "project_code": "ZAP-PROJ-001",
                    "title": "Business Automation Platform",
                    "description": "Develop the ZAPTRUV business platform.",
                    "client_id": client_id,
                    "status": "planned",
                    "budget_amount": "250000.00",
                    "currency": "kes",
                },
            )
            assert response.status_code == 201, response.text

            project = response.json()
            project_id = project["id"]

            assert project["organization_id"] == organization_id
            assert project["project_code"] == "ZAP-PROJ-001"
            assert project["title"] == "Business Automation Platform"
            assert project["currency"] == "KES"
            assert Decimal(str(project["budget_amount"])) == Decimal("250000.00")
            assert project["created_by_user_id"] == owner_id
            print("PASS: project creation and currency normalization")

            # 4. Reject a duplicate project code in the same organization
            response = test_client.post(
                "/api/v1/projects",
                json={
                    "organization_id": organization_id,
                    "project_code": "ZAP-PROJ-001",
                    "title": "Duplicate Project",
                    "client_id": client_id,
                    "currency": "KES",
                },
            )
            assert response.status_code == 409, response.text
            print("PASS: duplicate organization project code rejected")

            # 5. Reject a nonexistent client
            response = test_client.post(
                "/api/v1/projects",
                json={
                    "organization_id": organization_id,
                    "project_code": "ZAP-PROJ-002",
                    "title": "Invalid Client Project",
                    "client_id": 999999,
                    "currency": "KES",
                },
            )
            assert response.status_code == 404, response.text
            print("PASS: nonexistent project client rejected")

            # 6. Reject invalid project status
            response = test_client.post(
                "/api/v1/projects",
                json={
                    "organization_id": organization_id,
                    "project_code": "ZAP-PROJ-003",
                    "title": "Invalid Status Project",
                    "client_id": client_id,
                    "status": "unknown",
                    "currency": "KES",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: invalid project status rejected")

            # 7. Reject negative budget
            response = test_client.post(
                "/api/v1/projects",
                json={
                    "organization_id": organization_id,
                    "project_code": "ZAP-PROJ-004",
                    "title": "Negative Budget Project",
                    "client_id": client_id,
                    "budget_amount": "-100",
                    "currency": "KES",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: negative project budget rejected")

            # 8. Reject invalid currency
            response = test_client.post(
                "/api/v1/projects",
                json={
                    "organization_id": organization_id,
                    "project_code": "ZAP-PROJ-005",
                    "title": "Invalid Currency Project",
                    "client_id": client_id,
                    "currency": "KE",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: invalid project currency rejected")

            # 9. Retrieve project
            response = test_client.get(
                f"/api/v1/projects/{project_id}"
                f"?organization_id={organization_id}"
            )
            assert response.status_code == 200, response.text
            assert response.json()["id"] == project_id
            print("PASS: project retrieval")

            # 10. List projects for organization
            response = test_client.get(
                f"/api/v1/projects?organization_id={organization_id}"
            )
            assert response.status_code == 200, response.text

            listing = response.json()
            assert listing["total"] == 1
            assert len(listing["items"]) == 1
            assert listing["items"][0]["id"] == project_id
            print("PASS: organization-scoped project listing")

            # 11. Search projects
            response = test_client.get(
                f"/api/v1/projects?organization_id={organization_id}"
                "&search=Automation"
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 1
            print("PASS: project search")

            # 12. Filter by status
            response = test_client.get(
                f"/api/v1/projects?organization_id={organization_id}"
                "&status=planned"
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 1
            print("PASS: project status filtering")

            # 13. Update project
            response = test_client.patch(
                f"/api/v1/projects/{project_id}"
                f"?organization_id={organization_id}",
                json={
                    "title": "Business Automation and CRM Platform",
                    "status": "active",
                    "budget_amount": "300000.00",
                },
            )
            assert response.status_code == 200, response.text

            updated = response.json()
            assert updated["title"] == "Business Automation and CRM Platform"
            assert updated["status"] == "active"
            assert Decimal(str(updated["budget_amount"])) == Decimal("300000.00")
            print("PASS: project update")

            # 14. Reject an empty update
            response = test_client.patch(
                f"/api/v1/projects/{project_id}"
                f"?organization_id={organization_id}",
                json={},
            )
            assert response.status_code == 422, response.text
            print("PASS: empty project update rejected")

            # 15. Reject access through another organization
            response = test_client.get(
                f"/api/v1/projects/{project_id}"
                f"?organization_id={other_organization_id}"
            )
            assert response.status_code == 403, response.text
            print("PASS: non-member cross-organization access rejected")

            # 16. Reject a missing project
            response = test_client.get(
                f"/api/v1/projects/999999"
                f"?organization_id={organization_id}"
            )
            assert response.status_code == 404, response.text
            print("PASS: missing project returns 404")

            print("\nALL PROJECTS INTEGRATION TESTS PASSED")

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


if __name__ == "__main__":
    run_tests()
