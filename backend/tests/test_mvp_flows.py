import os
import tempfile
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.entities import Campus, Product, User
from app.models.enums import AccountStatus, EntityStatus, UserRole


@pytest.fixture()
def client():
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_db.close()
    db_url = f"sqlite:///{tmp_db.name}"

    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    oau = Campus(name="OAU", code="OAU", city="Ile-Ife", state="Osun", status=EntityStatus.ACTIVE)
    db.add(oau)
    db.flush()
    rice = Product(name="Rice", category="Grains", default_unit="kg", status=EntityStatus.ACTIVE)
    db.add(rice)
    admin = User(
        full_name="Test Admin",
        email="admin@example.com",
        phone="08011111111",
        password_hash=hash_password("AdminPass123"),
        role=UserRole.ADMIN,
        campus_id=oau.id,
        account_status=AccountStatus.ACTIVE,
    )
    attendant = User(
        full_name="Test Attendant",
        email="attendant@example.com",
        phone="08022222222",
        password_hash=hash_password("AttendPass123"),
        role=UserRole.ATTENDANT,
        campus_id=oau.id,
        account_status=AccountStatus.ACTIVE,
    )
    db.add_all([admin, attendant])
    db.commit()
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    os.unlink(tmp_db.name)


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_full_slashit_mvp_procurement_journey(client: TestClient):
    # 1. Admin login & pickup location setup
    admin_tok = _login(client, "admin@example.com", "AdminPass123")
    campuses = client.get("/api/v1/auth/campuses").json()
    oau_id = campuses[0]["id"]
    products = client.get("/api/v1/admin/products", headers=_headers(admin_tok)).json()
    rice_id = products[0]["id"]
    attendants = client.get("/api/v1/admin/users?role=ATTENDANT", headers=_headers(admin_tok)).json()
    attendant_id = attendants[0]["id"]

    loc_res = client.post(
        "/api/v1/admin/pickup-locations",
        headers=_headers(admin_tok),
        json={
            "campus_id": oau_id,
            "name": "SUB Pickup Desk",
            "assigned_attendant_id": attendant_id,
        },
    )
    assert loc_res.status_code == 201, loc_res.text
    loc_id = loc_res.json()["id"]

    # 2. Admin creates 150kg rice cycle (3 bags x 50kg) and opens requests
    cycle_res = client.post(
        "/api/v1/admin/cycles",
        headers=_headers(admin_tok),
        json={
            "title": "OAU Rice Pilot Cycle 1",
            "product_id": rice_id,
            "campus_id": oau_id,
            "minimum_target_quantity": "150",
            "unit": "kg",
            "pickup_location_id": loc_id,
        },
    )
    assert cycle_res.status_code == 201, cycle_res.text
    cycle_id = cycle_res.json()["id"]
    open_res = client.post(
        f"/api/v1/admin/cycles/{cycle_id}/status",
        headers=_headers(admin_tok),
        json={"status": "REQUESTS_OPEN"},
    )
    assert open_res.status_code == 200

    # 3. Two students register and submit rice requests
    s1_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ade Student",
            "email": "ade@oau.example.com",
            "phone": "08033333333",
            "password": "Password123",
            "confirm_password": "Password123",
            "campus_id": oau_id,
            "department": "Computer Science",
            "level": "300L",
        },
    )
    assert s1_res.status_code == 201, s1_res.text
    s1_tok = s1_res.json()["access_token"]

    s2_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Bola Student",
            "email": "bola@oau.example.com",
            "phone": "08044444444",
            "password": "Password123",
            "confirm_password": "Password123",
            "campus_id": oau_id,
            "department": "Economics",
            "level": "200L",
        },
    )
    assert s2_res.status_code == 201, s2_res.text
    s2_tok = s2_res.json()["access_token"]

    r1 = client.post(
        "/api/v1/student/requests",
        headers=_headers(s1_tok),
        json={"cycle_id": cycle_id, "requested_quantity": "25", "unit": "kg"},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/student/requests",
        headers=_headers(s2_tok),
        json={"cycle_id": cycle_id, "requested_quantity": "15", "unit": "kg"},
    )
    assert r2.status_code == 201

    # Verify demand aggregation separates requested (40kg) from confirmed paid (0kg)
    c_state = client.get(f"/api/v1/student/cycles/{cycle_id}").json()
    assert Decimal(c_state["requested_quantity_total"]) == Decimal("40")
    assert Decimal(c_state["confirmed_paid_quantity"]) == Decimal("0")
    assert c_state["progress_percent"] == 0.0

    # 3b. Close request window and enter Demand Review.
    review_res = client.post(
        f"/api/v1/admin/cycles/{cycle_id}/status",
        headers=_headers(admin_tok),
        json={"status": "DEMAND_REVIEW"},
    )
    assert review_res.status_code == 200, review_res.text

    # New requests must be rejected after Demand Review.
    late_request = client.post(
        "/api/v1/student/requests",
        headers=_headers(s1_tok),
        json={"cycle_id": cycle_id, "requested_quantity": "10", "unit": "kg"},
    )
    assert late_request.status_code == 400

    # Existing requests must not be editable after Demand Review.
    late_edit = client.patch(
        f"/api/v1/student/requests/{r1.json()['id']}",
        headers=_headers(s1_tok),
        json={"requested_quantity": "30"},
    )
    assert late_edit.status_code == 400

    # Existing demand must remain unchanged.
    c_after_review = client.get(f"/api/v1/student/cycles/{cycle_id}").json()
    assert Decimal(c_after_review["requested_quantity_total"]) == Decimal("40")

    # Security: student cannot access admin endpoints
    assert client.get("/api/v1/admin/overview", headers=_headers(s1_tok)).status_code == 403

    # 4. Admin records supplier quotation & calculates unit economics
    q_res = client.post(
        "/api/v1/admin/quotations",
        headers=_headers(admin_tok),
        json={
            "cycle_id": cycle_id,
            "supplier_name": "Test Rice Mill",
            "quoted_quantity": "150",
            "unit": "kg",
            "product_cost": "240000",
            "transport_cost": "10000",
        },
    )
    assert q_res.status_code == 201

    # Negative contribution must be rejected when saving without override
    bad_price = client.post(
        "/api/v1/admin/pricing/calculate",
        headers=_headers(admin_tok),
        json={
            "cycle_id": cycle_id,
            "supplier_product_cost": "240000",
            "transport_cost": "10000",
            "packaging_cost": "5000",
            "saleable_quantity": "150",
            "selling_price_per_unit": "1000",
            "save_snapshot": True,
        },
    )
    assert bad_price.status_code == 400

    # Positive unit economics snapshot
    good_price = client.post(
        "/api/v1/admin/pricing/calculate",
        headers=_headers(admin_tok),
        json={
            "cycle_id": cycle_id,
            "supplier_product_cost": "240000",
            "transport_cost": "10000",
            "packaging_cost": "5000",
            "saleable_quantity": "150",
            "selling_price_per_unit": "1900",
            "save_snapshot": True,
        },
    )
    assert good_price.status_code == 200
    gp = good_price.json()
    assert Decimal(gp["total_variable_cost"]) == Decimal("255000.00")
    assert Decimal(gp["unit_variable_cost"]) == Decimal("1700.00")
    assert Decimal(gp["contribution_per_unit"]) == Decimal("200.00")
    assert Decimal(gp["expected_contribution"]) == Decimal("30000.00")

    # 5. Publish Offer v1
    offer_res = client.post(
        "/api/v1/admin/offers/publish",
        headers=_headers(admin_tok),
        json={
            "cycle_id": cycle_id,
            "selling_price_per_unit": "1900",
            "available_quantity": "150",
            "quality_details": "Long-grain parboiled rice",
            "pricing_snapshot_id": gp["snapshot_id"],
        },
    )
    assert offer_res.status_code == 201
    offer_id = offer_res.json()["id"]

    # 6. Student 1 accepts offer -> order created, payment PENDING
    ord_res = client.post(
        f"/api/v1/student/offers/{offer_id}/accept",
        headers=_headers(s1_tok),
        json={"accepted_quantity": "25", "confirm_terms": True},
    )
    assert ord_res.status_code == 201, ord_res.text
    order_id = ord_res.json()["id"]
    assert Decimal(ord_res.json()["total_amount"]) == Decimal("47500.00")
    assert ord_res.json()["payment_status"] == "PENDING"

    # Security: Student 2 cannot read Student 1's order
    assert client.get(f"/api/v1/student/orders/{order_id}", headers=_headers(s2_tok)).status_code == 404

    # Pending order MUST NOT count towards confirmed paid target
    c_after_accept = client.get(f"/api/v1/student/cycles/{cycle_id}").json()
    assert Decimal(c_after_accept["confirmed_paid_quantity"]) == Decimal("0")

    # Cannot mark unpaid order READY_FOR_PICKUP
    premature = client.post(
        f"/api/v1/admin/orders/{order_id}/status",
        headers=_headers(admin_tok),
        json={"status": "READY_FOR_PICKUP"},
    )
    assert premature.status_code == 400

    # 7. Student submits transfer ref; Admin verifies payment
    sub_res = client.post(
        f"/api/v1/student/orders/{order_id}/submit-transfer",
        headers=_headers(s1_tok),
        json={"provider_reference": "NIP-123456"},
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["payment_status"] == "VERIFYING"

    payments = client.get("/api/v1/admin/payments", headers=_headers(admin_tok)).json()
    payment_id = payments[0]["id"]
    ver_res = client.post(
        f"/api/v1/admin/payments/{payment_id}/verify",
        headers=_headers(admin_tok),
        json={"action": "APPROVE", "provider_reference": "NIP-123456"},
    )
    assert ver_res.status_code == 200
    assert ver_res.json()["payment_status"] == "PAID"

    # Duplicate verification prevented
    dup_ver = client.post(
        f"/api/v1/admin/payments/{payment_id}/verify",
        headers=_headers(admin_tok),
        json={"action": "APPROVE"},
    )
    assert dup_ver.status_code == 409

    # NOW confirmed paid quantity reflects 25kg (16.7% of 150kg)
    c_after_pay = client.get(f"/api/v1/student/cycles/{cycle_id}").json()
    assert Decimal(c_after_pay["confirmed_paid_quantity"]) == Decimal("25")
    assert c_after_pay["progress_percent"] == 16.7

    # 8. Admin moves order to READY_FOR_PICKUP; Attendant collects ONCE
    for next_status in ["PROCUREMENT_CONFIRMED", "PROCESSING", "READY_FOR_PICKUP"]:
        st_res = client.post(
            f"/api/v1/admin/orders/{order_id}/status",
            headers=_headers(admin_tok),
            json={"status": next_status},
        )
        assert st_res.status_code == 200, st_res.text

    att_tok = _login(client, "attendant@example.com", "AttendPass123")
    # Attendant cannot access admin endpoints
    assert client.get("/api/v1/admin/payments", headers=_headers(att_tok)).status_code == 403

    att_orders = client.get("/api/v1/attendant/orders", headers=_headers(att_tok)).json()
    assert len(att_orders) == 1

    col_res = client.post(
        f"/api/v1/attendant/orders/{order_id}/collect",
        headers=_headers(att_tok),
        json={"notes": "ID verified"},
    )
    assert col_res.status_code == 200
    assert col_res.json()["order_status"] == "COLLECTED"

    # Duplicate collection prevented
    dup_col = client.post(
        f"/api/v1/attendant/orders/{order_id}/collect",
        headers=_headers(att_tok),
        json={"notes": "Second try"},
    )
    assert dup_col.status_code == 409

    # 9. Student submits feedback after collection
    fb_res = client.post(
        f"/api/v1/student/orders/{order_id}/feedback",
        headers=_headers(s1_tok),
        json={
            "overall_rating": 5,
            "quality_rating": 5,
            "quantity_accuracy_rating": 5,
            "pickup_rating": 5,
            "would_reorder": True,
            "comment": "Accurate weight and smooth pickup!",
        },
    )
    assert fb_res.status_code == 201
    assert fb_res.json()["would_reorder"] is True

    # CSV export works
    csv_res = client.get(f"/api/v1/admin/requests/export-csv?cycle_id={cycle_id}", headers=_headers(admin_tok))
    assert csv_res.status_code == 200
    assert "Ade Student" in csv_res.text
