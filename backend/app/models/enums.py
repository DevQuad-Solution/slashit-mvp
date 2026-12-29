import enum


class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    ADMIN = "ADMIN"
    ATTENDANT = "ATTENDANT"


class AccountStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DEACTIVATED = "DEACTIVATED"


class EntityStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class CycleStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    REQUESTS_OPEN = "REQUESTS_OPEN"
    DEMAND_REVIEW = "DEMAND_REVIEW"
    OFFER_PUBLISHED = "OFFER_PUBLISHED"
    PAYMENT_OPEN = "PAYMENT_OPEN"
    TARGET_REACHED = "TARGET_REACHED"
    PROCUREMENT_IN_PROGRESS = "PROCUREMENT_IN_PROGRESS"
    FULFILMENT = "FULFILMENT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


ALLOWED_CYCLE_TRANSITIONS: dict[CycleStatus, set[CycleStatus]] = {
    CycleStatus.DRAFT: {CycleStatus.REQUESTS_OPEN, CycleStatus.CANCELLED},
    CycleStatus.REQUESTS_OPEN: {
        CycleStatus.DEMAND_REVIEW,
        CycleStatus.FAILED,
        CycleStatus.CANCELLED,
    },
    CycleStatus.DEMAND_REVIEW: {
        CycleStatus.REQUESTS_OPEN,
        CycleStatus.OFFER_PUBLISHED,
        CycleStatus.FAILED,
        CycleStatus.CANCELLED,
    },
    CycleStatus.OFFER_PUBLISHED: {
        CycleStatus.PAYMENT_OPEN,
        CycleStatus.DEMAND_REVIEW,
        CycleStatus.FAILED,
        CycleStatus.CANCELLED,
    },
    CycleStatus.PAYMENT_OPEN: {
        CycleStatus.TARGET_REACHED,
        CycleStatus.OFFER_PUBLISHED,
        CycleStatus.FAILED,
        CycleStatus.CANCELLED,
    },
    CycleStatus.TARGET_REACHED: {
        CycleStatus.PROCUREMENT_IN_PROGRESS,
        CycleStatus.CANCELLED,
        CycleStatus.FAILED,
    },
    CycleStatus.PROCUREMENT_IN_PROGRESS: {
        CycleStatus.FULFILMENT,
        CycleStatus.FAILED,
        CycleStatus.CANCELLED,
    },
    CycleStatus.FULFILMENT: {CycleStatus.COMPLETED, CycleStatus.CANCELLED},
    CycleStatus.COMPLETED: set(),
    CycleStatus.FAILED: {CycleStatus.REQUESTS_OPEN, CycleStatus.CANCELLED},
    CycleStatus.CANCELLED: set(),
}


class RequestStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    UPDATED = "UPDATED"
    CONVERTED_TO_ORDER = "CONVERTED_TO_ORDER"
    ROLLED_OVER = "ROLLED_OVER"
    CANCELLED = "CANCELLED"


class OfferStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    SUPERSEDED = "SUPERSEDED"
    CLOSED = "CLOSED"


class AcceptanceStatus(str, enum.Enum):
    ACCEPTED = "ACCEPTED"
    SUPERSEDED = "SUPERSEDED"
    CONVERTED_TO_ORDER = "CONVERTED_TO_ORDER"
    CANCELLED = "CANCELLED"


class OrderStatus(str, enum.Enum):
    OFFER_ACCEPTED = "OFFER_ACCEPTED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    PAYMENT_VERIFIED = "PAYMENT_VERIFIED"
    PROCUREMENT_PENDING = "PROCUREMENT_PENDING"
    PROCUREMENT_CONFIRMED = "PROCUREMENT_CONFIRMED"
    PROCESSING = "PROCESSING"
    READY_FOR_PICKUP = "READY_FOR_PICKUP"
    COLLECTED = "COLLECTED"
    CANCELLED = "CANCELLED"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"


ALLOWED_ORDER_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.OFFER_ACCEPTED: {OrderStatus.PAYMENT_PENDING, OrderStatus.CANCELLED},
    OrderStatus.PAYMENT_PENDING: {
        OrderStatus.PAYMENT_VERIFIED,
        OrderStatus.CANCELLED,
    },
    OrderStatus.PAYMENT_VERIFIED: {
        OrderStatus.PROCUREMENT_PENDING,
        OrderStatus.PROCUREMENT_CONFIRMED,
        OrderStatus.REFUND_PENDING,
        OrderStatus.CANCELLED,
    },
    OrderStatus.PROCUREMENT_PENDING: {
        OrderStatus.PROCUREMENT_CONFIRMED,
        OrderStatus.REFUND_PENDING,
        OrderStatus.CANCELLED,
    },
    OrderStatus.PROCUREMENT_CONFIRMED: {
        OrderStatus.PROCESSING,
        OrderStatus.READY_FOR_PICKUP,
        OrderStatus.REFUND_PENDING,
    },
    OrderStatus.PROCESSING: {
        OrderStatus.READY_FOR_PICKUP,
        OrderStatus.REFUND_PENDING,
    },
    OrderStatus.READY_FOR_PICKUP: {
        OrderStatus.COLLECTED,
        OrderStatus.REFUND_PENDING,
    },
    OrderStatus.COLLECTED: set(),
    OrderStatus.CANCELLED: {OrderStatus.REFUND_PENDING},
    OrderStatus.REFUND_PENDING: {OrderStatus.REFUNDED},
    OrderStatus.REFUNDED: set(),
}


class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    VERIFYING = "VERIFYING"
    PAID = "PAID"
    FAILED = "FAILED"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"


class PaymentMethod(str, enum.Enum):
    BANK_TRANSFER = "BANK_TRANSFER"
    PAYSTACK = "PAYSTACK"
    CASH = "CASH"
    OTHER = "OTHER"


class RefundStatus(str, enum.Enum):
    INITIATED = "INITIATED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CollectionStatus(str, enum.Enum):
    READY = "READY"
    COLLECTED = "COLLECTED"
    ISSUE_REPORTED = "ISSUE_REPORTED"


class NotificationType(str, enum.Enum):
    REQUEST_SUBMITTED = "REQUEST_SUBMITTED"
    OFFER_PUBLISHED = "OFFER_PUBLISHED"
    PAYMENT_VERIFIED = "PAYMENT_VERIFIED"
    TARGET_REACHED = "TARGET_REACHED"
    PROCUREMENT_DELAYED = "PROCUREMENT_DELAYED"
    ORDER_READY = "ORDER_READY"
    ORDER_COLLECTED = "ORDER_COLLECTED"
    REFUND_INITIATED = "REFUND_INITIATED"
    REFUND_COMPLETED = "REFUND_COMPLETED"
    CYCLE_FAILED = "CYCLE_FAILED"
    GENERAL = "GENERAL"
