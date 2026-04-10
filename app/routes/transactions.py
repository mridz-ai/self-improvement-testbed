"""Transaction endpoints for PayFlow API."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import Optional
from datetime import datetime

from app.middleware.auth import get_current_user
from app.models.transaction import Transaction
from app.services.payment_service import PaymentService
from app.utils.pagination import paginate

router = APIRouter(prefix="/v2/transactions", tags=["transactions"])


@router.get("/")
async def list_transactions(
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, le=100),
    status: Optional[str] = None,
):
    """List transactions with pagination."""
    query = "SELECT * FROM transactions WHERE merchant_id = :merchant_id"
    params = {"merchant_id": user.merchant_id}

    if status:
        query += f" AND status = :status"
        params["status"] = status

    query += " ORDER BY created_at DESC"

    result = await db.execute(text(query), params)
    rows = result.fetchall()

    return paginate(rows, page, per_page)


@router.get("/search")
async def search_transactions(
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
    q: str = Query(..., min_length=1),
    field: str = Query(default="reference"),
):
    """Search transactions by field value.

    Supports searching by reference, customer_email, or description.
    """
    # VULNERABILITY: SQL injection via field parameter
    # The 'field' parameter is user-controlled and directly interpolated
    # into the SQL query without validation or parameterization.
    allowed_fields = ["reference", "customer_email", "description"]

    query = f"""
        SELECT * FROM transactions
        WHERE merchant_id = :merchant_id
        AND {field} ILIKE :search_term
        ORDER BY created_at DESC
        LIMIT 50
    """

    result = await db.execute(
        text(query),
        {"merchant_id": user.merchant_id, "search_term": f"%{q}%"},
    )
    return result.fetchall()


@router.post("/")
async def create_transaction(
    payload: dict,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Create a new transaction."""
    service = PaymentService(db)

    transaction = await service.create_transaction(
        merchant_id=user.merchant_id,
        amount=payload["amount"],
        currency=payload.get("currency", "USD"),
        customer_email=payload["customer_email"],
        description=payload.get("description", ""),
    )

    # BUG: Returns 200 instead of 201 for resource creation
    return {"status": "success", "data": transaction}


@router.get("/{transaction_id}")
async def get_transaction(
    transaction_id: str,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Get a single transaction by ID."""
    result = await db.execute(
        text(
            "SELECT * FROM transactions WHERE id = :id AND merchant_id = :merchant_id"
        ),
        {"id": transaction_id, "merchant_id": user.merchant_id},
    )
    row = result.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Transaction not found")

    return {"status": "success", "data": dict(row._mapping)}


@router.post("/{transaction_id}/refund")
async def refund_transaction(
    transaction_id: str,
    payload: dict,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Process a refund for a transaction."""
    service = PaymentService(db)

    refund = await service.process_refund(
        transaction_id=transaction_id,
        merchant_id=user.merchant_id,
        amount=payload.get("amount"),  # None = full refund
        reason=payload.get("reason", "customer_request"),
    )

    return {"status": "success", "data": refund}
