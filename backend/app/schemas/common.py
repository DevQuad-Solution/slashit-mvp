import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import (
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

PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Campus ---
class CampusOut(ORMModel):
    id: int
    name: str
    code: str
    city: str
    state: str
    status: EntityStatus


# --- Auth & Users ---
class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    campus_id: int
    department: str = Field(min_length=2, max_length=120)
    level: str = Field(min_length=2, max_length=30)
    acquisition_source: Optional[str] = Field(default=None, max_length=100)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        cleaned = re.sub(r"[\s\-()]", "", v)
        if not PHONE_RE.match(cleaned):
            raise ValueError("Enter a valid phone number (10–15 digits).")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must contain both letters and numbers.")
        return v

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        pw = info.data.get("password")
        if pw is not None and v != pw:
            raise ValueError("Passwords do not match.")
        return v


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255, description="Registered email or phone number")
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, min_length=10, max_length=20)
    campus_id: Optional[int] = None
    department: Optional[str] = Field(default=None, min_length=2, max_length=120)
    level: Optional[str] = Field(default=None, min_length=2, max_length=30)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        cleaned = re.sub(r"[\s\-()]", "", v)
        if not PHONE_RE.match(cleaned):
            raise ValueError("Enter a valid phone number (10–15 digits).")
        return cleaned


class UserOut(ORMModel):
    id: int
    full_name: str
    email: EmailStr
    phone: str
    role: UserRole
    campus_id: Optional[int] = None
    department: Optional[str] = None
    level: Optional[str] = None
    account_status: AccountStatus
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class AdminCreateUserRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    campus_id: Optional[int] = None


# --- Products ---
class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None
    image_url: Optional[str] = Field(default=None, max_length=500)
    category: str = Field(default="Grains", max_length=80)
    default_unit: str = Field(default="kg", max_length=30)
    status: EntityStatus = EntityStatus.ACTIVE


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    image_url: Optional[str] = Field(default=None, max_length=500)
    category: Optional[str] = Field(default=None, max_length=80)
    default_unit: Optional[str] = Field(default=None, max_length=30)
    status: Optional[EntityStatus] = None


class ProductOut(ORMModel):
    id: int
    name: str
    description: Optional[str] = None
    image_url: Optional[str] = None
    category: str
    default_unit: str
    status: EntityStatus
    created_at: datetime


# --- Pickup Locations ---
class PickupLocationCreate(BaseModel):
    campus_id: int
    name: str = Field(min_length=2, max_length=150)
    address_or_description: Optional[str] = None
    contact_information: Optional[str] = None
    assigned_attendant_id: Optional[int] = None
    collection_window_info: Optional[str] = None
    status: EntityStatus = EntityStatus.ACTIVE


class PickupLocationUpdate(BaseModel):
    name: Optional[str] = None
    address_or_description: Optional[str] = None
    contact_information: Optional[str] = None
    assigned_attendant_id: Optional[int] = None
    collection_window_info: Optional[str] = None
    status: Optional[EntityStatus] = None


class PickupLocationOut(ORMModel):
    id: int
    campus_id: int
    name: str
    address_or_description: Optional[str] = None
    contact_information: Optional[str] = None
    assigned_attendant_id: Optional[int] = None
    collection_window_info: Optional[str] = None
    status: EntityStatus
    created_at: datetime


# --- Procurement Cycles ---
class CycleCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: Optional[str] = None
    product_id: int
    campus_id: int
    minimum_target_quantity: Decimal = Field(gt=0)
    maximum_quantity: Optional[Decimal] = Field(default=None, gt=0)
    unit: str = Field(default="kg", max_length=30)
    request_open_at: Optional[datetime] = None
    request_close_at: Optional[datetime] = None
    offer_deadline: Optional[datetime] = None
    payment_deadline: Optional[datetime] = None
    expected_procurement_date: Optional[datetime] = None
    pickup_location_id: Optional[int] = None
    pickup_instructions: Optional[str] = None


class CycleUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    minimum_target_quantity: Optional[Decimal] = Field(default=None, gt=0)
    maximum_quantity: Optional[Decimal] = Field(default=None, gt=0)
    request_open_at: Optional[datetime] = None
    request_close_at: Optional[datetime] = None
    offer_deadline: Optional[datetime] = None
    payment_deadline: Optional[datetime] = None
    expected_procurement_date: Optional[datetime] = None
    pickup_location_id: Optional[int] = None
    pickup_instructions: Optional[str] = None
    actual_procured_quantity: Optional[Decimal] = Field(default=None, ge=0)
    available_for_collection_quantity: Optional[Decimal] = Field(default=None, ge=0)
    lost_or_wasted_quantity: Optional[Decimal] = Field(default=None, ge=0)


class CycleStatusTransition(BaseModel):
    status: CycleStatus
    reason: Optional[str] = None
    new_deadline: Optional[datetime] = None


class CycleOut(ORMModel):
    id: int
    title: str
    description: Optional[str] = None
    product_id: int
    product_name: Optional[str] = None
    product_image_url: Optional[str] = None
    campus_id: int
    campus_name: Optional[str] = None
    minimum_target_quantity: Decimal
    maximum_quantity: Optional[Decimal] = None
    unit: str
    requested_quantity_total: Decimal = Decimal("0.00")
    confirmed_paid_quantity: Decimal = Decimal("0.00")
    progress_percent: float = 0.0
    interested_students_count: int = 0
    actual_procured_quantity: Decimal
    available_for_collection_quantity: Decimal
    lost_or_wasted_quantity: Decimal
    request_open_at: Optional[datetime] = None
    request_close_at: Optional[datetime] = None
    offer_deadline: Optional[datetime] = None
    payment_deadline: Optional[datetime] = None
    expected_procurement_date: Optional[datetime] = None
    pickup_location_id: Optional[int] = None
    pickup_location_name: Optional[str] = None
    pickup_instructions: Optional[str] = None
    active_offer_id: Optional[int] = None
    active_offer_version: Optional[int] = None
    active_offer_price: Optional[Decimal] = None
    status: CycleStatus
    created_at: datetime


# --- Product Requests ---
class ProductRequestCreate(BaseModel):
    cycle_id: int
    requested_quantity: Decimal = Field(gt=0)
    unit: str = Field(default="kg", max_length=30)
    note: Optional[str] = Field(default=None, max_length=500)


class ProductRequestUpdate(BaseModel):
    requested_quantity: Optional[Decimal] = Field(default=None, gt=0)
    note: Optional[str] = Field(default=None, max_length=500)


class ProductRequestOut(ORMModel):
    id: int
    student_id: int
    student_name: Optional[str] = None
    cycle_id: int
    cycle_title: Optional[str] = None
    product_id: int
    product_name: Optional[str] = None
    requested_quantity: Decimal
    unit: str
    request_status: RequestStatus
    note: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Supplier Quotations ---
class SupplierQuotationCreate(BaseModel):
    cycle_id: int
    supplier_name: str = Field(min_length=2, max_length=200)
    product_description: Optional[str] = None
    product_grade: Optional[str] = None
    quoted_quantity: Decimal = Field(gt=0)
    unit: str = Field(default="kg", max_length=30)
    product_cost: Decimal = Field(ge=0)
    transport_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_costs: Decimal = Field(default=Decimal("0.00"), ge=0)
    quotation_date: Optional[datetime] = None
    validity_date: Optional[datetime] = None
    notes: Optional[str] = None


class SupplierQuotationOut(ORMModel):
    id: int
    cycle_id: int
    supplier_name: str
    product_description: Optional[str] = None
    product_grade: Optional[str] = None
    quoted_quantity: Decimal
    unit: str
    product_cost: Decimal
    transport_cost: Decimal
    other_costs: Decimal
    quotation_date: datetime
    validity_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime


# --- Pricing / Unit Economics ---
class PricingCalculateRequest(BaseModel):
    cycle_id: int
    supplier_product_cost: Decimal = Field(ge=0)
    transport_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    packaging_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    handling_labour_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    payment_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    expected_losses_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_variable_costs: Decimal = Field(default=Decimal("0.00"), ge=0)
    fixed_operating_costs: Decimal = Field(default=Decimal("0.00"), ge=0)
    saleable_quantity: Decimal = Field(gt=0)
    selling_price_per_unit: Decimal = Field(gt=0)
    save_snapshot: bool = False
    override_negative_margin: bool = False
    override_reason: Optional[str] = None


class PricingSnapshotOut(ORMModel):
    id: int
    cycle_id: int
    supplier_product_cost: Decimal
    transport_cost: Decimal
    packaging_cost: Decimal
    handling_labour_cost: Decimal
    payment_charges: Decimal
    expected_losses_cost: Decimal
    other_variable_costs: Decimal
    fixed_operating_costs: Decimal
    saleable_quantity: Decimal
    selling_price_per_unit: Decimal
    total_variable_cost: Decimal
    unit_variable_cost: Decimal
    contribution_per_unit: Decimal
    expected_revenue: Decimal
    expected_contribution: Decimal
    override_negative_margin: bool
    override_reason: Optional[str] = None
    created_at: datetime


# --- Offers ---
class OfferPublishRequest(BaseModel):
    cycle_id: int
    selling_price_per_unit: Decimal = Field(gt=0)
    available_quantity: Decimal = Field(gt=0)
    product_description: Optional[str] = None
    quality_details: Optional[str] = None
    cancellation_conditions: Optional[str] = None
    pickup_info: Optional[str] = None
    payment_deadline: Optional[datetime] = None
    pricing_snapshot_id: Optional[int] = None
    override_negative_margin: bool = False
    override_reason: Optional[str] = None


class OfferOut(ORMModel):
    id: int
    cycle_id: int
    cycle_title: Optional[str] = None
    version: int
    product_id: int
    product_name: Optional[str] = None
    unit: str
    selling_price_per_unit: Decimal
    product_description: Optional[str] = None
    quality_details: Optional[str] = None
    cancellation_conditions: Optional[str] = None
    pickup_info: Optional[str] = None
    available_quantity: Decimal
    payment_deadline: Optional[datetime] = None
    pricing_snapshot_id: Optional[int] = None
    status: OfferStatus
    published_at: Optional[datetime] = None
    created_at: datetime


class OfferAcceptRequest(BaseModel):
    accepted_quantity: Decimal = Field(gt=0)
    payment_method: PaymentMethod = PaymentMethod.BANK_TRANSFER
    confirm_terms: bool = True


# --- Payments ---
class PaymentOut(ORMModel):
    id: int
    order_id: int
    payment_reference: str
    payment_method: PaymentMethod
    amount: Decimal
    payment_status: PaymentStatus
    provider_reference: Optional[str] = None
    notes: Optional[str] = None
    verified_by: Optional[int] = None
    verified_at: Optional[datetime] = None
    created_at: datetime


class PaymentSubmitTransferRequest(BaseModel):
    provider_reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


class PaymentVerifyRequest(BaseModel):
    action: str = Field(pattern="^(APPROVE|REJECT)$")
    provider_reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


# --- Refunds ---
class RefundCreateRequest(BaseModel):
    order_id: int
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)
    refund_method: Optional[str] = Field(default="BANK_TRANSFER", max_length=60)


class RefundCompleteRequest(BaseModel):
    refund_reference: str = Field(min_length=3, max_length=120)
    refund_method: Optional[str] = Field(default=None, max_length=60)


class RefundOut(ORMModel):
    id: int
    order_id: int
    order_reference: Optional[str] = None
    amount: Decimal
    reason: str
    refund_method: Optional[str] = None
    refund_reference: Optional[str] = None
    refund_status: RefundStatus
    initiated_by: Optional[int] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


# --- Collections ---
class CollectionConfirmRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=500)


class CollectionIssueRequest(BaseModel):
    notes: str = Field(min_length=3, max_length=500)


class CollectionOut(ORMModel):
    id: int
    order_id: int
    attendant_id: Optional[int] = None
    pickup_location_id: int
    pickup_location_name: Optional[str] = None
    collection_status: CollectionStatus
    collection_reference: str
    collected_at: Optional[datetime] = None
    notes: Optional[str] = None


# --- Feedback ---
class FeedbackCreateRequest(BaseModel):
    overall_rating: int = Field(ge=1, le=5)
    quality_rating: int = Field(ge=1, le=5)
    quantity_accuracy_rating: int = Field(ge=1, le=5)
    pickup_rating: int = Field(ge=1, le=5)
    would_reorder: bool
    comment: Optional[str] = Field(default=None, max_length=1000)
    not_switching_reason: Optional[str] = Field(default=None, max_length=500)


class FeedbackOut(ORMModel):
    id: int
    student_id: int
    student_name: Optional[str] = None
    order_id: int
    order_reference: Optional[str] = None
    overall_rating: int
    quality_rating: int
    quantity_accuracy_rating: int
    pickup_rating: int
    would_reorder: bool
    comment: Optional[str] = None
    not_switching_reason: Optional[str] = None
    created_at: datetime


# --- Orders ---
class OrderStatusUpdateRequest(BaseModel):
    status: OrderStatus
    notes: Optional[str] = None


class OrderOut(ORMModel):
    id: int
    order_reference: str
    student_id: int
    student_name: Optional[str] = None
    student_phone: Optional[str] = None
    cycle_id: int
    cycle_title: Optional[str] = None
    product_name: Optional[str] = None
    offer_id: int
    offer_version: Optional[int] = None
    quantity: Decimal
    unit: str
    unit_price: Decimal
    total_amount: Decimal
    order_status: OrderStatus
    pickup_location_name: Optional[str] = None
    pickup_instructions: Optional[str] = None
    payment_status: Optional[PaymentStatus] = None
    payment_reference: Optional[str] = None
    collection_status: Optional[CollectionStatus] = None
    has_feedback: bool = False
    collected_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    payment_instructions: Optional[dict[str, Any]] = None


# --- Notifications ---
class NotificationOut(ORMModel):
    id: int
    title: str
    message: str
    notification_type: NotificationType
    read_at: Optional[datetime] = None
    created_at: datetime


# --- Audit Log ---
class AuditLogOut(ORMModel):
    id: int
    actor_id: Optional[int] = None
    action: str
    entity_type: str
    entity_id: Optional[int] = None
    old_values: Optional[dict[str, Any]] = None
    new_values: Optional[dict[str, Any]] = None
    created_at: datetime
