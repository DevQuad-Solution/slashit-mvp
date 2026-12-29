from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import (
    Offer,
    Order,
    Payment,
    ProcurementCycle,
    ProductRequest,
)
from app.models.enums import OfferStatus, PaymentStatus, RequestStatus
from app.schemas.common import CycleOut, OrderOut
from app.services.payments import get_payment_provider


def serialize_cycle(db: Session, cycle: ProcurementCycle) -> CycleOut:
    # Unpaid interest: active product requests (excluding cancelled)
    req_qty = (
        db.query(func.coalesce(func.sum(ProductRequest.requested_quantity), 0))
        .filter(
            ProductRequest.cycle_id == cycle.id,
            ProductRequest.request_status != RequestStatus.CANCELLED,
        )
        .scalar()
    )
    req_qty_dec = Decimal(str(req_qty or 0))

    interested_students = (
        db.query(func.count(func.distinct(ProductRequest.student_id)))
        .filter(
            ProductRequest.cycle_id == cycle.id,
            ProductRequest.request_status != RequestStatus.CANCELLED,
        )
        .scalar()
        or 0
    )

    # STRICT BUSINESS RULE: ONLY verified PAID orders count towards confirmed procurement target!
    paid_qty = (
        db.query(func.coalesce(func.sum(Order.quantity), 0))
        .join(Payment, Payment.order_id == Order.id)
        .filter(
            Order.cycle_id == cycle.id,
            Payment.payment_status == PaymentStatus.PAID,
        )
        .scalar()
    )
    paid_qty_dec = Decimal(str(paid_qty or 0))

    target = Decimal(str(cycle.minimum_target_quantity))
    progress = float((paid_qty_dec / target) * 100) if target > 0 else 0.0
    progress = round(min(progress, 100.0), 1)

    active_offer: Optional[Offer] = (
        db.query(Offer)
        .filter(Offer.cycle_id == cycle.id, Offer.status == OfferStatus.PUBLISHED)
        .order_by(Offer.version.desc())
        .first()
    )

    return CycleOut(
        id=cycle.id,
        title=cycle.title,
        description=cycle.description,
        product_id=cycle.product_id,
        product_name=cycle.product.name if cycle.product else None,
        product_image_url=cycle.product.image_url if cycle.product else None,
        campus_id=cycle.campus_id,
        campus_name=cycle.campus.name if cycle.campus else None,
        minimum_target_quantity=cycle.minimum_target_quantity,
        maximum_quantity=cycle.maximum_quantity,
        unit=cycle.unit,
        requested_quantity_total=req_qty_dec,
        confirmed_paid_quantity=paid_qty_dec,
        progress_percent=progress,
        interested_students_count=interested_students,
        actual_procured_quantity=cycle.actual_procured_quantity,
        available_for_collection_quantity=cycle.available_for_collection_quantity,
        lost_or_wasted_quantity=cycle.lost_or_wasted_quantity,
        request_open_at=cycle.request_open_at,
        request_close_at=cycle.request_close_at,
        offer_deadline=cycle.offer_deadline,
        payment_deadline=cycle.payment_deadline,
        expected_procurement_date=cycle.expected_procurement_date,
        pickup_location_id=cycle.pickup_location_id,
        pickup_location_name=cycle.pickup_location.name if cycle.pickup_location else None,
        pickup_instructions=cycle.pickup_instructions,
        active_offer_id=active_offer.id if active_offer else None,
        active_offer_version=active_offer.version if active_offer else None,
        active_offer_price=active_offer.selling_price_per_unit if active_offer else None,
        status=cycle.status,
        created_at=cycle.created_at,
    )


def serialize_order(order: Order, include_payment_instructions: bool = False) -> OrderOut:
    latest_payment = (
        sorted(order.payments, key=lambda p: p.created_at, reverse=True)[0]
        if order.payments
        else None
    )
    payment_instructions = None
    if include_payment_instructions and latest_payment and latest_payment.payment_status in (
        PaymentStatus.PENDING,
        PaymentStatus.VERIFYING,
    ):
        provider = get_payment_provider()
        payment_instructions = provider.get_payment_instructions(
            reference=latest_payment.payment_reference,
            amount=latest_payment.amount,
        )

    return OrderOut(
        id=order.id,
        order_reference=order.order_reference,
        student_id=order.student_id,
        student_name=order.student.full_name if order.student else None,
        student_phone=order.student.phone if order.student else None,
        cycle_id=order.cycle_id,
        cycle_title=order.cycle.title if order.cycle else None,
        product_name=order.cycle.product.name if order.cycle and order.cycle.product else None,
        offer_id=order.offer_id,
        offer_version=order.offer.version if order.offer else None,
        quantity=order.quantity,
        unit=order.unit,
        unit_price=order.unit_price,
        total_amount=order.total_amount,
        order_status=order.order_status,
        pickup_location_name=(
            order.cycle.pickup_location.name
            if order.cycle and order.cycle.pickup_location
            else None
        ),
        pickup_instructions=order.cycle.pickup_instructions if order.cycle else None,
        payment_status=latest_payment.payment_status if latest_payment else None,
        payment_reference=latest_payment.payment_reference if latest_payment else None,
        collection_status=order.collection.collection_status if order.collection else None,
        has_feedback=order.feedback is not None,
        collected_at=order.collection.collected_at if order.collection else None,
        created_at=order.created_at,
        updated_at=order.updated_at,
        payment_instructions=payment_instructions,
    )
