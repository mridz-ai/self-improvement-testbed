"""Webhook delivery endpoints for PayFlow API."""

import hmac
import hashlib
import httpx
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import Optional

from app.middleware.auth import get_current_user

router = APIRouter(prefix="/v2/webhooks", tags=["webhooks"])

WEBHOOK_TIMEOUT = 30  # seconds


@router.post("/register")
async def register_webhook(
    payload: dict,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Register a new webhook endpoint for event notifications."""
    url = payload["url"]
    events = payload.get("events", ["transaction.completed"])
    secret = payload.get("secret")

    result = await db.execute(
        text("""
            INSERT INTO webhooks (merchant_id, url, events, secret, active)
            VALUES (:merchant_id, :url, :events, :secret, true)
            RETURNING id
        """),
        {
            "merchant_id": user.merchant_id,
            "url": url,
            "events": ",".join(events),
            "secret": secret,
        },
    )
    await db.commit()

    webhook_id = result.scalar()
    return {"status": "success", "webhook_id": webhook_id}


@router.post("/test/{webhook_id}")
async def test_webhook(
    webhook_id: str,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Send a test event to a registered webhook endpoint."""
    result = await db.execute(
        text(
            "SELECT * FROM webhooks WHERE id = :id AND merchant_id = :merchant_id"
        ),
        {"id": webhook_id, "merchant_id": user.merchant_id},
    )
    webhook = result.fetchone()

    if not webhook:
        raise HTTPException(status_code=404, detail="Webhook not found")

    test_payload = {
        "event": "test.ping",
        "timestamp": "2026-04-10T00:00:00Z",
        "data": {"message": "Webhook test successful"},
    }

    # VULNERABILITY: SSRF — fetches a user-controlled URL without validation.
    # An attacker could register a webhook pointing to internal services
    # (e.g., http://169.254.169.254/latest/meta-data/ for AWS metadata,
    #  http://localhost:6379/ for Redis, etc.)
    # No URL validation, no allowlist, no blocklist for private IPs.
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                webhook.url,
                json=test_payload,
                headers=_build_signature_headers(test_payload, webhook.secret),
                timeout=WEBHOOK_TIMEOUT,
            )
        return {
            "status": "delivered",
            "response_code": response.status_code,
        }
    except httpx.TimeoutException:
        return {"status": "timeout", "response_code": None}
    except httpx.RequestError as e:
        return {"status": "failed", "error": str(e)}


@router.post("/{webhook_id}/replay/{event_id}")
async def replay_webhook_event(
    webhook_id: str,
    event_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(),
    user=Depends(get_current_user),
):
    """Replay a previously sent webhook event."""
    result = await db.execute(
        text("""
            SELECT w.url, w.secret, e.payload
            FROM webhooks w
            JOIN webhook_events e ON e.webhook_id = w.id
            WHERE w.id = :webhook_id
            AND w.merchant_id = :merchant_id
            AND e.id = :event_id
        """),
        {
            "webhook_id": webhook_id,
            "merchant_id": user.merchant_id,
            "event_id": event_id,
        },
    )
    row = result.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Event not found")

    background_tasks.add_task(_deliver_webhook, row.url, row.payload, row.secret)

    return {"status": "queued"}


async def _deliver_webhook(
    url: str, payload: dict, secret: Optional[str]
):
    """Deliver a webhook payload to the registered URL."""
    headers = _build_signature_headers(payload, secret)

    async with httpx.AsyncClient() as client:
        try:
            await client.post(url, json=payload, headers=headers, timeout=WEBHOOK_TIMEOUT)
        except (httpx.TimeoutException, httpx.RequestError):
            pass  # Silently swallows delivery failures — no retry logic


def _build_signature_headers(payload: dict, secret: Optional[str]) -> dict:
    """Build HMAC-SHA256 signature headers for webhook verification."""
    if not secret:
        return {}

    import json
    body = json.dumps(payload, sort_keys=True)
    signature = hmac.new(
        secret.encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()

    return {"X-PayFlow-Signature": f"sha256={signature}"}
