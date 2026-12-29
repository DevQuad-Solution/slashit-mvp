import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import DEFAULT_INSECURE_JWT_SECRET, Settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.entities import Campus, Product, User
from app.models.enums import AccountStatus, EntityStatus, UserRole


def _make_engine():
    pg_url = os.environ.get("TEST_DATABASE_URL")
    if pg_url:
        engine = create_engine(pg_url, pool_size=10, max_overflow=10, pool_pre_ping=True)
        return engine, None, True
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_db.close()
    engine = create_engine(f"sqlite:///{tmp_db.name}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    return engine, tmp_db.name, False


@pytest.fixture()
def env():
    engine, tmp_path, is_pg = _make_engine()
    if is_pg:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    oau = Campus(name="OAU", code="OAU", city="Ile-Ife", state="Osun", status=EntityStatus.ACTIVE)
    db.add(oau)
    db.flush()
    rice = Product(name="Rice", category="Grains", default_unit="kg", status=EntityStatus.ACTIVE)
    db.add(rice)

    admin = User(
        full_name="Admin User",
        email="admin@example.com",
        phone="08011100001",
        password_hash=hash_password("AdminPass123"),
        role=UserRole.ADMIN,
        campus_id=oau.id,
        account_status=AccountStatus.ACTIVE,
    )
    att_a = User(
        full_name="Attendant A",
        email="atta@example.com",
        phone="08011100002",
        password_hash=hash_password("AttendPass123"),
        role=UserRole.ATTENDANT,
        campus_id=oau.id,
        account_status=AccountStatus.ACTIVE,
    )
    att_b = User(
        full_name="Attendant B",
        email="attb@example.com",
        phone="08011100003",
        password_hash=hash_password("AttendPass123"),
        role=UserRole.ATTENDANT,
        campus_id=oau.id,
        account_status=AccountStatus.ACTIVE,
    )
    db.add_all([admin, att_a, att_b])
    db.commit()
    ids = {
        "oau_id": oau.id,
        "rice_id": rice.id,
        "att_a_id": att_a.id,
        "att_b_id": att_b.id,
        "is_pg": is_pg,
    }
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, ids
    app.dependency_overrides.clear()
    engine.dispose()
    if tmp_path and os.path.exists(tmp_path):
        os.unlink(tmp_path)


def _login(client: TestClient, email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"identifier": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _register(client: TestClient, email: str, phone: str, campus_id: int) -> str:
    r = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Student {email.split('@')[0]}",
            "email": email,
            "phone": phone,
            "password": "Password123",
            "confirm_password": "Password123",
            "campus_id": campus_id,
            "department": "Computer Science",
            "level": "300L",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _setup_published_offer(client: TestClient, ids: dict, admin_tok: str, avail_qty: str = "50"):
    loc_a = client.post(
        "/api/v1/admin/pickup-locations",
        headers=_h(admin_tok),
        json={"campus_id": ids["oau_id"], "name": "Loc A", "assigned_attendant_id": ids["att_a_id"]},
    ).json()["id"]
    client.post(
        "/api/v1/admin/pickup-locations",
        headers=_h(admin_tok),
        json={"campus_id": ids["oau_id"], "name": "Loc B", "assigned_attendant_id": ids["att_b_id"]},
    )
    cyc = client.post(
        "/api/v1/admin/cycles",
        headers=_h(admin_tok),
        json={
            "title": "Regression Cycle",
            "product_id": ids["rice_id"],
            "campus_id": ids["oau_id"],
            "minimum_target_quantity": avail_qty,
            "unit": "kg",
            "pickup_location_id": loc_a,
        },
    ).json()["id"]
    opened = client.post(
        f"/api/v1/admin/cycles/{cyc}/status",
        headers=_h(admin_tok),
        json={"status": "REQUESTS_OPEN"},
    )
    assert opened.status_code == 200, opened.text

    reviewed = client.post(
        f"/api/v1/admin/cycles/{cyc}/status",
        headers=_h(admin_tok),
        json={"status": "DEMAND_REVIEW"},
    )
    assert reviewed.status_code == 200, reviewed.text

    snap = client.post(
        "/api/v1/admin/pricing/calculate",
        headers=_h(admin_tok),
        json={
            "cycle_id": cyc,
            "supplier_product_cost": "75000",
            "saleable_quantity": avail_qty,
            "selling_price_per_unit": "2000",
            "save_snapshot": True,
        },
    )
    assert snap.status_code == 200, snap.text
    snap_id = snap.json()["snapshot_id"]

    offer = client.post(
        "/api/v1/admin/offers/publish",
        headers=_h(admin_tok),
        json={
            "cycle_id": cyc,
            "selling_price_per_unit": "2000",
            "available_quantity": avail_qty,
            "pricing_snapshot_id": snap_id,
        },
    )
    assert offer.status_code == 201, offer.text
    return cyc, snap_id, offer.json()["id"]


def test_attendant_cross_location_issue_blocked(env):
    client, ids = env
    admin_tok = _login(client, "admin@example.com", "AdminPass123")
    att_a_tok = _login(client, "atta@example.com", "AttendPass123")
    att_b_tok = _login(client, "attb@example.com", "AttendPass123")
    s1_tok = _register(client, "s1@example.com", "08022200001", ids["oau_id"])

    _, _, offer_id = _setup_published_offer(client, ids, admin_tok)
    order_id = client.post(
        f"/api/v1/student/offers/{offer_id}/accept",
        headers=_h(s1_tok),
        json={"accepted_quantity": "10", "confirm_terms": True},
    ).json()["id"]

    # Unassigned Attendant B MUST be blocked with 403
    unauth = client.post(
        f"/api/v1/attendant/orders/{order_id}/issue",
        headers=_h(att_b_tok),
        json={"notes": "Trying another location"},
    )
    assert unauth.status_code == 403

    # Assigned Attendant A MUST succeed
    auth_ok = client.post(
        f"/api/v1/attendant/orders/{order_id}/issue",
        headers=_h(att_a_tok),
        json={"notes": "Student forgot order ref"},
    )
    assert auth_ok.status_code == 200


def test_offer_overselling_sequential_and_released_cancel(env):
    client, ids = env
    admin_tok = _login(client, "admin@example.com", "AdminPass123")
    s1_tok = _register(client, "sa@example.com", "08022200011", ids["oau_id"])
    s2_tok = _register(client, "sb@example.com", "08022200012", ids["oau_id"])

    _, _, offer_id = _setup_published_offer(client, ids, admin_tok, avail_qty="50")

    r1 = client.post(
        f"/api/v1/student/offers/{offer_id}/accept",
        headers=_h(s1_tok),
        json={"accepted_quantity": "40", "confirm_terms": True},
    )
    assert r1.status_code == 201
    order1_id = r1.json()["id"]

    # Second student attempting 40kg (only 10kg left) MUST fail with 409
    r2 = client.post(
        f"/api/v1/student/offers/{offer_id}/accept",
        headers=_h(s2_tok),
        json={"accepted_quantity": "40", "confirm_terms": True},
    )
    assert r2.status_code == 409

    # Cancelling Student A's order releases the 40kg
    cancel = client.post(
        f"/api/v1/admin/orders/{order1_id}/status",
        headers=_h(admin_tok),
        json={"status": "CANCELLED"},
    )
    assert cancel.status_code == 200

    # Now Student B can accept 40kg
    r3 = client.post(
        f"/api/v1/student/offers/{offer_id}/accept",
        headers=_h(s2_tok),
        json={"accepted_quantity": "40", "confirm_terms": True},
    )
    assert r3.status_code == 201


def test_offer_overselling_concurrent_postgres(env):
    client, ids = env
    if not ids["is_pg"]:
        pytest.skip("Concurrent row-locking test requires PostgreSQL (TEST_DATABASE_URL).")

    admin_tok = _login(client, "admin@example.com", "AdminPass123")
    s1_tok = _register(client, "conc1@example.com", "08022200021", ids["oau_id"])
    s2_tok = _register(client, "conc2@example.com", "08022200022", ids["oau_id"])
    _, _, offer_id = _setup_published_offer(client, ids, admin_tok, avail_qty="50")

    def attempt(tok: str) -> int:
        with TestClient(app) as tc:
            res = tc.post(
                f"/api/v1/student/offers/{offer_id}/accept",
                headers=_h(tok),
                json={"accepted_quantity": "40", "confirm_terms": True},
            )
            return res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(attempt, [s1_tok, s2_tok]))

    assert sorted(statuses) == [201, 409], f"Expected [201, 409], got {statuses}"


def test_refund_integrity_and_partial_refunds(env):
    client, ids = env
    admin_tok = _login(client, "admin@example.com", "AdminPass123")
    s1_tok = _register(client, "ref@example.com", "08022200031", ids["oau_id"])
    _, _, offer_id = _setup_published_offer(client, ids, admin_tok, avail_qty="50")

    order_id = client.post(
        f"/api/v1/student/offers/{offer_id}/accept",
        headers=_h(s1_tok),
        json={"accepted_quantity": "20", "confirm_terms": True},
    ).json()["id"]  # Total = 40,000

    # 1. Refund on UNPAID order MUST fail
    r_unpaid = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "10000", "reason": "Unpaid test"},
    )
    assert r_unpaid.status_code == 400

    # Approve payment (40,000 PAID)
    pay_id = client.get("/api/v1/admin/payments", headers=_h(admin_tok)).json()[0]["id"]
    assert client.post(
        f"/api/v1/admin/payments/{pay_id}/verify",
        headers=_h(admin_tok),
        json={"action": "APPROVE"},
    ).status_code == 200

    # 2. Excessive refund > 40,000 MUST fail
    r_excess = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "50000", "reason": "Too high"},
    )
    assert r_excess.status_code == 400

    # 3. First partial refund of 15,000 succeeds
    r_part1 = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "15000", "reason": "Partial adjustment"},
    )
    assert r_part1.status_code == 201
    ref1_id = r_part1.json()["id"]

    # 4. Duplicate active refund while first is INITIATED MUST fail with 409
    r_dup = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "5000", "reason": "Duplicate"},
    )
    assert r_dup.status_code == 409

    # Complete first partial refund (25,000 remaining)
    assert client.post(
        f"/api/v1/admin/refunds/{ref1_id}/complete",
        headers=_h(admin_tok),
        json={"refund_reference": "REF-PART-1"},
    ).status_code == 200

    # 5. Trying to refund 30,000 (exceeds remaining 25,000) MUST fail
    r_over_rem = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "30000", "reason": "Over remaining"},
    )
    assert r_over_rem.status_code == 400

    # 6. Refund remaining 25,000 and complete -> order becomes REFUNDED
    r_part2 = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "25000", "reason": "Final balance"},
    )
    assert r_part2.status_code == 201
    ref2_id = r_part2.json()["id"]
    c2 = client.post(
        f"/api/v1/admin/refunds/{ref2_id}/complete",
        headers=_h(admin_tok),
        json={"refund_reference": "REF-PART-2"},
    )
    assert c2.status_code == 200

    # 7. Further refund after full refund MUST fail with 409
    r_after_full = client.post(
        "/api/v1/admin/refunds",
        headers=_h(admin_tok),
        json={"order_id": order_id, "amount": "100", "reason": "After full"},
    )
    assert r_after_full.status_code == 409

    # Audit logs preserved
    logs = client.get("/api/v1/admin/audit-logs", headers=_h(admin_tok)).json()
    actions = {l["action"] for l in logs}
    assert "REFUND_INITIATED" in actions and "REFUND_COMPLETED" in actions


def test_pricing_snapshot_enforcement(env):
    client, ids = env
    admin_tok = _login(client, "admin@example.com", "AdminPass123")
    cyc = client.post(
        "/api/v1/admin/cycles",
        headers=_h(admin_tok),
        json={
            "title": "Pricing Guard Cycle",
            "product_id": ids["rice_id"],
            "campus_id": ids["oau_id"],
            "minimum_target_quantity": "100",
            "unit": "kg",
        },
    ).json()["id"]

    # Offers can only be published after Demand Review.
    opened = client.post(
        f"/api/v1/admin/cycles/{cyc}/status",
        headers=_h(admin_tok),
        json={"status": "REQUESTS_OPEN"},
    )
    assert opened.status_code == 200, opened.text

    reviewed = client.post(
        f"/api/v1/admin/cycles/{cyc}/status",
        headers=_h(admin_tok),
        json={"status": "DEMAND_REVIEW"},
    )
    assert reviewed.status_code == 200, reviewed.text

    # 1. Omitting pricing_snapshot_id MUST fail with 400
    no_snap = client.post(
        "/api/v1/admin/offers/publish",
        headers=_h(admin_tok),
        json={"cycle_id": cyc, "selling_price_per_unit": "2000", "available_quantity": "100"},
    )
    assert no_snap.status_code == 400

    # Save snapshot at 2000
    snap_id = client.post(
        "/api/v1/admin/pricing/calculate",
        headers=_h(admin_tok),
        json={
            "cycle_id": cyc,
            "supplier_product_cost": "180000",
            "saleable_quantity": "100",
            "selling_price_per_unit": "2000",
            "save_snapshot": True,
        },
    ).json()["snapshot_id"]

    # 2. Mismatched selling price without override MUST fail with 400
    mismatch = client.post(
        "/api/v1/admin/offers/publish",
        headers=_h(admin_tok),
        json={
            "cycle_id": cyc,
            "selling_price_per_unit": "1500",
            "available_quantity": "100",
            "pricing_snapshot_id": snap_id,
        },
    )
    assert mismatch.status_code == 400

    # 3. Matching approved snapshot succeeds
    ok = client.post(
        "/api/v1/admin/offers/publish",
        headers=_h(admin_tok),
        json={
            "cycle_id": cyc,
            "selling_price_per_unit": "2000",
            "available_quantity": "100",
            "pricing_snapshot_id": snap_id,
        },
    )
    assert ok.status_code == 201


def test_production_jwt_secret_validation():
    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="production", JWT_SECRET_KEY=DEFAULT_INSECURE_JWT_SECRET)

    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="production", JWT_SECRET_KEY="too-short-secret")

    strong = "a" * 48
    s = Settings(ENVIRONMENT="production", JWT_SECRET_KEY=strong)
    assert s.ENVIRONMENT == "production"
