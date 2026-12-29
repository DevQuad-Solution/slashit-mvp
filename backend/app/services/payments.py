import secrets
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any

from app.core.config import settings


class PaymentProvider(ABC):
    """Abstraction allowing future gateway integrations (e.g. Paystack) without changing order logic."""

    @abstractmethod
    def get_payment_instructions(self, *, reference: str, amount: Decimal) -> dict[str, Any]:
        """Return instructions or initialization metadata for the student."""


class ManualBankTransferProvider(PaymentProvider):
    def get_payment_instructions(self, *, reference: str, amount: Decimal) -> dict[str, Any]:
        configured = bool(settings.BANK_ACCOUNT_NUMBER and settings.BANK_NAME)
        return {
            "provider": "manual_transfer",
            "requires_manual_verification": True,
            "payment_reference": reference,
            "amount_due": str(amount),
            "bank_name": settings.BANK_NAME or None,
            "account_name": settings.BANK_ACCOUNT_NAME or None,
            "account_number": settings.BANK_ACCOUNT_NUMBER or None,
            "configured": configured,
            "note": (
                "Transfer the exact amount using the payment reference above. "
                "Your payment remains PENDING/VERIFYING until SlashIt confirms actual receipt "
                "in our bank statement. Funds are NOT held in escrow or a student wallet."
            ),
        }


def get_payment_provider() -> PaymentProvider:
    if settings.PAYMENT_PROVIDER == "manual_transfer":
        return ManualBankTransferProvider()
    return ManualBankTransferProvider()


def generate_reference(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(4).upper()}"
