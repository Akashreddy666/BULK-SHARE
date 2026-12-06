from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.neighborhood import Neighborhood
from app.models.user import User, UserRole
from app.core.security import create_demo_token


def _create_group(client: TestClient, headers: dict, neighborhood_id: str, name: str, visibility="PRIVATE"):
    response = client.post(
        "/api/v1/groups",
        json={
            "name": name,
            "neighborhood_id": neighborhood_id,
            "visibility": visibility,
            "deadline": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_own_groups_survive_neighborhood_change_and_lifecycle(
    client: TestClient, db_session: Session, customer_auth_headers: dict
):
    second_neighborhood = Neighborhood(
        id="test-neighborhood-02",
        name="Another Neighborhood",
        city="Bengaluru",
        postal_code="560001",
        is_active=True,
    )
    db_session.add(second_neighborhood)
    db_session.commit()

    group = _create_group(client, customer_auth_headers, second_neighborhood.id, "Akash Shopping Group")
    group_id = group["id"]
    assert group["is_member"] is True
    assert group["is_organizer"] is True

    # Default browsing must include the user's own PRIVATE group in another neighborhood.
    initial = client.get("/api/v1/groups", headers=customer_auth_headers)
    assert group_id in [entry["id"] for entry in initial.json()]

    # Moving the user to another neighborhood must not remove their group.
    db_session.get(User, "test-customer-01").neighborhood_id = "test-neighborhood-01"
    db_session.commit()

    current = client.get("/api/v1/groups?my_groups_only=true", headers=customer_auth_headers)
    assert current.status_code == 200
    assert group_id in [entry["id"] for entry in current.json()]

    changed = client.patch(
        f"/api/v1/groups/{group_id}",
        json={"status": "CLOSED"},
        headers=customer_auth_headers,
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "CLOSED"

    later = client.get("/api/v1/groups?my_groups_only=true", headers=customer_auth_headers)
    assert next(entry for entry in later.json() if entry["id"] == group_id)["status"] == "CLOSED"

    history = client.get(f"/api/v1/groups/{group_id}/timeline", headers=customer_auth_headers)
    assert history.status_code == 200
    events = history.json()
    assert events[0]["action"] == "GROUP_CREATED"
    assert any(event["action"] == "GROUP_STATUS_CHANGED" for event in events)
    assert all(set(event) == {"action", "label", "created_at"} for event in events)


def test_group_history_and_private_discovery_reject_outsiders(
    client: TestClient, db_session: Session, customer_auth_headers: dict
):
    group = _create_group(client, customer_auth_headers, "test-neighborhood-01", "Private Timeline Test")
    outsider = User(
        id="test-outside-customer",
        supabase_uid="test-outside-uid",
        email="outsider@example.org",
        full_name="Outside Household",
        role=UserRole.CUSTOMER.value,
        neighborhood_id="test-neighborhood-01",
        is_active=True,
    )
    db_session.add(outsider)
    db_session.commit()
    token = create_demo_token(
        user_id=outsider.id, email=outsider.email,
        role=outsider.role, supabase_uid=outsider.supabase_uid,
    )
    headers = {"Authorization": f"Bearer {token}"}

    assert group["id"] not in [
        row["id"] for row in client.get("/api/v1/groups", headers=headers).json()
    ]
    assert client.get(f"/api/v1/groups/{group['id']}", headers=headers).status_code == 403
    assert client.get(f"/api/v1/groups/{group['id']}/timeline", headers=headers).status_code == 403


def test_my_groups_only_does_not_include_unjoined_public_groups(
    client: TestClient, db_session: Session, customer_auth_headers: dict
):
    group = _create_group(
        client, customer_auth_headers, "test-neighborhood-01",
        "Public but Unjoined", visibility="PUBLIC",
    )
    outsider = User(
        id="unjoined-test-user",
        supabase_uid="unjoined-test-uid",
        email="unjoined@example.org",
        full_name="Unjoined Household",
        role=UserRole.CUSTOMER.value,
        neighborhood_id="test-neighborhood-01",
        is_active=True,
    )
    db_session.add(outsider)
    db_session.commit()
    headers = {"Authorization": "Bearer " + create_demo_token(
        user_id=outsider.id, email=outsider.email,
        role=outsider.role, supabase_uid=outsider.supabase_uid,
    )}
    assert group["id"] in [row["id"] for row in client.get("/api/v1/groups", headers=headers).json()]
    assert group["id"] not in [
        row["id"] for row in client.get("/api/v1/groups?my_groups_only=true", headers=headers).json()
    ]
