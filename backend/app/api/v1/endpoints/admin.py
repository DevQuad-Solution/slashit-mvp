import csv
import io
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_admin
from app.core.security import hash_password
from app.core.storage import get_storage_backend
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    Campus,
    Collection,
    CyclePricingSnapshot,
    Feedback,
    Offer,
    Order,
    Payment,
    PickupLocation,
    ProcurementCycle,
    Product,
    ProductRequest,
    Refund,
    SupplierQuotation,
    User,
)
from app.models.enums import (
    ALLOWED_CYCLE_TRANSITIONS,
    ALLOWED_ORDER_TRANSITIONS,
    AccountStatus,
    CollectionStatus,
    CycleStatus,
    NotificationType,
    OfferStatus,
    OrderStatus,
    PaymentStatus,
    RefundStatus,
    RequestStatus,
    UserRole,
)
from app.schemas.common import (
    AdminCreateUserRequest,
    AuditLogOut,
    CycleCreate,
    CycleOut,
    CycleStatusTransition,
    CycleUpdate,
    FeedbackOut,
    OfferOut,
    OfferPublishRequest,
    OrderOut,
    OrderStatusUpdateRequest,
    PaymentOut,
    PaymentVerifyRequest,
    PickupLocationCreate,
    PickupLocationOut,
    PickupLocationUpdate,
    PricingCalculateRequest,
    PricingSnapshotOut,
    ProductCreate,
    ProductOut,
    ProductRequestOut,
    ProductUpdate,
    RefundCompleteRequest,
    RefundCreateRequest,
    RefundOut,
    SupplierQuotationCreate,
    SupplierQuotationOut,
    UserOut,
)
from app.services.audit import record_audit
from app.services.notifications import notify_user, notify_users
from app.services.payments import generate_reference
from app.services.pricing import calculate_unit_economics
from app.services.serializers import serialize_cycle, serialize_order

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


# --- Overview Metrics (real database records only) ---
@router.get("/overview")
def get_admin_overview(db: Session = Depends(get_db)):
    total_students = db.query(User).filter(User.role == UserRole.STUDENT).count()
    total_requests = (
        db.query(ProductRequest)
        .filter(ProductRequest.request_status != RequestStatus.CANCELLED)
        .count()
    )
    active_cycles = (
        db.query(ProcurementCycle)
        .filter(
            ProcurementCycle.status.in_(
                [
                    CycleStatus.REQUESTS_OPEN,
                    CycleStatus.DEMAND_REVIEW,
                    CycleStatus.OFFER_PUBLISHED,
                    CycleStatus.PAYMENT_OPEN,
                    CycleStatus.TARGET_REACHED,
                    CycleStatus.PROCUREMENT_IN_PROGRESS,
                    CycleStatus.FULFILMENT,
                ]
            )
        )
        .count()
    )
    confirmed_paid_qty = (
        db.query(func.coalesce(func.sum(Order.quantity), 0))
        .join(Payment, Payment.order_id == Order.id)
        .filter(Payment.payment_status == PaymentStatus.PAID)
        .scalar()
    )
    total_paid_orders = (
        db.query(func.count(func.distinct(Order.id)))
        .join(Payment, Payment.order_id == Order.id)
        .filter(Payment.payment_status == PaymentStatus.PAID)
        .scalar()
        or 0
    )
    total_payment_value = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.payment_status == PaymentStatus.PAID)
        .scalar()
    )
    orders_awaiting_fulfilment = (
        db.query(Order)
        .filter(
            Order.order_status.in_(
                [
                    OrderStatus.PAYMENT_VERIFIED,
                    OrderStatus.PROCUREMENT_PENDING,
                    OrderStatus.PROCUREMENT_CONFIRMED,
                    OrderStatus.PROCESSING,
                ]
            )
        )
        .count()
    )
    orders_ready_for_pickup = (
        db.query(Order).filter(Order.order_status == OrderStatus.READY_FOR_PICKUP).count()
    )
    completed_orders = db.query(Order).filter(Order.order_status == OrderStatus.COLLECTED).count()
    refunds_pending = (
        db.query(Refund)
        .filter(Refund.refund_status.in_([RefundStatus.INITIATED, RefundStatus.PROCESSING]))
        .count()
    )
    payments_pending_verification = (
        db.query(Payment)
        .filter(Payment.payment_status.in_([PaymentStatus.PENDING, PaymentStatus.VERIFYING]))
        .count()
    )
    unique_paying_customers = (
        db.query(func.count(func.distinct(Order.student_id)))
        .join(Payment, Payment.order_id == Order.id)
        .filter(Payment.payment_status == PaymentStatus.PAID)
        .scalar()
        or 0
    )
    total_requested_qty = (
        db.query(func.coalesce(func.sum(ProductRequest.requested_quantity), 0))
        .filter(ProductRequest.request_status != RequestStatus.CANCELLED)
        .scalar()
    )
    conversion_rate = (
        round((float(confirmed_paid_qty) / float(total_requested_qty)) * 100, 1)
        if float(total_requested_qty or 0) > 0
        else 0.0
    )

    return {
        "total_students": total_students,
        "total_requests": total_requests,
        "total_requested_quantity": str(Decimal(str(total_requested_qty or 0))),
        "active_cycles": active_cycles,
        "total_confirmed_paid_quantity": str(Decimal(str(confirmed_paid_qty or 0))),
        "demand_conversion_percent": conversion_rate,
        "total_paid_orders": total_paid_orders,
        "unique_paying_customers": unique_paying_customers,
        "total_payment_value": str(Decimal(str(total_payment_value or 0))),
        "payments_pending_verification": payments_pending_verification,
        "orders_awaiting_fulfilment": orders_awaiting_fulfilment,
        "orders_ready_for_pickup": orders_ready_for_pickup,
        "completed_orders": completed_orders,
        "refunds_pending": refunds_pending,
    }


# --- Users & Attendants ---
@router.get("/users", response_model=list[UserOut])
def list_users(
    role: UserRole | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    return q.order_by(User.created_at.desc()).all()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff_user(
    payload: AdminCreateUserRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(or_(User.email == email, User.phone == payload.phone.strip())).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email or phone already registered.")
    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        campus_id=payload.campus_id,
        account_status=AccountStatus.ACTIVE,
    )
    db.add(user)
    db.flush()
    record_audit(
        db,
        actor_id=current_admin.id,
        action="USER_CREATED_BY_ADMIN",
        entity_type="User",
        entity_id=user.id,
        new_values={"email": user.email, "role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return user


# --- Products ---
@router.get("/products", response_model=list[ProductOut])
def admin_list_products(db: Session = Depends(get_db)):
    return db.query(Product).order_by(Product.created_at.desc()).all()


@router.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = Product(**payload.model_dump())
    db.add(product)
    db.flush()
    record_audit(
        db,
        actor_id=current_admin.id,
        action="PRODUCT_CREATED",
        entity_type="Product",
        entity_id=product.id,
        new_values={"name": product.name, "unit": product.default_unit},
    )
    db.commit()
    db.refresh(product)
    return product


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


@router.post("/products/{product_id}/image", response_model=ProductOut)
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    storage = get_storage_backend()
    product.image_url = await storage.save_image(file, subdir="products")
    db.commit()
    db.refresh(product)
    return product


# --- Pickup Locations ---
@router.get("/pickup-locations", response_model=list[PickupLocationOut])
def list_pickup_locations(db: Session = Depends(get_db)):
    return db.query(PickupLocation).order_by(PickupLocation.created_at.desc()).all()


@router.post("/pickup-locations", response_model=PickupLocationOut, status_code=status.HTTP_201_CREATED)
def create_pickup_location(
    payload: PickupLocationCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    campus = db.query(Campus).filter(Campus.id == payload.campus_id).first()
    if not campus:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Campus not found.")
    if payload.assigned_attendant_id:
        att = db.query(User).filter(User.id == payload.assigned_attendant_id).first()
        if not att or att.role != UserRole.ATTENDANT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned user must exist and have ATTENDANT role.",
            )
    loc = PickupLocation(**payload.model_dump())
    db.add(loc)
    db.flush()
    record_audit(
        db,
        actor_id=current_admin.id,
        action="PICKUP_LOCATION_CREATED",
        entity_type="PickupLocation",
        entity_id=loc.id,
        new_values={"name": loc.name},
    )
    db.commit()
    db.refresh(loc)
    return loc


@router.patch("/pickup-locations/{loc_id}", response_model=PickupLocationOut)
def update_pickup_location(
    loc_id: int,
    payload: PickupLocationUpdate,
    db: Session = Depends(get_db),
):
    loc = db.query(PickupLocation).filter(PickupLocation.id == loc_id).first()
    if not loc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pickup location not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(loc, field, value)
    db.commit()
    db.refresh(loc)
    return loc


# --- Procurement Cycles ---
@router.get("/cycles", response_model=list[CycleOut])
def admin_list_cycles(db: Session = Depends(get_db)):
    cycles = (
        db.query(ProcurementCycle)
        .options(
            joinedload(ProcurementCycle.product),
            joinedload(ProcurementCycle.campus),
            joinedload(ProcurementCycle.pickup_location),
        )
        .order_by(ProcurementCycle.created_at.desc())
        .all()
    )
    return [serialize_cycle(db, c) for c in cycles]


@router.post("/cycles", response_model=CycleOut, status_code=status.HTTP_201_CREATED)
def create_cycle(
    payload: CycleCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product not found.")
    campus = db.query(Campus).filter(Campus.id == payload.campus_id).first()
    if not campus:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Campus not found.")

    cycle = ProcurementCycle(
        **payload.model_dump(),
        status=CycleStatus.DRAFT,
        created_by=current_admin.id,
    )
    db.add(cycle)
    db.flush()
    record_audit(
        db,
        actor_id=current_admin.id,
        action="CYCLE_CREATED",
        entity_type="ProcurementCycle",
        entity_id=cycle.id,
        new_values={
            "title": cycle.title,
            "minimum_target_quantity": str(cycle.minimum_target_quantity),
            "unit": cycle.unit,
        },
    )
    db.commit()
    db.refresh(cycle)
    return serialize_cycle(db, cycle)


@router.patch("/cycles/{cycle_id}", response_model=CycleOut)
def update_cycle(
    cycle_id: int,
    payload: CycleUpdate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cycle = db.query(ProcurementCycle).filter(ProcurementCycle.id == cycle_id).first()
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(cycle, field, value)
    db.commit()
    db.refresh(cycle)
    return serialize_cycle(db, cycle)


@router.post("/cycles/{cycle_id}/status", response_model=CycleOut)
def transition_cycle_status(
    cycle_id: int,
    payload: CycleStatusTransition,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cycle = db.query(ProcurementCycle).filter(ProcurementCycle.id == cycle_id).first()
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle not found.")

    allowed = ALLOWED_CYCLE_TRANSITIONS.get(cycle.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition cycle from {cycle.status.value} to {payload.status.value}.",
        )

    old_status = cycle.status
    cycle.status = payload.status
    if payload.new_deadline:
        cycle.payment_deadline = payload.new_deadline

    # Notify affected students on key transitions
    if payload.status == CycleStatus.TARGET_REACHED:
        uids = [o.student_id for o in db.query(Order).filter(Order.cycle_id == cycle.id).all()]
        notify_users(
            db,
            user_ids=uids,
            title="Procurement target reached!",
            message=f"'{cycle.title}' reached its confirmed paid target. Procurement will proceed shortly.",
            notification_type=NotificationType.TARGET_REACHED,
        )
    elif payload.status == CycleStatus.FAILED:
        req_uids = [r.student_id for r in db.query(ProductRequest).filter(ProductRequest.cycle_id == cycle.id).all()]
        ord_uids = [o.student_id for o in db.query(Order).filter(Order.cycle_id == cycle.id).all()]
        notify_users(
            db,
            user_ids=req_uids + ord_uids,
            title="Procurement cycle unsuccessful",
            message=(
                f"'{cycle.title}' did not meet its target. "
                + (payload.reason or "You may request a refund or consent to join the next cycle.")
            ),
            notification_type=NotificationType.CYCLE_FAILED,
        )

    record_audit(
        db,
        actor_id=current_admin.id,
        action="CYCLE_STATUS_CHANGED",
        entity_type="ProcurementCycle",
        entity_id=cycle.id,
        old_values={"status": old_status.value},
        new_values={"status": payload.status.value, "reason": payload.reason},
    )
    db.commit()
    db.refresh(cycle)
    return serialize_cycle(db, cycle)


# --- Demand Management & CSV Export ---
@router.get("/requests", response_model=list[ProductRequestOut])
def admin_list_requests(
    cycle_id: int | None = Query(default=None),
    product_id: int | None = Query(default=None),
    request_status: RequestStatus | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(ProductRequest).options(
        joinedload(ProductRequest.student),
        joinedload(ProductRequest.cycle),
        joinedload(ProductRequest.product),
    )
    if cycle_id:
        q = q.filter(ProductRequest.cycle_id == cycle_id)
    if product_id:
        q = q.filter(ProductRequest.product_id == product_id)
    if request_status:
        q = q.filter(ProductRequest.request_status == request_status)
    rows = q.order_by(ProductRequest.created_at.desc()).all()
    return [
        ProductRequestOut(
            id=r.id,
            student_id=r.student_id,
            student_name=r.student.full_name if r.student else None,
            cycle_id=r.cycle_id,
            cycle_title=r.cycle.title if r.cycle else None,
            product_id=r.product_id,
            product_name=r.product.name if r.product else None,
            requested_quantity=r.requested_quantity,
            unit=r.unit,
            request_status=r.request_status,
            note=r.note,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.get("/requests/export-csv")
def export_demand_csv(
    cycle_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(ProductRequest).options(
        joinedload(ProductRequest.student),
        joinedload(ProductRequest.cycle),
        joinedload(ProductRequest.product),
    )
    if cycle_id:
        q = q.filter(ProductRequest.cycle_id == cycle_id)
    rows = q.order_by(ProductRequest.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Request ID", "Cycle", "Product", "Student Name", "Student Email", "Quantity", "Unit", "Status", "Note", "Created At"]
    )
    for r in rows:
        writer.writerow([
            r.id,
            r.cycle.title if r.cycle else "",
            r.product.name if r.product else "",
            r.student.full_name if r.student else "",
            r.student.email if r.student else "",
            str(r.requested_quantity),
            r.unit,
            r.request_status.value,
            r.note or "",
            r.created_at.isoformat(),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=slashit-demand-export.csv"},
    )


# --- Supplier Quotations ---
@router.get("/quotations", response_model=list[SupplierQuotationOut])
def list_quotations(
    cycle_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(SupplierQuotation)
    if cycle_id:
        q = q.filter(SupplierQuotation.cycle_id == cycle_id)
    return q.order_by(SupplierQuotation.created_at.desc()).all()


@router.post("/quotations", response_model=SupplierQuotationOut, status_code=status.HTTP_201_CREATED)
def create_quotation(
    payload: SupplierQuotationCreate,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cycle = db.query(ProcurementCycle).filter(ProcurementCycle.id == payload.cycle_id).first()
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle not found.")

    data = payload.model_dump()
    if not data.get("quotation_date"):
        data["quotation_date"] = datetime.now(timezone.utc)
    quote = SupplierQuotation(**data, created_by=current_admin.id)
    db.add(quote)
    db.flush()
    record_audit(
        db,
        actor_id=current_admin.id,
        action="SUPPLIER_QUOTATION_RECORDED",
        entity_type="SupplierQuotation",
        entity_id=quote.id,
        new_values={
            "cycle_id": quote.cycle_id,
            "supplier_name": quote.supplier_name,
            "product_cost": str(quote.product_cost),
        },
    )
    db.commit()
    db.refresh(quote)
    return quote


# --- Pricing & Unit Economics ---
@router.post("/pricing/calculate")
def calculate_pricing(
    payload: PricingCalculateRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cycle = db.query(ProcurementCycle).filter(ProcurementCycle.id == payload.cycle_id).first()
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle not found.")

    calc = calculate_unit_economics(
        supplier_product_cost=payload.supplier_product_cost,
        transport_cost=payload.transport_cost,
        packaging_cost=payload.packaging_cost,
        handling_labour_cost=payload.handling_labour_cost,
        payment_charges=payload.payment_charges,
        expected_losses_cost=payload.expected_losses_cost,
        other_variable_costs=payload.other_variable_costs,
        saleable_quantity=payload.saleable_quantity,
        selling_price_per_unit=payload.selling_price_per_unit,
    )

    snapshot_id = None
    if payload.save_snapshot:
        if calc["is_negative_contribution"]:
            if not payload.override_negative_margin or not (payload.override_reason or "").strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Negative contribution margin detected. To save this snapshot, you must "
                        "explicitly override the warning and provide an explanation for the audit log."
                    ),
                )
        snap = CyclePricingSnapshot(
            cycle_id=cycle.id,
            supplier_product_cost=payload.supplier_product_cost,
            transport_cost=payload.transport_cost,
            packaging_cost=payload.packaging_cost,
            handling_labour_cost=payload.handling_labour_cost,
            payment_charges=payload.payment_charges,
            expected_losses_cost=payload.expected_losses_cost,
            other_variable_costs=payload.other_variable_costs,
            fixed_operating_costs=payload.fixed_operating_costs,
            saleable_quantity=payload.saleable_quantity,
            selling_price_per_unit=payload.selling_price_per_unit,
            total_variable_cost=calc["total_variable_cost"],
            unit_variable_cost=calc["unit_variable_cost"],
            contribution_per_unit=calc["contribution_per_unit"],
            expected_revenue=calc["expected_revenue"],
            expected_contribution=calc["expected_contribution"],
            override_negative_margin=payload.override_negative_margin,
            override_reason=payload.override_reason,
            created_by=current_admin.id,
        )
        db.add(snap)
        db.flush()
        snapshot_id = snap.id
        record_audit(
            db,
            actor_id=current_admin.id,
            action="PRICING_SNAPSHOT_SAVED",
            entity_type="CyclePricingSnapshot",
            entity_id=snap.id,
            new_values={
                "selling_price_per_unit": str(snap.selling_price_per_unit),
                "unit_variable_cost": str(snap.unit_variable_cost),
                "expected_contribution": str(snap.expected_contribution),
                "override_negative_margin": snap.override_negative_margin,
                "override_reason": snap.override_reason,
            },
        )
        db.commit()

    return {
        "cycle_id": cycle.id,
        "snapshot_id": snapshot_id,
        "total_variable_cost": str(calc["total_variable_cost"]),
        "unit_variable_cost": str(calc["unit_variable_cost"]),
        "contribution_per_unit": str(calc["contribution_per_unit"]),
        "expected_revenue": str(calc["expected_revenue"]),
        "expected_contribution": str(calc["expected_contribution"]),
        "fixed_operating_costs": str(payload.fixed_operating_costs),
        "is_negative_contribution": calc["is_negative_contribution"],
    }


@router.get("/pricing/snapshots", response_model=list[PricingSnapshotOut])
def list_pricing_snapshots(cycle_id: int = Query(...), db: Session = Depends(get_db)):
    return (
        db.query(CyclePricingSnapshot)
        .filter(CyclePricingSnapshot.cycle_id == cycle_id)
        .order_by(CyclePricingSnapshot.created_at.desc())
        .all()
    )


# --- Offers (Versioned Publication) ---
@router.post("/offers/publish", response_model=OfferOut, status_code=status.HTTP_201_CREATED)
def publish_offer(
    payload: OfferPublishRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cycle = (
        db.query(ProcurementCycle)
        .options(joinedload(ProcurementCycle.product))
        .filter(ProcurementCycle.id == payload.cycle_id)
        .first()
    )
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle not found.")

    if cycle.status != CycleStatus.DEMAND_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Offers can only be published after the cycle enters Demand Review.",
        )

    if not payload.pricing_snapshot_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "A saved pricing snapshot (pricing_snapshot_id) is required before publishing an offer. "
                "Calculate and save unit economics first."
            ),
        )

    snap = (
        db.query(CyclePricingSnapshot)
        .filter(
            CyclePricingSnapshot.id == payload.pricing_snapshot_id,
            CyclePricingSnapshot.cycle_id == cycle.id,
        )
        .first()
    )
    if not snap:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pricing snapshot not found for this procurement cycle.",
        )

    price_differs = Decimal(str(payload.selling_price_per_unit)) != Decimal(str(snap.selling_price_per_unit))
    if price_differs and not (
        payload.override_negative_margin and (payload.override_reason or "").strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Published selling price ({payload.selling_price_per_unit}) must match the approved "
                f"pricing snapshot ({snap.selling_price_per_unit}), or provide an explicit override "
                "with a written reason."
            ),
        )

    if (snap.expected_contribution < 0 or snap.contribution_per_unit < 0) and not (
        payload.override_negative_margin and (payload.override_reason or "").strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot publish an offer with negative contribution without an explicit override reason.",
        )

    # Also evaluate effective contribution if price was overridden lower than snapshot unit variable cost
    effective_unit_contrib = Decimal(str(payload.selling_price_per_unit)) - Decimal(str(snap.unit_variable_cost))
    if effective_unit_contrib < 0 and not (
        payload.override_negative_margin and (payload.override_reason or "").strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Published selling price is below unit variable cost. Explicit override and reason required.",
        )

    # Supersede previous published offer versions for this cycle
    prev_offers = (
        db.query(Offer)
        .filter(Offer.cycle_id == cycle.id, Offer.status == OfferStatus.PUBLISHED)
        .all()
    )
    max_version = (
        db.query(func.coalesce(func.max(Offer.version), 0))
        .filter(Offer.cycle_id == cycle.id)
        .scalar()
        or 0
    )
    for po in prev_offers:
        po.status = OfferStatus.SUPERSEDED

    new_offer = Offer(
        cycle_id=cycle.id,
        version=int(max_version) + 1,
        product_id=cycle.product_id,
        unit=cycle.unit,
        selling_price_per_unit=payload.selling_price_per_unit,
        product_description=payload.product_description,
        quality_details=payload.quality_details,
        cancellation_conditions=payload.cancellation_conditions,
        pickup_info=payload.pickup_info,
        available_quantity=payload.available_quantity,
        payment_deadline=payload.payment_deadline or cycle.payment_deadline,
        pricing_snapshot_id=payload.pricing_snapshot_id,
        status=OfferStatus.PUBLISHED,
        created_by=current_admin.id,
        published_at=datetime.now(timezone.utc),
    )
    db.add(new_offer)
    cycle.status = CycleStatus.OFFER_PUBLISHED
    db.flush()

    # Notify students who submitted requests for this cycle
    req_student_ids = [
        r.student_id
        for r in db.query(ProductRequest)
        .filter(
            ProductRequest.cycle_id == cycle.id,
            ProductRequest.request_status != RequestStatus.CANCELLED,
        )
        .all()
    ]
    notify_users(
        db,
        user_ids=req_student_ids,
        title=f"Confirmed offer ready: {cycle.product.name} (v{new_offer.version})",
        message=(
            f"Final price for '{cycle.title}' is NGN {new_offer.selling_price_per_unit}/{new_offer.unit}. "
            "Please review and explicitly accept the offer before paying."
        ),
        notification_type=NotificationType.OFFER_PUBLISHED,
    )

    record_audit(
        db,
        actor_id=current_admin.id,
        action="OFFER_PUBLISHED" if new_offer.version == 1 else "OFFER_VERSION_PUBLISHED",
        entity_type="Offer",
        entity_id=new_offer.id,
        new_values={
            "cycle_id": cycle.id,
            "version": new_offer.version,
            "selling_price_per_unit": str(new_offer.selling_price_per_unit),
            "override_reason": payload.override_reason,
        },
    )
    db.commit()
    db.refresh(new_offer)

    return OfferOut(
        id=new_offer.id,
        cycle_id=new_offer.cycle_id,
        cycle_title=cycle.title,
        version=new_offer.version,
        product_id=new_offer.product_id,
        product_name=cycle.product.name,
        unit=new_offer.unit,
        selling_price_per_unit=new_offer.selling_price_per_unit,
        product_description=new_offer.product_description,
        quality_details=new_offer.quality_details,
        cancellation_conditions=new_offer.cancellation_conditions,
        pickup_info=new_offer.pickup_info,
        available_quantity=new_offer.available_quantity,
        payment_deadline=new_offer.payment_deadline,
        pricing_snapshot_id=new_offer.pricing_snapshot_id,
        status=new_offer.status,
        published_at=new_offer.published_at,
        created_at=new_offer.created_at,
    )


# --- Orders & Payments ---
@router.get("/orders", response_model=list[OrderOut])
def admin_list_orders(
    cycle_id: int | None = Query(default=None),
    order_status: OrderStatus | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Order).options(
        joinedload(Order.student),
        joinedload(Order.cycle).joinedload(ProcurementCycle.product),
        joinedload(Order.cycle).joinedload(ProcurementCycle.pickup_location),
        joinedload(Order.offer),
        joinedload(Order.payments),
        joinedload(Order.collection),
        joinedload(Order.feedback),
    )
    if cycle_id:
        q = q.filter(Order.cycle_id == cycle_id)
    if order_status:
        q = q.filter(Order.order_status == order_status)
    if search:
        term = f"%{search.strip()}%"
        q = q.join(User, Order.student_id == User.id).filter(
            or_(Order.order_reference.ilike(term), User.full_name.ilike(term), User.email.ilike(term))
        )
    orders = q.order_by(Order.created_at.desc()).all()
    return [serialize_order(o) for o in orders]


@router.get("/payments", response_model=list[PaymentOut])
def admin_list_payments(
    payment_status: PaymentStatus | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Payment)
    if payment_status:
        q = q.filter(Payment.payment_status == payment_status)
    return q.order_by(Payment.created_at.desc()).all()


@router.post("/payments/{payment_id}/verify", response_model=PaymentOut)
def verify_payment(
    payment_id: int,
    payload: PaymentVerifyRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .options(joinedload(Payment.order).joinedload(Order.cycle))
        .filter(Payment.id == payment_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    if payment.payment_status == PaymentStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment has already been verified. Duplicate confirmation prevented.",
        )

    old_status = payment.payment_status
    order = payment.order

    if payload.action == "APPROVE":
        payment.payment_status = PaymentStatus.PAID
        payment.verified_by = current_admin.id
        payment.verified_at = datetime.now(timezone.utc)
        if payload.provider_reference:
            payment.provider_reference = payload.provider_reference
        if payload.notes:
            payment.notes = payload.notes

        order.order_status = OrderStatus.PAYMENT_VERIFIED

        notify_user(
            db,
            user_id=order.student_id,
            title="Payment verified",
            message=(
                f"Your payment ({payment.payment_reference}) for order {order.order_reference} "
                "has been verified against our bank record. Thank you!"
            ),
            notification_type=NotificationType.PAYMENT_VERIFIED,
        )
    else:
        payment.payment_status = PaymentStatus.FAILED
        payment.verified_by = current_admin.id
        payment.verified_at = datetime.now(timezone.utc)
        payment.notes = payload.notes or "Payment could not be confirmed."

    record_audit(
        db,
        actor_id=current_admin.id,
        action=f"PAYMENT_{payload.action}",
        entity_type="Payment",
        entity_id=payment.id,
        old_values={"payment_status": old_status.value},
        new_values={
            "payment_status": payment.payment_status.value,
            "provider_reference": payment.provider_reference,
            "notes": payload.notes,
        },
    )
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/orders/{order_id}/status", response_model=OrderOut)
def admin_update_order_status(
    order_id: int,
    payload: OrderStatusUpdateRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(
            joinedload(Order.student),
            joinedload(Order.cycle).joinedload(ProcurementCycle.product),
            joinedload(Order.cycle).joinedload(ProcurementCycle.pickup_location),
            joinedload(Order.offer),
            joinedload(Order.payments),
            joinedload(Order.collection),
            joinedload(Order.feedback),
        )
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    allowed = ALLOWED_ORDER_TRANSITIONS.get(order.order_status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid order transition from {order.order_status.value} to {payload.status.value}.",
        )

    # Extra guard: never mark unpaid order ready or collected
    if payload.status in (OrderStatus.READY_FOR_PICKUP, OrderStatus.COLLECTED):
        has_paid = any(p.payment_status == PaymentStatus.PAID for p in order.payments)
        if not has_paid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot mark an unpaid order as ready for pickup or collected.",
            )

    old_status = order.order_status
    order.order_status = payload.status

    if payload.status == OrderStatus.READY_FOR_PICKUP:
        if not order.collection and order.cycle.pickup_location_id:
            db.add(
                Collection(
                    order_id=order.id,
                    pickup_location_id=order.cycle.pickup_location_id,
                    collection_status=CollectionStatus.READY,
                    collection_reference=generate_reference("COL"),
                )
            )
        notify_user(
            db,
            user_id=order.student_id,
            title="Order ready for pickup!",
            message=f"Order {order.order_reference} is ready for collection. Bring your order reference.",
            notification_type=NotificationType.ORDER_READY,
        )

    record_audit(
        db,
        actor_id=current_admin.id,
        action="ORDER_STATUS_UPDATED",
        entity_type="Order",
        entity_id=order.id,
        old_values={"order_status": old_status.value},
        new_values={"order_status": payload.status.value, "notes": payload.notes},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(order)


# --- Refunds ---
@router.get("/refunds", response_model=list[RefundOut])
def admin_list_refunds(db: Session = Depends(get_db)):
    rows = db.query(Refund).options(joinedload(Refund.order)).order_by(Refund.created_at.desc()).all()
    return [
        RefundOut(
            id=r.id,
            order_id=r.order_id,
            order_reference=r.order.order_reference if r.order else None,
            amount=r.amount,
            reason=r.reason,
            refund_method=r.refund_method,
            refund_reference=r.refund_reference,
            refund_status=r.refund_status,
            initiated_by=r.initiated_by,
            completed_at=r.completed_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/refunds", response_model=RefundOut, status_code=status.HTTP_201_CREATED)
def initiate_refund(
    payload: RefundCreateRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    order_q = db.query(Order).filter(Order.id == payload.order_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        order_q = order_q.with_for_update()
    order = order_q.first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.order_status == OrderStatus.REFUNDED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This order has already been fully refunded.",
        )

    payments = db.query(Payment).filter(Payment.order_id == order.id).all()
    eligible_paid = [
        p for p in payments if p.payment_status in (PaymentStatus.PAID, PaymentStatus.REFUND_PENDING)
    ]
    if not eligible_paid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refunds can only be initiated for orders with a verified PAID payment.",
        )

    existing_refunds = db.query(Refund).filter(Refund.order_id == order.id).all()
    active_refund = next(
        (r for r in existing_refunds if r.refund_status in (RefundStatus.INITIATED, RefundStatus.PROCESSING)),
        None,
    )
    if active_refund:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active refund is already in progress for this order. Complete or fail it first.",
        )

    total_paid = sum((Decimal(str(p.amount)) for p in eligible_paid), Decimal("0.00"))
    already_refunded = sum(
        (Decimal(str(r.amount)) for r in existing_refunds if r.refund_status == RefundStatus.COMPLETED),
        Decimal("0.00"),
    )
    remaining_refundable = total_paid - already_refunded
    requested_refund = Decimal(str(payload.amount))

    if remaining_refundable <= Decimal("0.00"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This order has already been fully refunded.",
        )
    if requested_refund > remaining_refundable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Refund amount ({requested_refund}) exceeds remaining refundable amount "
                f"({remaining_refundable})."
            ),
        )

    refund = Refund(
        order_id=order.id,
        amount=requested_refund,
        reason=payload.reason,
        refund_method=payload.refund_method,
        refund_status=RefundStatus.INITIATED,
        initiated_by=current_admin.id,
    )
    db.add(refund)
    order.order_status = OrderStatus.REFUND_PENDING
    for p in eligible_paid:
        if p.payment_status == PaymentStatus.PAID:
            p.payment_status = PaymentStatus.REFUND_PENDING

    notify_user(
        db,
        user_id=order.student_id,
        title="Refund initiated",
        message=f"A refund of NGN {requested_refund} has been initiated for order {order.order_reference}.",
        notification_type=NotificationType.REFUND_INITIATED,
    )
    record_audit(
        db,
        actor_id=current_admin.id,
        action="REFUND_INITIATED",
        entity_type="Refund",
        entity_id=order.id,
        new_values={
            "amount": str(requested_refund),
            "remaining_before": str(remaining_refundable),
            "reason": payload.reason,
        },
    )
    db.commit()
    db.refresh(refund)
    return RefundOut(
        id=refund.id,
        order_id=refund.order_id,
        order_reference=order.order_reference,
        amount=refund.amount,
        reason=refund.reason,
        refund_method=refund.refund_method,
        refund_reference=refund.refund_reference,
        refund_status=refund.refund_status,
        initiated_by=refund.initiated_by,
        completed_at=refund.completed_at,
        created_at=refund.created_at,
    )


@router.post("/refunds/{refund_id}/complete", response_model=RefundOut)
def complete_refund(
    refund_id: int,
    payload: RefundCompleteRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    refund_query = db.query(Refund).filter(Refund.id == refund_id)

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        refund_query = refund_query.with_for_update()

    refund = refund_query.first()

    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund not found.",
        )

    if refund.refund_status not in (
        RefundStatus.INITIATED,
        RefundStatus.PROCESSING,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only initiated or processing refunds can be completed.",
        )

    refund.refund_status = RefundStatus.COMPLETED
    refund.refund_reference = payload.refund_reference
    if payload.refund_method:
        refund.refund_method = payload.refund_method
    refund.completed_at = datetime.now(timezone.utc)

    order = refund.order
    all_refunds = db.query(Refund).filter(Refund.order_id == order.id).all()
    total_paid = sum(
        (Decimal(str(p.amount)) for p in order.payments if p.payment_status in (PaymentStatus.PAID, PaymentStatus.REFUND_PENDING, PaymentStatus.REFUNDED)),
        Decimal("0.00"),
    )
    total_completed_refunds = sum(
        (Decimal(str(r.amount)) for r in all_refunds if r.refund_status == RefundStatus.COMPLETED),
        Decimal("0.00"),
    )
    fully_refunded = total_completed_refunds >= total_paid

    if fully_refunded:
        order.order_status = OrderStatus.REFUNDED
        for p in order.payments:
            if p.payment_status == PaymentStatus.REFUND_PENDING:
                p.payment_status = PaymentStatus.REFUNDED
    else:
        for p in order.payments:
            if p.payment_status == PaymentStatus.REFUND_PENDING:
                p.payment_status = PaymentStatus.PAID

    notify_user(
        db,
        user_id=order.student_id,
        title="Refund completed",
        message=(
            f"Refund of NGN {refund.amount} for order {order.order_reference} is complete. "
            f"Reference: {refund.refund_reference}."
        ),
        notification_type=NotificationType.REFUND_COMPLETED,
    )
    record_audit(
        db,
        actor_id=current_admin.id,
        action="REFUND_COMPLETED",
        entity_type="Refund",
        entity_id=refund.id,
        new_values={"refund_reference": refund.refund_reference, "amount": str(refund.amount)},
    )
    db.commit()
    db.refresh(refund)
    return RefundOut(
        id=refund.id,
        order_id=refund.order_id,
        order_reference=order.order_reference,
        amount=refund.amount,
        reason=refund.reason,
        refund_method=refund.refund_method,
        refund_reference=refund.refund_reference,
        refund_status=refund.refund_status,
        initiated_by=refund.initiated_by,
        completed_at=refund.completed_at,
        created_at=refund.created_at,
    )


# --- Feedback & Audit Logs ---
@router.get("/feedback", response_model=list[FeedbackOut])
def admin_list_feedback(db: Session = Depends(get_db)):
    rows = (
        db.query(Feedback)
        .options(joinedload(Feedback.student), joinedload(Feedback.order))
        .order_by(Feedback.created_at.desc())
        .all()
    )
    return [
        FeedbackOut(
            id=fb.id,
            student_id=fb.student_id,
            student_name=fb.student.full_name if fb.student else None,
            order_id=fb.order_id,
            order_reference=fb.order.order_reference if fb.order else None,
            overall_rating=fb.overall_rating,
            quality_rating=fb.quality_rating,
            quantity_accuracy_rating=fb.quantity_accuracy_rating,
            pickup_rating=fb.pickup_rating,
            would_reorder=fb.would_reorder,
            comment=fb.comment,
            not_switching_reason=fb.not_switching_reason,
            created_at=fb.created_at,
        )
        for fb in rows
    ]


@router.get("/audit-logs", response_model=list[AuditLogOut])
def admin_list_audit_logs(limit: int = Query(default=100, le=500), db: Session = Depends(get_db)):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
