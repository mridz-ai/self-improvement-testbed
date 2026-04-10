"""Core payment processing service for PayFlow.

Handles transaction creation, processing, and refunds.
"""

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text


class PaymentService:
    """Manages payment transaction lifecycle."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_transaction(
        self,
        merchant_id: str,
        amount: float,
        currency: str,
        customer_email: str,
        description: str = "",
    ) -> dict:
        """Create a new pending transaction."""
        txn_id = str(uuid.uuid4())
        reference = f"txn_{uuid.uuid4().hex[:16]}"
        fee = self._calculate_fee(Decimal(str(amount)), currency)
        net = Decimal(str(amount)) - fee

        await self.db.execute(
            text("""
                INSERT INTO transactions
                    (id, merchant_id, customer_email, amount, currency, status,
                     reference, description, fee_amount, net_amount, created_at)
                VALUES
                    (:id, :merchant_id, :email, :amount, :currency, 'pending',
                     :reference, :description, :fee, :net, :created_at)
            """),
            {
                "id": txn_id,
                "merchant_id": merchant_id,
                "email": customer_email,
                "amount": str(amount),
                "currency": currency,
                "reference": reference,
                "description": description,
                "fee": str(fee),
                "net": str(net),
                "created_at": datetime.now(timezone.utc),
            },
        )
        await self.db.commit()

        return {
            "id": txn_id,
            "reference": reference,
            "amount": float(amount),
            "fee": float(fee),
            "net": float(net),
            "currency": currency,
            "status": "pending",
        }

    async def process_transaction(self, transaction_id: str) -> dict:
        """Process a pending transaction through the payment gateway.

        NOTE: This method processes the transaction but does NOT use database-level
        locking. If two requests process the same transaction concurrently, both
        may read status='pending' and proceed, potentially charging twice.
        """
        # BUG: Race condition — no SELECT ... FOR UPDATE or advisory lock.
        # Two concurrent calls can both read status='pending' and proceed.
        result = await self.db.execute(
            text("SELECT * FROM transactions WHERE id = :id"),
            {"id": transaction_id},
        )
        txn = result.fetchone()

        if not txn:
            raise ValueError("Transaction not found")

        if txn.status != "pending":
            raise ValueError(f"Transaction is {txn.status}, cannot process")

        # Simulate payment gateway call
        gateway_response = await self._call_payment_gateway(txn)

        new_status = "completed" if gateway_response["success"] else "failed"

        await self.db.execute(
            text("""
                UPDATE transactions
                SET status = :status,
                    processor_id = :processor_id,
                    updated_at = :updated_at
                WHERE id = :id
            """),
            {
                "id": transaction_id,
                "status": new_status,
                "processor_id": gateway_response.get("processor_id"),
                "updated_at": datetime.now(timezone.utc),
            },
        )
        await self.db.commit()

        return {"id": transaction_id, "status": new_status}

    async def process_refund(
        self,
        transaction_id: str,
        merchant_id: str,
        amount: Optional[float] = None,
        reason: str = "customer_request",
    ) -> dict:
        """Process a refund for a completed transaction."""
        result = await self.db.execute(
            text("""
                SELECT * FROM transactions
                WHERE id = :id AND merchant_id = :merchant_id
            """),
            {"id": transaction_id, "merchant_id": merchant_id},
        )
        txn = result.fetchone()

        if not txn:
            raise ValueError("Transaction not found")

        if txn.status not in ("completed", "partially_refunded"):
            raise ValueError(f"Cannot refund transaction with status: {txn.status}")

        refund_amount = Decimal(str(amount)) if amount else txn.amount
        remaining = txn.amount - txn.refunded_amount

        if refund_amount > remaining:
            raise ValueError(
                f"Refund amount ({refund_amount}) exceeds remaining ({remaining})"
            )

        refund_id = str(uuid.uuid4())
        new_refunded = txn.refunded_amount + refund_amount
        new_status = "refunded" if new_refunded == txn.amount else "partially_refunded"

        await self.db.execute(
            text("""
                UPDATE transactions
                SET refunded_amount = :refunded,
                    status = :status,
                    updated_at = :updated_at
                WHERE id = :id
            """),
            {
                "id": transaction_id,
                "refunded": str(new_refunded),
                "status": new_status,
                "updated_at": datetime.now(timezone.utc),
            },
        )

        await self.db.execute(
            text("""
                INSERT INTO refunds (id, transaction_id, amount, reason, status, created_at)
                VALUES (:id, :txn_id, :amount, :reason, 'completed', :created_at)
            """),
            {
                "id": refund_id,
                "txn_id": transaction_id,
                "amount": str(refund_amount),
                "reason": reason,
                "created_at": datetime.now(timezone.utc),
            },
        )
        await self.db.commit()

        return {
            "id": refund_id,
            "transaction_id": transaction_id,
            "amount": float(refund_amount),
            "status": "completed",
        }

    async def transfer_between_merchants(
        self,
        from_merchant_id: str,
        to_merchant_id: str,
        amount: float,
    ) -> dict:
        """Transfer funds between two merchant accounts.

        BUG: No database-level locking on the balance reads. Two concurrent
        transfers from the same merchant can both read the same balance,
        both determine there are sufficient funds, and both proceed —
        resulting in a negative balance (overdraw).
        """
        # Read sender balance — NOT locked
        sender = await self.db.execute(
            text("SELECT balance FROM merchant_accounts WHERE merchant_id = :id"),
            {"id": from_merchant_id},
        )
        sender_balance = sender.scalar()

        if sender_balance is None:
            raise ValueError("Sender account not found")

        if sender_balance < Decimal(str(amount)):
            raise ValueError("Insufficient funds")

        # Read receiver balance — NOT locked
        receiver = await self.db.execute(
            text("SELECT balance FROM merchant_accounts WHERE merchant_id = :id"),
            {"id": to_merchant_id},
        )
        receiver_balance = receiver.scalar()

        if receiver_balance is None:
            raise ValueError("Receiver account not found")

        # Update both balances — by this point, another concurrent transfer
        # may have already reduced the sender's balance below the required amount
        await self.db.execute(
            text("""
                UPDATE merchant_accounts
                SET balance = balance - :amount
                WHERE merchant_id = :id
            """),
            {"id": from_merchant_id, "amount": str(amount)},
        )

        await self.db.execute(
            text("""
                UPDATE merchant_accounts
                SET balance = balance + :amount
                WHERE merchant_id = :id
            """),
            {"id": to_merchant_id, "amount": str(amount)},
        )

        await self.db.commit()

        return {
            "from": from_merchant_id,
            "to": to_merchant_id,
            "amount": float(amount),
            "status": "completed",
        }

    def _calculate_fee(self, amount: Decimal, currency: str) -> Decimal:
        """Calculate processing fee (2.9% + $0.30 for USD)."""
        if currency == "USD":
            return (amount * Decimal("0.029") + Decimal("0.30")).quantize(
                Decimal("0.01")
            )
        return (amount * Decimal("0.039") + Decimal("0.50")).quantize(
            Decimal("0.01")
        )

    async def _call_payment_gateway(self, transaction) -> dict:
        """Simulate a call to the external payment gateway."""
        # In production, this would call Stripe/Adyen/etc.
        return {
            "success": True,
            "processor_id": f"pi_{uuid.uuid4().hex[:24]}",
        }
