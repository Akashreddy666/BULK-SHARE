from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.core.demo import DEMO_USERS
from app.models.user import User


def test_get_users_me_unauthorized(client: TestClient):
    response = client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert "Missing or invalid authentication token" in response.json()["detail"]


def test_get_users_me_authorized(client: TestClient, customer_auth_headers: dict):
    response = client.get("/api/v1/users/me", headers=customer_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "priya.customer@bulkshare.com"
    assert data["full_name"] == "Priya Sharma"
    assert data["role"] == "CUSTOMER"
    assert data["neighborhood"]["name"] == "Indiranagar Central"


def test_update_users_me_profile(client: TestClient, customer_auth_headers: dict):
    update_payload = {
        "full_name": "Priya Sharma Updated",
        "phone": "+91 91234 56789",
    }
    response = client.patch(
        "/api/v1/users/me",
        json=update_payload,
        headers=customer_auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["full_name"] == "Priya Sharma Updated"
    assert data["phone"] == "+91 91234 56789"


def test_list_neighborhoods(client: TestClient):
    response = client.get("/api/v1/neighborhoods")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["name"] == "Indiranagar Central"
    assert data[0]["postal_code"] == "560038"


def test_demo_login_endpoint(client: TestClient, db_session):
    customer = db_session.get(User, "test-customer-01")
    customer.supabase_uid = DEMO_USERS[0]["supabase_uid"]
    db_session.commit()
    response = client.post(
        "/api/v1/users/demo-login",
        json={"role": "CUSTOMER"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["demo_mode"] is True
    assert data["user"]["email"] == "priya.customer@bulkshare.com"


def test_demo_login_uses_only_seeded_personas(client: TestClient):
    # This fixture deliberately uses a regular account with the same email as a persona.
    response = client.post("/api/v1/users/demo-login", json={"role": "CUSTOMER"})
    assert response.status_code == 503

    response = client.post(
        "/api/v1/users/demo-login",
        json={"role": "CUSTOMER", "email": "attempt@sample.example"},
    )
    assert response.status_code == 400


@pytest.mark.parametrize("value", [
    "http://localhost:5173,http://127.0.0.1:5173",
    '["http://localhost:5173","http://127.0.0.1:5173"]',
])
def test_cors_origins_load_from_environment(monkeypatch, value):
    monkeypatch.setenv("CORS_ORIGINS", value)
    assert Settings().CORS_ORIGINS == ["http://localhost:5173", "http://127.0.0.1:5173"]


@pytest.mark.parametrize(("metadata_role", "expected_role"), [
    ("CUSTOMER", "CUSTOMER"),
    ("SUPPLIER", "SUPPLIER"),
    ("ADMIN", "CUSTOMER"),
])
def test_supabase_sign_in_provisions_supported_account_role(
    client: TestClient, monkeypatch, metadata_role, expected_role,
):
    signing_key = "test-supabase-signing-key-for-unit-coverage"
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", signing_key)
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://tests-project.supabase.co")
    token = jwt.encode(
        {
            "sub": "test-supabase-user",
            "iss": "https://tests-project.supabase.co/auth/v1",
            "aud": "authenticated",
            "email": "new-account@example.com",
            "role": "authenticated",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "user_metadata": {"full_name": "Sample Account", "role": metadata_role},
        },
        signing_key,
        algorithm="HS256",
    )

    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["role"] == expected_role


def test_unsigned_token_is_rejected_in_demo_mode(client: TestClient):
    import base64
    import json

    def part(value: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    unsigned_token = f"{part({'alg': 'none', 'typ': 'JWT'})}.{part({'sub': 'test-admin-uid', 'role': 'ADMIN'})}."
    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {unsigned_token}"},
    )
    assert response.status_code == 401


def test_invalid_signature_is_rejected_in_demo_mode(client: TestClient):
    import jwt
    from datetime import datetime, timedelta, timezone

    forged_token = jwt.encode(
        {
            "sub": "test-admin-uid",
            "role": "ADMIN",
            "iss": "bulk-share-demo",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        "wrong-secret",
        algorithm="HS256",
    )
    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {forged_token}"},
    )
    assert response.status_code == 401


def test_admin_account_status_requires_admin_and_records_reason(
    client: TestClient, customer_auth_headers: dict, admin_auth_headers: dict, db_session
):
    import json

    from sqlalchemy import select
    from app.models.audit import AuditLog

    endpoint = "/api/v1/admin/users/test-customer-01/status"
    payload = {"is_active": False, "reason": "Demonstration account review"}
    assert client.get("/api/v1/admin/users", headers=customer_auth_headers).status_code == 403
    assert client.patch(endpoint, json=payload, headers=customer_auth_headers).status_code == 403

    response = client.patch(endpoint, json=payload, headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert client.get("/api/v1/users/me", headers=customer_auth_headers).status_code == 403

    audit_event = db_session.scalar(select(AuditLog).where(AuditLog.action == "ACCOUNT_STATUS_CHANGED"))
    assert json.loads(audit_event.details)["reason"] == payload["reason"]

    payload["is_active"] = True
    assert client.patch(endpoint, json=payload, headers=admin_auth_headers).status_code == 200
    assert client.get("/api/v1/users/me", headers=customer_auth_headers).status_code == 200


def test_admin_supplier_review_is_audited(
    client: TestClient, customer_auth_headers: dict, admin_auth_headers: dict, db_session
):
    import json

    from sqlalchemy import select
    from app.models.audit import AuditLog
    from app.models.wholesale import SupplierProfile

    supplier = SupplierProfile(
        user_id="test-customer-01", company_name="Sample wholesale", city="Bengaluru", is_verified=False
    )
    db_session.add(supplier)
    db_session.commit()
    endpoint = f"/api/v1/admin/suppliers/{supplier.id}/review"
    payload = {"is_verified": True, "reason": "Reviewed sample business profile"}
    assert client.post(endpoint, json=payload, headers=customer_auth_headers).status_code == 403
    assert client.post(endpoint, json={**payload, "reason": "  "}, headers=admin_auth_headers).status_code == 422

    response = client.post(endpoint, json=payload, headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["is_verified"] is True
    audit_event = db_session.scalar(select(AuditLog).where(AuditLog.action == "SUPPLIER_VERIFICATION_REVIEWED"))
    assert json.loads(audit_event.details)["reason"] == payload["reason"]


@pytest.mark.parametrize(("issuer", "audience", "expired"), [
    ("https://attacker-project.supabase.co/auth/v1", "authenticated", False),
    ("https://tests-project.supabase.co/auth/v1", "anonymous", False),
    ("https://tests-project.supabase.co/auth/v1", "authenticated", True),
])
def test_supabase_tokens_reject_wrong_issuer_audience_or_expiry(
    client: TestClient, monkeypatch, issuer, audience, expired,
):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://tests-project.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", "unit-test-supabase-secret-with-32-plus-characters")
    token = jwt.encode({
        "sub": "test-customer-uid",
        "email": "priya.customer@bulkshare.com",
        "iss": issuer,
        "aud": audience,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=-1 if expired else 10),
    }, settings.SUPABASE_JWT_SECRET, algorithm="HS256")
    response = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
