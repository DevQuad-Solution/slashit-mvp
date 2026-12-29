from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import (
    AcceptanceStatus,
    AccountStatus,
    CollectionStatus,
    CycleStatus,
    EntityStatus,
    NotificationType,
    OfferStatus,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    RequestStatus,
    UserRole,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Campus(Base):
    __tablename__ = "campuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[EntityStatus] = mapped_column(
        Enum(EntityStatus, name="entity_status"), default=EntityStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    users: Mapped[list["User"]] = relationship("User", back_populates="campus")
    pickup_locations: Mapped[list["PickupLocation"]] = relationship("PickupLocation", back_populates="campus")
    cycles: Mapped[list["ProcurementCycle"]] = relationship("ProcurementCycle", back_populates="campus")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), default=UserRole.STUDENT, nullable=False, index=True
    )
    campus_id: Mapped[Optional[int]] = mapped_column(ForeignKey("campuses.id", ondelete="SET NULL"), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    level: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    acquisition_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    account_status: Mapped[AccountStatus] = mapped_column(
        Enum(AccountStatus, name="account_status"), default=AccountStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    campus: Mapped[Optional["Campus"]] = relationship("Campus", back_populates="users")
    requests: Mapped[list["ProductRequest"]] = relationship("ProductRequest", back_populates="student")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="student")
    notifications: Mapped[list["Notification"]] = relationship("Notification", back_populates="user")


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="Grains")
    default_unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    status: Mapped[EntityStatus] = mapped_column(
        Enum(EntityStatus, name="entity_status"), default=EntityStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    cycles: Mapped[list["ProcurementCycle"]] = relationship("ProcurementCycle", back_populates="product")


class PickupLocation(Base):
    __tablename__ = "pickup_locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    address_or_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_information: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    assigned_attendant_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    collection_window_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[EntityStatus] = mapped_column(
        Enum(EntityStatus, name="entity_status"), default=EntityStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    campus: Mapped["Campus"] = relationship("Campus", back_populates="pickup_locations")
    assigned_attendant: Mapped[Optional["User"]] = relationship("User", foreign_keys=[assigned_attendant_id])


class ProcurementCycle(Base):
    __tablename__ = "procurement_cycles"
    __table_args__ = (
        CheckConstraint("minimum_target_quantity > 0", name="ck_cycle_min_target_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id", ondelete="RESTRICT"), nullable=False, index=True)
    minimum_target_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    maximum_quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    # Operational quantity tracking (distinct from requested & confirmed paid quantities)
    actual_procured_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    available_for_collection_quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    lost_or_wasted_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)

    request_open_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    request_close_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    offer_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expected_procurement_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    pickup_location_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("pickup_locations.id", ondelete="SET NULL"), nullable=True
    )
    pickup_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[CycleStatus] = mapped_column(
        Enum(CycleStatus, name="cycle_status"), default=CycleStatus.DRAFT, nullable=False, index=True
    )
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    product: Mapped["Product"] = relationship("Product", back_populates="cycles")
    campus: Mapped["Campus"] = relationship("Campus", back_populates="cycles")
    pickup_location: Mapped[Optional["PickupLocation"]] = relationship("PickupLocation")
    requests: Mapped[list["ProductRequest"]] = relationship("ProductRequest", back_populates="cycle")
    quotations: Mapped[list["SupplierQuotation"]] = relationship("SupplierQuotation", back_populates="cycle")
    offers: Mapped[list["Offer"]] = relationship("Offer", back_populates="cycle")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="cycle")
    pricing_snapshots: Mapped[list["CyclePricingSnapshot"]] = relationship(
        "CyclePricingSnapshot", back_populates="cycle"
    )


class ProductRequest(Base):
    __tablename__ = "product_requests"
    __table_args__ = (
        CheckConstraint("requested_quantity > 0", name="ck_request_qty_positive"),
        Index("ix_requests_cycle_status", "cycle_id", "request_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    cycle_id: Mapped[int] = mapped_column(
        ForeignKey("procurement_cycles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    requested_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    request_status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, name="request_status"), default=RequestStatus.SUBMITTED, nullable=False
    )
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    student: Mapped["User"] = relationship("User", back_populates="requests")
    cycle: Mapped["ProcurementCycle"] = relationship("ProcurementCycle", back_populates="requests")
    product: Mapped["Product"] = relationship("Product")


class SupplierQuotation(Base):
    __tablename__ = "supplier_quotations"
    __table_args__ = (
        CheckConstraint("quoted_quantity > 0", name="ck_quote_qty_positive"),
        CheckConstraint("product_cost >= 0", name="ck_quote_cost_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cycle_id: Mapped[int] = mapped_column(
        ForeignKey("procurement_cycles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_description: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    product_grade: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    quoted_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    product_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    transport_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    other_costs: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    quotation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    validity_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cycle: Mapped["ProcurementCycle"] = relationship("ProcurementCycle", back_populates="quotations")


class CyclePricingSnapshot(Base):
    __tablename__ = "cycle_pricing_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cycle_id: Mapped[int] = mapped_column(
        ForeignKey("procurement_cycles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_product_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    transport_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    packaging_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    handling_labour_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    payment_charges: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    expected_losses_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    other_variable_costs: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    fixed_operating_costs: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    saleable_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    total_variable_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    unit_variable_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    contribution_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expected_revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expected_contribution: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    override_negative_margin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cycle: Mapped["ProcurementCycle"] = relationship("ProcurementCycle", back_populates="pricing_snapshots")


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (
        UniqueConstraint("cycle_id", "version", name="uq_offer_cycle_version"),
        CheckConstraint("selling_price_per_unit > 0", name="ck_offer_price_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    cycle_id: Mapped[int] = mapped_column(
        ForeignKey("procurement_cycles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    selling_price_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    product_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quality_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pickup_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    available_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    pricing_snapshot_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("cycle_pricing_snapshots.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[OfferStatus] = mapped_column(
        Enum(OfferStatus, name="offer_status"), default=OfferStatus.DRAFT, nullable=False
    )
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    cycle: Mapped["ProcurementCycle"] = relationship("ProcurementCycle", back_populates="offers")
    product: Mapped["Product"] = relationship("Product")
    acceptances: Mapped[list["OfferAcceptance"]] = relationship("OfferAcceptance", back_populates="offer")


class OfferAcceptance(Base):
    __tablename__ = "offer_acceptances"
    __table_args__ = (
        CheckConstraint("accepted_quantity > 0", name="ck_acceptance_qty_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="RESTRICT"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    accepted_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    accepted_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    status: Mapped[AcceptanceStatus] = mapped_column(
        Enum(AcceptanceStatus, name="acceptance_status"), default=AcceptanceStatus.ACCEPTED, nullable=False
    )

    offer: Mapped["Offer"] = relationship("Offer", back_populates="acceptances")
    student: Mapped["User"] = relationship("User")


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_qty_positive"),
        CheckConstraint("total_amount > 0", name="ck_order_total_positive"),
        Index("ix_orders_cycle_status", "cycle_id", "order_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_reference: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    cycle_id: Mapped[int] = mapped_column(
        ForeignKey("procurement_cycles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id", ondelete="RESTRICT"), nullable=False)
    offer_acceptance_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("offer_acceptances.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False, default="kg")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    order_status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status"), default=OrderStatus.OFFER_ACCEPTED, nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    student: Mapped["User"] = relationship("User", back_populates="orders")
    cycle: Mapped["ProcurementCycle"] = relationship("ProcurementCycle", back_populates="orders")
    offer: Mapped["Offer"] = relationship("Offer")
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="order")
    refunds: Mapped[list["Refund"]] = relationship("Refund", back_populates="order")
    collection: Mapped[Optional["Collection"]] = relationship("Collection", back_populates="order", uselist=False)
    feedback: Mapped[Optional["Feedback"]] = relationship("Feedback", back_populates="order", uselist=False)


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payment_amount_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    payment_reference: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    payment_method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, name="payment_method"), default=PaymentMethod.BANK_TRANSFER, nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, name="payment_status"), default=PaymentStatus.PENDING, nullable=False, index=True
    )
    provider_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    order: Mapped["Order"] = relationship("Order", back_populates="payments")


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_refund_amount_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    refund_method: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    refund_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    refund_status: Mapped[RefundStatus] = mapped_column(
        Enum(RefundStatus, name="refund_status"), default=RefundStatus.INITIATED, nullable=False
    )
    initiated_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    order: Mapped["Order"] = relationship("Order", back_populates="refunds")


class Collection(Base):
    __tablename__ = "collections"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_collection_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    attendant_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    pickup_location_id: Mapped[int] = mapped_column(
        ForeignKey("pickup_locations.id", ondelete="RESTRICT"), nullable=False
    )
    collection_status: Mapped[CollectionStatus] = mapped_column(
        Enum(CollectionStatus, name="collection_status"), default=CollectionStatus.READY, nullable=False
    )
    collection_reference: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="collection")
    pickup_location: Mapped["PickupLocation"] = relationship("PickupLocation")
    attendant: Mapped[Optional["User"]] = relationship("User", foreign_keys=[attendant_id])


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"), default=NotificationType.GENERAL, nullable=False
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="notifications")


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_feedback_order"),
        CheckConstraint("overall_rating >= 1 AND overall_rating <= 5", name="ck_fb_overall_range"),
        CheckConstraint("quality_rating >= 1 AND quality_rating <= 5", name="ck_fb_quality_range"),
        CheckConstraint("quantity_accuracy_rating >= 1 AND quantity_accuracy_rating <= 5", name="ck_fb_qty_range"),
        CheckConstraint("pickup_rating >= 1 AND pickup_rating <= 5", name="ck_fb_pickup_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    overall_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    quality_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_accuracy_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    pickup_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    would_reorder: Mapped[bool] = mapped_column(Boolean, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    not_switching_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="feedback")
    student: Mapped["User"] = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    old_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
