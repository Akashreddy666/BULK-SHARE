from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_demo_token
from app.models.user import User, UserRole


def test_unrelated_customer_cannot_read_group_records(
    client: TestClient, db_session: Session, customer_auth_headers: dict
):
    response = client.post("/api/v1/groups", json={
        "name": "Private Tenant Data",
        "neighborhood_id": "test-neighborhood-01",
        "visibility": "PRIVATE",
        "deadline": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
    }, headers=customer_auth_headers)
    assert response.status_code == 201
    group_id = response.json()["id"]

    outsider = User(
        id="object-access-outsider",
        supabase_uid="object-access-uid",
        email="object-outsider@example.com",
        full_name="Outside Customer",
        role=UserRole.CUSTOMER.value,
        neighborhood_id="test-neighborhood-01",
        is_active=True,
    )
    db_session.add(outsider)
    db_session.commit()
    token = create_demo_token(
        user_id=outsider.id, email=outsider.email,
        supabase_uid=outsider.supabase_uid, role=outsider.role,
    )
    outsider_headers = {"Authorization": f"Bearer {token}"}

    protected_paths = [
        f"/api/v1/audit/groups/{group_id}",
        f"/api/v1/groups/{group_id}/confirmation-round",
        f"/api/v1/groups/{group_id}/order",
        f"/api/v1/groups/{group_id}/demand-snapshots",
        f"/api/v1/groups/{group_id}/quotations",
    ]
    for path in protected_paths:
        result = client.get(path, headers=outsider_headers)
        assert result.status_code == 403, f"{path}: {result.text}"

    assert client.get("/api/v1/admin/disputes", headers=outsider_headers).status_code == 403

    # Owner remains authorized for the same resources.
    assert client.get(f"/api/v1/audit/groups/{group_id}", headers=customer_auth_headers).status_code == 200
    assert client.get(f"/api/v1/groups/{group_id}/order", headers=customer_auth_headers).status_code == 200


def test_asymmetric_supabase_token_verified_with_expected_project_key(client: TestClient, monkeypatch):
    from types import SimpleNamespace
    import jwt
    from cryptography.hazmat.primitives.asymmetric import ec
    from app.core import security
    from app.core.config import settings

    signing_key = ec.generate_private_key(ec.SECP256R1())
    public_key = signing_key.public_key()

    class KnownJwksClient:
        def get_signing_key_from_jwt(self, token):
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr(settings, "SUPABASE_URL", "https://tests-project.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", "")
    monkeypatch.setattr(security, "_supabase_jwks_client", lambda url: KnownJwksClient())

    token = jwt.encode({
        "sub": "test-customer-uid",
        "email": "priya.customer@bulkshare.com",
        "iss": "https://tests-project.supabase.co/auth/v1",
        "aud": "authenticated",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
    }, signing_key, algorithm="ES256", headers={"kid": "unit-test-key"})

    response = client.get("/api/v1/users/me", headers={"Authorization": "Bearer " + token})
    assert response.status_code == 200
    assert response.json()["email"] == "priya.customer@bulkshare.com"
