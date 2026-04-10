"""User management endpoints for PayFlow API."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.middleware.auth import get_current_user, hash_password

router = APIRouter(prefix="/v2/users", tags=["users"])


@router.get("/me")
async def get_profile(user=Depends(get_current_user)):
    """Get current user profile."""
    return {
        "status": "success",
        "data": {
            "id": user.id,
            "email": user.email,
            "merchant_id": user.merchant_id,
            "role": user.role,
            "created_at": str(user.created_at),
        },
    }


@router.put("/me")
async def update_profile(
    payload: dict,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Update current user profile."""
    allowed_fields = {"display_name", "timezone", "notification_preferences"}
    updates = {k: v for k, v in payload.items() if k in allowed_fields}

    if not updates:
        raise HTTPException(status_code=400, detail="No valid fields to update")

    set_clauses = ", ".join(f"{k} = :{k}" for k in updates)
    updates["user_id"] = user.id

    await db.execute(
        text(f"UPDATE users SET {set_clauses}, updated_at = NOW() WHERE id = :user_id"),
        updates,
    )
    await db.commit()

    return {"status": "success", "message": "Profile updated"}


@router.post("/api-keys")
async def create_api_key(
    payload: dict,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Generate a new API key for the merchant."""
    import secrets

    key = f"pk_live_{secrets.token_hex(24)}"
    key_hash = hash_password(key)

    await db.execute(
        text("""
            INSERT INTO api_keys (merchant_id, key_hash, label, created_by)
            VALUES (:merchant_id, :key_hash, :label, :created_by)
        """),
        {
            "merchant_id": user.merchant_id,
            "key_hash": key_hash,
            "label": payload.get("label", "default"),
            "created_by": user.id,
        },
    )
    await db.commit()

    # Returns the key only once — it's hashed in the database
    return {"status": "success", "api_key": key, "warning": "Store this key securely. It cannot be retrieved again."}


@router.get("/team")
async def list_team_members(
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """List all team members for the merchant."""
    if user.role not in ("admin", "owner"):
        raise HTTPException(status_code=403, detail="Admin access required")

    result = await db.execute(
        text("""
            SELECT id, email, display_name, role, last_login_at, created_at
            FROM users
            WHERE merchant_id = :merchant_id
            ORDER BY created_at
        """),
        {"merchant_id": user.merchant_id},
    )

    return {"status": "success", "data": [dict(r._mapping) for r in result.fetchall()]}
