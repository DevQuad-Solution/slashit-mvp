from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_student
from app.db.session import get_db
from app.models.entities import (
    Feedback,
    Notification,
    Offer,
    OfferAcceptance,
    Order,
    Payment,
    ProcurementCycle,
    Product,
    ProductRequest,
    User,
)
from app.models.enums import (
    CycleStatus,
    EntityStatus,
    NotificationType,
    OfferStatus,
    OrderStatus,
    PaymentStatus,
    RequestStatus,
)
from app.schemas.common import (
    CycleOut,
    FeedbackCreateRequest,
    FeedbackOut,
    NotificationOut,
    OfferAcceptRequest,
    OfferOut,
    OrderOut,
    PaymentSubmitTransferRequest,
    ProductOut,
    ProductRequestCreate,
    ProductRequestOut,
    ProductRequestUpdate,
)
from app.services.audit import record_audit
from app.services.notifications import notify_user
from app.services.payments import generate_reference
from app.services.serializers import serialize_cycle, serialize_order

router = APIRouter(prefix="/student", tags=["Student"])


@router.get("/dashboard")
def get_student_dashboard(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    cycles = (
        db.query(ProcurementCycle)
        .options(
            joinedload(ProcurementCycle.product),
            joinedload(ProcurementCycle.campus),
            joinedload(ProcurementCycle.pickup_location),
        )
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
        .order_by(ProcurementCycle.created_at.desc())
        .all()
    )

    products = db.query(Product).filter(Product.status == EntityStatus.ACTIVE).order_by(Product.name).all()

    requests = (
        db.query(ProductRequest)
        .options(joinedload(ProductRequest.cycle), joinedload(ProductRequest.product))
        .filter(ProductRequest.student_id == current_user.id)
        .order_by(ProductRequest.created_at.desc())
        .limit(10)
        .all()
    )

    orders = (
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
        .filter(Order.student_id == current_user.id)
        .order_by(Order.created_at.desc())
        .limit(10)
        .all()
    )

    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        .count()
    )

    recent_notifications = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "campus_id": current_user.campus_id,
        },
        "active_cycles": [serialize_cycle(db, c) for c in cycles],
        "available_products": [ProductOut.model_validate(p) for p in products],
        "my_requests": [
            ProductRequestOut(
                id=r.id,
                student_id=r.student_id,
                student_name=current_user.full_name,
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
            for r in requests
        ],
        "my_orders": [serialize_order(o, include_payment_instructions=True) for o in orders],
        "unread_notifications_count": unread_count,
        "recent_notifications": [NotificationOut.model_validate(n) for n in recent_notifications],
    }


@router.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return db.query(Product).filter(Product.status == EntityStatus.ACTIVE).order_by(Product.name).all()


@router.get("/cycles", response_model=list[CycleOut])
def list_cycles(
    product_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = (
        db.query(ProcurementCycle)
        .options(
            joinedload(ProcurementCycle.product),
            joinedload(ProcurementCycle.campus),
            joinedload(ProcurementCycle.pickup_location),
        )
        .filter(ProcurementCycle.status != CycleStatus.DRAFT)
    )
    if product_id:
        q = q.filter(ProcurementCycle.product_id == product_id)
    cycles = q.order_by(ProcurementCycle.created_at.desc()).all()
    return [serialize_cycle(db, c) for c in cycles]


@router.get("/cycles/{cycle_id}", response_model=CycleOut)
def get_cycle_detail(cycle_id: int, db: Session = Depends(get_db)):
    cycle = (
        db.query(ProcurementCycle)
        .options(
            joinedload(ProcurementCycle.product),
            joinedload(ProcurementCycle.campus),
            joinedload(ProcurementCycle.pickup_location),
        )
        .filter(ProcurementCycle.id == cycle_id, ProcurementCycle.status != CycleStatus.DRAFT)
        .first()
    )
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procurement cycle not found.")
    return serialize_cycle(db, cycle)


# --- Product Requests ---
@router.post("/requests", response_model=ProductRequestOut, status_code=status.HTTP_201_CREATED)
def submit_request(
    payload: ProductRequestCreate,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    cycle = (
        db.query(ProcurementCycle)
        .options(joinedload(ProcurementCycle.product))
        .filter(ProcurementCycle.id == payload.cycle_id)
        .first()
    )
    if not cycle:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Procurement cycle not found.")
    if cycle.status != CycleStatus.REQUESTS_OPEN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This procurement cycle is not currently accepting new requests.",
        )

    unit = payload.unit.strip() if payload.unit else cycle.unit
    if unit.lower() != cycle.unit.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Requests for this cycle must be specified in '{cycle.unit}'. Local measurements are not assumed equal.",
        )

    req = ProductRequest(
        student_id=current_user.id,
        cycle_id=cycle.id,
        product_id=cycle.product_id,
        requested_quantity=payload.requested_quantity,
        unit=cycle.unit,
        request_status=RequestStatus.SUBMITTED,
        note=payload.note,
    )
    db.add(req)
    db.flush()

    notify_user(
        db,
        user_id=current_user.id,
        title="Request submitted",
        message=(
            f"Your request for {req.requested_quantity}{req.unit} of {cycle.product.name} "
            f"in '{cycle.title}' has been recorded. Note: a request is not a confirmed purchase."
        ),
        notification_type=NotificationType.REQUEST_SUBMITTED,
    )
    record_audit(
        db,
        actor_id=current_user.id,
        action="REQUEST_SUBMITTED",
        entity_type="ProductRequest",
        entity_id=req.id,
        new_values={
            "cycle_id": cycle.id,
            "requested_quantity": str(req.requested_quantity),
            "unit": req.unit,
        },
    )
    db.commit()
    db.refresh(req)

    return ProductRequestOut(
        id=req.id,
        student_id=req.student_id,
        student_name=current_user.full_name,
        cycle_id=req.cycle_id,
        cycle_title=cycle.title,
        product_id=req.product_id,
        product_name=cycle.product.name,
        requested_quantity=req.requested_quantity,
        unit=req.unit,
        request_status=req.request_status,
        note=req.note,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


@router.get("/requests", response_model=list[ProductRequestOut])
def list_my_requests(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ProductRequest)
        .options(joinedload(ProductRequest.cycle), joinedload(ProductRequest.product))
        .filter(ProductRequest.student_id == current_user.id)
        .order_by(ProductRequest.created_at.desc())
        .all()
    )
    return [
        ProductRequestOut(
            id=r.id,
            student_id=r.student_id,
            student_name=current_user.full_name,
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


@router.patch("/requests/{request_id}", response_model=ProductRequestOut)
def update_my_request(
    request_id: int,
    payload: ProductRequestUpdate,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    req = (
        db.query(ProductRequest)
        .options(joinedload(ProductRequest.cycle), joinedload(ProductRequest.product))
        .filter(ProductRequest.id == request_id, ProductRequest.student_id == current_user.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.request_status in (RequestStatus.CONVERTED_TO_ORDER, RequestStatus.CANCELLED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only open, uncommitted requests can be modified.",
        )
    if req.cycle.status != CycleStatus.REQUESTS_OPEN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This cycle is no longer open for request changes.",
        )

    if payload.requested_quantity is not None:
        req.requested_quantity = payload.requested_quantity
    if payload.note is not None:
        req.note = payload.note
    req.request_status = RequestStatus.UPDATED
    db.commit()
    db.refresh(req)

    return ProductRequestOut(
        id=req.id,
        student_id=req.student_id,
        student_name=current_user.full_name,
        cycle_id=req.cycle_id,
        cycle_title=req.cycle.title,
        product_id=req.product_id,
        product_name=req.product.name,
        requested_quantity=req.requested_quantity,
        unit=req.unit,
        request_status=req.request_status,
        note=req.note,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


@router.delete("/requests/{request_id}")
def cancel_my_request(
    request_id: int,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    req = (
        db.query(ProductRequest)
        .filter(ProductRequest.id == request_id, ProductRequest.student_id == current_user.id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.request_status == RequestStatus.CONVERTED_TO_ORDER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Converted orders cannot be cancelled here. Follow the refund policy.",
        )
    req.request_status = RequestStatus.CANCELLED
    db.commit()
    return {"message": "Request cancelled successfully."}


# --- Offers ---
@router.get("/offers", response_model=list[OfferOut])
def list_published_offers(
    cycle_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Offer)
        .options(joinedload(Offer.cycle), joinedload(Offer.product))
        .filter(Offer.status == OfferStatus.PUBLISHED)
    )
    if cycle_id:
        q = q.filter(Offer.cycle_id == cycle_id)
    offers = q.order_by(Offer.published_at.desc()).all()
    return [
        OfferOut(
            id=o.id,
            cycle_id=o.cycle_id,
            cycle_title=o.cycle.title if o.cycle else None,
            version=o.version,
            product_id=o.product_id,
            product_name=o.product.name if o.product else None,
            unit=o.unit,
            selling_price_per_unit=o.selling_price_per_unit,
            product_description=o.product_description,
            quality_details=o.quality_details,
            cancellation_conditions=o.cancellation_conditions,
            pickup_info=o.pickup_info,
            available_quantity=o.available_quantity,
            payment_deadline=o.payment_deadline,
            pricing_snapshot_id=o.pricing_snapshot_id,
            status=o.status,
            published_at=o.published_at,
            created_at=o.created_at,
        )
        for o in offers
    ]


@router.post("/offers/{offer_id}/accept", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def accept_offer(
    offer_id: int,
    payload: OfferAcceptRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    if not payload.confirm_terms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must explicitly accept the final offer terms before creating an order.",
        )

    # Concurrency-safe offer lookup with row-level lock on PostgreSQL
    offer_q = db.query(Offer).filter(Offer.id == offer_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        offer_q = offer_q.with_for_update()
    offer = offer_q.first()
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offer not found.")

    cycle = (
        db.query(ProcurementCycle)
        .options(joinedload(ProcurementCycle.product))
        .filter(ProcurementCycle.id == offer.cycle_id)
        .first()
    )
    if offer.status != OfferStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This offer is no longer active. Please review the latest offer version.",
        )
    if not cycle or cycle.status not in (
        CycleStatus.OFFER_PUBLISHED,
        CycleStatus.PAYMENT_OPEN,
        CycleStatus.TARGET_REACHED,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment window is not open for this procurement cycle.",
        )

    # Calculate remaining quantity accounting for all committed/active (non-cancelled, non-refunded) orders
    from sqlalchemy import func

    committed_qty_raw = (
        db.query(func.coalesce(func.sum(Order.quantity), 0))
        .filter(
            Order.offer_id == offer.id,
            Order.order_status.notin_([OrderStatus.CANCELLED, OrderStatus.REFUNDED]),
        )
        .scalar()
    )
    committed_qty = Decimal(str(committed_qty_raw or 0))
    remaining_qty = Decimal(str(offer.available_quantity)) - committed_qty
    requested_qty = Decimal(str(payload.accepted_quantity))

    if requested_qty > remaining_qty:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Insufficient quantity remaining for this offer. "
                f"Requested: {requested_qty}{offer.unit}, remaining: {max(remaining_qty, Decimal('0'))}{offer.unit}."
            ),
        )

    total_amount = (Decimal(str(payload.accepted_quantity)) * Decimal(str(offer.selling_price_per_unit))).quantize(
        Decimal("0.01")
    )

    acceptance = OfferAcceptance(
        offer_id=offer.id,
        student_id=current_user.id,
        accepted_quantity=payload.accepted_quantity,
        accepted_price=offer.selling_price_per_unit,
    )
    db.add(acceptance)
    db.flush()

    order = Order(
        order_reference=generate_reference("SLI"),
        student_id=current_user.id,
        cycle_id=offer.cycle_id,
        offer_id=offer.id,
        offer_acceptance_id=acceptance.id,
        quantity=payload.accepted_quantity,
        unit=offer.unit,
        unit_price=offer.selling_price_per_unit,
        total_amount=total_amount,
        order_status=OrderStatus.PAYMENT_PENDING,
    )
    db.add(order)
    db.flush()

    payment = Payment(
        order_id=order.id,
        payment_reference=generate_reference("PAY"),
        payment_method=payload.payment_method,
        amount=total_amount,
        payment_status=PaymentStatus.PENDING,
    )
    db.add(payment)

    # Mark student's open request on this cycle as converted (optional convenience link)
    open_requests = (
        db.query(ProductRequest)
        .filter(
            ProductRequest.student_id == current_user.id,
            ProductRequest.cycle_id == offer.cycle_id,
            ProductRequest.request_status.in_([RequestStatus.SUBMITTED, RequestStatus.UPDATED]),
        )
        .all()
    )
    for r in open_requests:
        r.request_status = RequestStatus.CONVERTED_TO_ORDER

    record_audit(
        db,
        actor_id=current_user.id,
        action="OFFER_ACCEPTED_ORDER_CREATED",
        entity_type="Order",
        entity_id=order.id,
        new_values={
            "order_reference": order.order_reference,
            "offer_id": offer.id,
            "offer_version": offer.version,
            "quantity": str(order.quantity),
            "total_amount": str(order.total_amount),
        },
    )
    db.commit()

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
        .filter(Order.id == order.id)
        .first()
    )
    return serialize_order(order, include_payment_instructions=True)


# --- Orders ---
@router.get("/orders", response_model=list[OrderOut])
def list_my_orders(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    orders = (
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
        .filter(Order.student_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [serialize_order(o, include_payment_instructions=True) for o in orders]


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_my_order(
    order_id: int,
    current_user: User = Depends(require_student),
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
        .filter(Order.id == order_id, Order.student_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return serialize_order(order, include_payment_instructions=True)


@router.post("/orders/{order_id}/submit-transfer", response_model=OrderOut)
def submit_transfer_reference(
    order_id: int,
    payload: PaymentSubmitTransferRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.payments))
        .filter(Order.id == order_id, Order.student_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not order.payments:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No payment record found.")

    payment = sorted(order.payments, key=lambda p: p.created_at, reverse=True)[0]
    if payment.payment_status == PaymentStatus.PAID:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payment is already verified as PAID.")

    payment.provider_reference = payload.provider_reference
    payment.notes = payload.notes
    payment.payment_status = PaymentStatus.VERIFYING
    db.commit()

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
        .filter(Order.id == order.id)
        .first()
    )
    return serialize_order(order, include_payment_instructions=True)


# --- Feedback ---
@router.post("/orders/{order_id}/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    order_id: int,
    payload: FeedbackCreateRequest,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.feedback))
        .filter(Order.id == order_id, Order.student_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.order_status != OrderStatus.COLLECTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Feedback can only be submitted after an order has been collected.",
        )
    if order.feedback:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Feedback has already been submitted for this order.",
        )

    fb = Feedback(
        student_id=current_user.id,
        order_id=order.id,
        overall_rating=payload.overall_rating,
        quality_rating=payload.quality_rating,
        quantity_accuracy_rating=payload.quantity_accuracy_rating,
        pickup_rating=payload.pickup_rating,
        would_reorder=payload.would_reorder,
        comment=payload.comment,
        not_switching_reason=payload.not_switching_reason,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)

    return FeedbackOut(
        id=fb.id,
        student_id=fb.student_id,
        student_name=current_user.full_name,
        order_id=fb.order_id,
        order_reference=order.order_reference,
        overall_rating=fb.overall_rating,
        quality_rating=fb.quality_rating,
        quantity_accuracy_rating=fb.quantity_accuracy_rating,
        pickup_rating=fb.pickup_rating,
        would_reorder=fb.would_reorder,
        comment=fb.comment,
        not_switching_reason=fb.not_switching_reason,
        created_at=fb.created_at,
    )


# --- Notifications ---
@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Marked as read."}
