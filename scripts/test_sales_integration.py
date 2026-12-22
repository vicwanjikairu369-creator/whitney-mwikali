import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.permissions import get_current_user, require_crm_access
from app.db.base import Base
import app.db.models  # noqa: F401
from app.db.session import get_db
from app.modules.crm.models import Client, Lead
from app.modules.identity.models import User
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
            full_name="ZAPTRUV Test Owner",
            email="sales-test-owner@example.test",
            account_status="active",
            email_verified=True,
            is_active=True,
        )
        db.add(owner)
        db.flush()

        lead_one = Lead(
            first_name="Amina",
            last_name="Otieno",
            email="amina@example.test",
            company_name="Amina Technologies",
        )
        lead_two = Lead(
            first_name="Brian",
            last_name="Kamau",
            email="brian@example.test",
            company_name="Brian Digital",
        )
        client = Client(
            first_name="Grace",
            last_name="Wanjiku",
            email="grace@example.test",
            company_name="Grace Enterprises",
        )

        db.add_all([lead_one, lead_two, client])
        db.commit()

        owner_id = owner.id
        lead_one_id = lead_one.id
        lead_two_id = lead_two.id
        client_id = client.id

    finally:
        db.close()

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    def override_current_user():
        session = TestingSession()
        try:
            user = session.get(User, owner_id)
            return user
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:

            # 1. Authentication protection
            response = test_client.get("/api/v1/sales/opportunities")
            assert response.status_code == 401, response.text
            print("PASS: unauthenticated opportunity access rejected")

            # Simulate an authorized owner for isolated business-logic tests.
            app.dependency_overrides[require_crm_access] = lambda: None
            app.dependency_overrides[get_current_user] = override_current_user

            # 2. Create opportunity
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Website Automation Project",
                    "description": "Build an automated business website.",
                    "lead_id": lead_one_id,
                    "estimated_value": "125000.00",
                    "currency": "kes",
                    "stage": "qualification",
                    "probability": 20,
                    "assigned_to_user_id": owner_id,
                },
            )
            assert response.status_code == 201, response.text

            opportunity = response.json()
            opportunity_id = opportunity["id"]

            assert opportunity["title"] == "Website Automation Project"
            assert opportunity["lead_id"] == lead_one_id
            assert opportunity["currency"] == "KES"
            assert opportunity["stage"] == "qualification"
            assert opportunity["probability"] == 20
            assert Decimal(str(opportunity["estimated_value"])) == Decimal("125000.00")
            assert opportunity["created_by_user_id"] == owner_id
            print("PASS: opportunity creation and currency normalization")

            # 3. Reject an opportunity without a customer
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Unlinked Opportunity",
                    "currency": "KES",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: opportunity without a lead or client rejected")

            # 4. Reject nonexistent lead
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Invalid Lead Opportunity",
                    "lead_id": 999999,
                    "currency": "KES",
                },
            )
            assert response.status_code == 404, response.text
            print("PASS: nonexistent lead rejected")

            # 5. Reject nonexistent client
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Invalid Client Opportunity",
                    "client_id": 999999,
                    "currency": "KES",
                },
            )
            assert response.status_code == 404, response.text
            print("PASS: nonexistent client rejected")

            # 6. Reject nonexistent assigned user
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Invalid Assignment",
                    "lead_id": lead_one_id,
                    "currency": "KES",
                    "assigned_to_user_id": 999999,
                },
            )
            assert response.status_code == 404, response.text
            print("PASS: nonexistent assigned user rejected")

            # 7. Reject invalid probability
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Invalid Probability",
                    "lead_id": lead_one_id,
                    "currency": "KES",
                    "probability": 150,
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: invalid probability rejected")

            # 8. Reject negative estimated value
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Negative Value",
                    "lead_id": lead_one_id,
                    "currency": "KES",
                    "estimated_value": "-100",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: negative estimated value rejected")

            # 9. Reject invalid stage
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Invalid Stage",
                    "lead_id": lead_one_id,
                    "currency": "KES",
                    "stage": "unknown",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: invalid opportunity stage rejected")

            # 10. Reject invalid currency length
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Invalid Currency",
                    "lead_id": lead_one_id,
                    "currency": "KE",
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: invalid currency length rejected")

            # 11. Retrieve opportunity
            response = test_client.get(
                f"/api/v1/sales/opportunities/{opportunity_id}"
            )
            assert response.status_code == 200, response.text
            assert response.json()["id"] == opportunity_id
            print("PASS: opportunity retrieval")

            # 12. Update opportunity
            response = test_client.patch(
                f"/api/v1/sales/opportunities/{opportunity_id}",
                json={
                    "title": "Website Automation and CRM",
                    "stage": "proposal",
                    "probability": 65,
                    "estimated_value": "150000.00",
                },
            )
            assert response.status_code == 200, response.text

            updated = response.json()
            assert updated["title"] == "Website Automation and CRM"
            assert updated["stage"] == "proposal"
            assert updated["probability"] == 65
            assert Decimal(str(updated["estimated_value"])) == Decimal("150000.00")
            print("PASS: opportunity update")

            # 13. Normalize currency on update
            response = test_client.patch(
                f"/api/v1/sales/opportunities/{opportunity_id}",
                json={"currency": "usd"},
            )
            assert response.status_code == 200, response.text
            assert response.json()["currency"] == "USD"
            print("PASS: currency normalization on update")

            # 14. Reject removal of both customer links
            response = test_client.patch(
                f"/api/v1/sales/opportunities/{opportunity_id}",
                json={
                    "lead_id": None,
                    "client_id": None,
                },
            )
            assert response.status_code == 422, response.text
            print("PASS: opportunity cannot lose all customer links")

            # 15. Reject empty update
            response = test_client.patch(
                f"/api/v1/sales/opportunities/{opportunity_id}",
                json={},
            )
            assert response.status_code == 422, response.text
            print("PASS: empty opportunity update rejected")

            # 16. Reassign opportunity to another lead
            response = test_client.patch(
                f"/api/v1/sales/opportunities/{opportunity_id}",
                json={"lead_id": lead_two_id},
            )
            assert response.status_code == 200, response.text
            assert response.json()["lead_id"] == lead_two_id
            print("PASS: opportunity customer reassignment")

            # 17. Clear optional assignment
            response = test_client.patch(
                f"/api/v1/sales/opportunities/{opportunity_id}",
                json={"assigned_to_user_id": None},
            )
            assert response.status_code == 200, response.text
            assert response.json()["assigned_to_user_id"] is None
            print("PASS: optional opportunity assignment can be cleared")

            # 18. Create opportunity for a client
            response = test_client.post(
                "/api/v1/sales/opportunities",
                json={
                    "title": "Client Maintenance Contract",
                    "client_id": client_id,
                    "currency": "KES",
                    "stage": "discovery",
                    "probability": 35,
                },
            )
            assert response.status_code == 201, response.text
            client_opportunity_id = response.json()["id"]
            assert response.json()["client_id"] == client_id
            print("PASS: client opportunity creation")

            # 19. Search opportunities
            response = test_client.get(
                "/api/v1/sales/opportunities",
                params={"search": "Maintenance"},
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 1
            assert response.json()["items"][0]["id"] == client_opportunity_id
            print("PASS: opportunity search")

            # 20. Filter by stage
            response = test_client.get(
                "/api/v1/sales/opportunities",
                params={"stage": "discovery"},
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 1
            print("PASS: opportunity stage filtering")

            # 21. Filter by client
            response = test_client.get(
                "/api/v1/sales/opportunities",
                params={"client_id": client_id},
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 1
            print("PASS: opportunity client filtering")

            # 22. Filter by assigned user
            response = test_client.get(
                "/api/v1/sales/opportunities",
                params={"assigned_to_user_id": owner_id},
            )
            assert response.status_code == 200, response.text
            assert response.json()["total"] == 0
            print("PASS: opportunity assignment filtering")

            # 23. Pagination
            response = test_client.get(
                "/api/v1/sales/opportunities",
                params={"page": 1, "page_size": 1},
            )
            assert response.status_code == 200, response.text
            assert response.json()["page"] == 1
            assert response.json()["page_size"] == 1
            assert len(response.json()["items"]) == 1
            assert response.json()["total"] == 2
            print("PASS: opportunity pagination")

            # 24. Missing opportunity
            response = test_client.get(
                "/api/v1/sales/opportunities/999999"
            )
            assert response.status_code == 404, response.text
            print("PASS: missing opportunity returns 404")

            # 25. Missing opportunity update
            response = test_client.patch(
                "/api/v1/sales/opportunities/999999",
                json={"title": "Updated Missing Opportunity"},
            )
            assert response.status_code == 404, response.text
            print("PASS: missing opportunity update returns 404")

            print("\nALL SALES OPPORTUNITY INTEGRATION TESTS PASSED")

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


if __name__ == "__main__":
    run_tests()
