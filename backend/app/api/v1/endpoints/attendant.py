from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_attendant
from app.db.session import get_db
from app.models.entities import Collection, Order, PickupLocation, ProcurementCycle, User
from app.models.enums import CollectionStatus, NotificationType, OrderStatus, PaymentStatus, UserRole
from app.schemas.common import (
    CollectionConfirmRequest,
    CollectionIssueRequest,
    OrderOut,
    PickupLocationOut,
)
from app.services.audit import record_audit
from app.services.notifications import notify_user
from app.services.payments import generate_reference
from app.services.serializers import serialize_order

router = APIRouter(prefix="/attendant", tags=["Attendant"], dependencies=[Depends(require_attendant)])


@router.get("/locations", response_model=list[PickupLocationOut])
def get_assigned_locations(
    current_user: User = Depends(require_attendant),
    db: Session = Depends(get_db),
):
    q = db.query(PickupLocation)
    if current_user.role == UserRole.ATTENDANT:
        q = q.filter(PickupLocation.assigned_attendant_id == current_user.id)
    return q.order_by(PickupLocation.name).all()


@router.get("/orders", response_model=list[OrderOut])
def list_pickup_orders(
    pickup_location_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(require_attendant),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Order)
        .join(ProcurementCycle, Order.cycle_id == ProcurementCycle.id)
        .options(
            joinedload(Order.student),
            joinedload(Order.cycle).joinedload(ProcurementCycle.product),
            joinedload(Order.cycle).joinedload(ProcurementCycle.pickup_location),
            joinedload(Order.offer),
            joinedload(Order.payments),
            joinedload(Order.collection),
            joinedload(Order.feedback),
        )
        .filter(Order.order_status.in_([OrderStatus.READY_FOR_PICKUP, OrderStatus.COLLECTED]))
    )

    if current_user.role == UserRole.ATTENDANT:
        assigned_ids = [
            loc.id
            for loc in db.query(PickupLocation)
            .filter(PickupLocation.assigned_attendant_id == current_user.id)
            .all()
        ]
        if not assigned_ids:
            return []
        q = q.filter(ProcurementCycle.pickup_location_id.in_(assigned_ids))

    if pickup_location_id:
        q = q.filter(ProcurementCycle.pickup_location_id == pickup_location_id)

    if search:
        term = f"%{search.strip()}%"
        q = q.join(User, Order.student_id == User.id).filter(
            or_(
                Order.order_reference.ilike(term),
                User.full_name.ilike(term),
                User.phone.ilike(term),
            )
        )

    orders = q.order_by(Order.updated_at.desc()).all()
    return [serialize_order(o) for o in orders]


@router.post("/orders/{order_id}/collect", response_model=OrderOut)
def confirm_collection(
    order_id: int,
    payload: CollectionConfirmRequest,
    current_user: User = Depends(require_attendant),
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

    # Scope attendant strictly to assigned pickup location
    if current_user.role == UserRole.ATTENDANT:
        loc = order.cycle.pickup_location if order.cycle else None
        if not loc or loc.assigned_attendant_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This order is not assigned to your pickup location.",
            )

    # STRICT: prevent duplicate collection
    if order.order_status == OrderStatus.COLLECTED or (
        order.collection and order.collection.collection_status == CollectionStatus.COLLECTED
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order has already been collected. Duplicate collection prevented.",
        )

    # STRICT: prevent unpaid collection
    has_paid = any(p.payment_status == PaymentStatus.PAID for p in order.payments)
    if not has_paid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot release an unpaid order.",
        )

    if order.order_status != OrderStatus.READY_FOR_PICKUP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order is not ready for pickup (current status: {order.order_status.value}).",
        )

    now = datetime.now(timezone.utc)
    if order.collection:
        order.collection.collection_status = CollectionStatus.COLLECTED
        order.collection.attendant_id = current_user.id
        order.collection.collected_at = now
        if payload.notes:
            order.collection.notes = payload.notes
    else:
        loc_id = order.cycle.pickup_location_id
        if not loc_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No pickup location configured for this cycle.",
            )
        col = Collection(
            order_id=order.id,
            attendant_id=current_user.id,
            pickup_location_id=loc_id,
            collection_status=CollectionStatus.COLLECTED,
            collection_reference=generate_reference("COL"),
            collected_at=now,
            notes=payload.notes,
        )
        db.add(col)

    order.order_status = OrderStatus.COLLECTED
    notify_user(
        db,
        user_id=order.student_id,
        title="Order collected",
        message=(
            f"Order {order.order_reference} has been marked collected. "
            "Please share quick feedback on your experience!"
        ),
        notification_type=NotificationType.ORDER_COLLECTED,
    )
    record_audit(
        db,
        actor_id=current_user.id,
        action="COLLECTION_CONFIRMED",
        entity_type="Order",
        entity_id=order.id,
        new_values={"order_reference": order.order_reference, "notes": payload.notes},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(order)


@router.post("/orders/{order_id}/issue", response_model=OrderOut)
def report_collection_issue(
    order_id: int,
    payload: CollectionIssueRequest,
    current_user: User = Depends(require_attendant),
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

    # Scope attendant strictly to assigned pickup location
    if current_user.role == UserRole.ATTENDANT:
        loc = order.cycle.pickup_location if order.cycle else None
        if not loc or loc.assigned_attendant_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This order is not assigned to your pickup location.",
            )

    if order.collection:
        order.collection.collection_status = CollectionStatus.ISSUE_REPORTED
        order.collection.notes = payload.notes
        order.collection.attendant_id = current_user.id
    elif order.cycle.pickup_location_id:
        db.add(
            Collection(
                order_id=order.id,
                attendant_id=current_user.id,
                pickup_location_id=order.cycle.pickup_location_id,
                collection_status=CollectionStatus.ISSUE_REPORTED,
                collection_reference=generate_reference("COL"),
                notes=payload.notes,
            )
        )

    record_audit(
        db,
        actor_id=current_user.id,
        action="COLLECTION_ISSUE_REPORTED",
        entity_type="Order",
        entity_id=order.id,
        new_values={"notes": payload.notes},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(order)
