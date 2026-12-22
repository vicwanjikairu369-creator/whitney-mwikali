import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.permissions import get_current_user, require_crm_access
from app.db.base import Base
from app.db.session import get_db
from app.db import models  # noqa: F401
from app.modules.identity.models import User
from app.modules.crm.models import Lead, Client
from app.modules.services.models import Service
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
        # Create isolated test records.
        with TestSession() as db:
            owner = User(
                full_name="Quotation Test Owner",
                email="quotation-test@example.invalid",
                account_status="active",
                email_verified=True,
                is_active=True,
            )
            db.add(owner)
            db.flush()

            owner_id = owner.id

            lead = Lead(
                first_name="Test",
                last_name="Lead",
                email="lead@example.invalid",
            )
            db.add(lead)

            client_record = Client(
                first_name="Test",
                last_name="Client",
                email="client@example.invalid",
            )
            db.add(client_record)

            service = Service(
                code="WEB-TEST",
                division="Web Development",
                name="Business Website",
                description="Business website development.",
                is_active=True,
            )
            db.add(service)

            inactive_service = Service(
                code="OLD-TEST",
                division="Web Development",
                name="Inactive Service",
                description="Inactive test service.",
                is_active=False,
            )
            db.add(inactive_service)

            db.flush()

            lead_id = lead.id
            client_id = client_record.id
            service_id = service.id
            inactive_service_id = inactive_service.id

            db.commit()

        with TestClient(app) as client:
            # Authentication must be enforced before test overrides.
            response = client.get("/api/v1/sales/quotations")

            assert response.status_code == 401, response.text
            print("PASS: unauthenticated quotation access rejected")

            # Override access checks for isolated business-logic tests.
            app.dependency_overrides[require_crm_access] = lambda: None
            app.dependency_overrides[get_current_user] = (
                lambda: type("TestUser", (), {"id": owner_id})()
            )

            # 1. Create a quotation for a lead.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "lead_id": lead_id,
                    "currency": "kes",
                    "issue_date": "2026-12-22",
                    "valid_until": "2027-01-21",
                    "terms_and_conditions": "Test quotation terms.",
                    "notes": "Initial test quotation.",
                    "items": [
                        {
                            "service_id": service_id,
                            "quantity": "2",
                            "unit_price": "1000.00",
                            "discount_percent": "10",
                            "tax_percent": "16",
                        },
                        {
                            "service_code": "CUSTOM-001",
                            "service_name": "Custom Support",
                            "description": "Additional support.",
                            "quantity": "1",
                            "unit_price": "500.00",
                            "discount_percent": "0",
                            "tax_percent": "0",
                        },
                    ],
                },
            )

            assert response.status_code == 201, response.text

            quotation = response.json()
            quotation_id = quotation["id"]

            assert quotation["lead_id"] == lead_id
            assert quotation["client_id"] is None
            assert quotation["quote_number"].startswith("ZAP-Q-")
            assert len(quotation["revisions"]) == 1

            first_revision = quotation["revisions"][0]
            first_revision_id = first_revision["id"]

            assert first_revision["revision_number"] == 1
            assert first_revision["status"] == "draft"
            print("PASS: quotation creation and automatic numbering")

            # 2. Verify backend financial calculations.
            assert Decimal(first_revision["subtotal"]) == Decimal("2500.00")
            assert Decimal(first_revision["discount_total"]) == Decimal("200.00")
            assert Decimal(first_revision["tax_total"]) == Decimal("288.00")
            assert Decimal(first_revision["grand_total"]) == Decimal("2588.00")

            first_item = first_revision["items"][0]

            assert Decimal(first_item["line_subtotal"]) == Decimal("2000.00")
            assert Decimal(first_item["line_discount"]) == Decimal("200.00")
            assert Decimal(first_item["line_tax"]) == Decimal("288.00")
            assert Decimal(first_item["line_total"]) == Decimal("2088.00")

            print("PASS: subtotal, discount, tax and grand-total calculations")

            # 3. Verify catalogue snapshots.
            assert first_item["service_id"] == service_id
            assert first_item["service_code"] == "WEB-TEST"
            assert first_item["service_name"] == "Business Website"

            custom_item = first_revision["items"][1]
            assert custom_item["service_id"] is None
            assert custom_item["service_code"] == "CUSTOM-001"
            assert custom_item["service_name"] == "Custom Support"

            print("PASS: service catalogue and custom-item snapshots")

            # 4. Reject a quotation without a customer.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "currency": "KES",
                    "items": [
                        {
                            "service_code": "TEST",
                            "service_name": "Test Item",
                            "quantity": "1",
                            "unit_price": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 422, response.text
            print("PASS: missing customer rejected")

            # 5. Reject a quotation with both customer types.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "lead_id": lead_id,
                    "client_id": client_id,
                    "currency": "KES",
                    "items": [
                        {
                            "service_code": "TEST",
                            "service_name": "Test Item",
                            "quantity": "1",
                            "unit_price": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 422, response.text
            print("PASS: multiple customer types rejected")

            # 6. Reject nonexistent customer records.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "lead_id": 999999,
                    "currency": "KES",
                    "items": [
                        {
                            "service_code": "TEST",
                            "service_name": "Test Item",
                            "quantity": "1",
                            "unit_price": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 404, response.text
            print("PASS: nonexistent customer rejected")

            # 7. Reject nonexistent catalogue services.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "lead_id": lead_id,
                    "currency": "KES",
                    "items": [
                        {
                            "service_id": 999999,
                            "quantity": "1",
                            "unit_price": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 404, response.text
            print("PASS: nonexistent service rejected")

            # 8. Reject inactive catalogue services.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "lead_id": lead_id,
                    "currency": "KES",
                    "items": [
                        {
                            "service_id": inactive_service_id,
                            "quantity": "1",
                            "unit_price": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 422, response.text
            print("PASS: inactive service rejected")

            # 9. Reject invalid quotation dates.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "lead_id": lead_id,
                    "currency": "KES",
                    "issue_date": "2027-01-20",
                    "valid_until": "2027-01-01",
                    "items": [
                        {
                            "service_code": "TEST",
                            "service_name": "Test Item",
                            "quantity": "1",
                            "unit_price": "100",
                        }
                    ],
                },
            )

            assert response.status_code == 422, response.text
            print("PASS: invalid quotation dates rejected")

            # 10. Create a second revision.
            response = client.post(
                f"/api/v1/sales/quotations/{quotation_id}/revisions",
                json={
                    "currency": "KES",
                    "issue_date": "2026-12-23",
                    "valid_until": "2027-01-22",
                    "notes": "Second revision.",
                    "items": [
                        {
                            "service_id": service_id,
                            "quantity": "3",
                            "unit_price": "1200.00",
                            "discount_percent": "0",
                            "tax_percent": "16",
                        }
                    ],
                },
            )

            assert response.status_code == 201, response.text

            second_revision = response.json()

            assert second_revision["revision_number"] == 2
            assert second_revision["quotation_id"] == quotation_id
            assert Decimal(second_revision["subtotal"]) == Decimal("3600.00")
            assert Decimal(second_revision["tax_total"]) == Decimal("576.00")
            assert Decimal(second_revision["grand_total"]) == Decimal("4176.00")

            print("PASS: second quotation revision created")

            # 11. Retrieve quotation and verify revision history.
            response = client.get(
                f"/api/v1/sales/quotations/{quotation_id}"
            )

            assert response.status_code == 200, response.text

            retrieved = response.json()
            assert len(retrieved["revisions"]) == 2

            revisions = retrieved["revisions"]

            assert revisions[0]["revision_number"] == 1
            assert revisions[1]["revision_number"] == 2

            # Original revision must retain its original amounts.
            assert Decimal(revisions[0]["grand_total"]) == Decimal("2588.00")
            assert revisions[0]["items"][0]["service_name"] == "Business Website"

            print("PASS: revision history preserved")

            # 12. Retrieve quotation list.
            response = client.get("/api/v1/sales/quotations")

            assert response.status_code == 200, response.text
            assert len(response.json()) == 1
            print("PASS: quotation listing")

            # 13. Filter by lead.
            response = client.get(
                "/api/v1/sales/quotations",
                params={"lead_id": lead_id},
            )

            assert response.status_code == 200, response.text
            assert len(response.json()) == 1
            print("PASS: quotation customer filtering")

            # 14. Create a quotation for a client.
            response = client.post(
                "/api/v1/sales/quotations",
                json={
                    "client_id": client_id,
                    "currency": "KES",
                    "items": [
                        {
                            "service_code": "CLIENT-001",
                            "service_name": "Client Support",
                            "quantity": "1",
                            "unit_price": "750",
                        }
                    ],
                },
            )

            assert response.status_code == 201, response.text

            client_quotation = response.json()
            assert client_quotation["client_id"] == client_id
            assert client_quotation["lead_id"] is None

            print("PASS: client quotation creation")

            # 15. Missing quotation.
            response = client.get(
                "/api/v1/sales/quotations/999999"
            )

            assert response.status_code == 404
            print("PASS: missing quotation returns 404")

            print("\nALL QUOTATION INTEGRATION TESTS PASSED")

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


if __name__ == "__main__":
    run_tests()
