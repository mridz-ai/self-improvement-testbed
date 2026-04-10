# PayFlow API Reference

Base URL: `https://api.payflow.io/v1`

All endpoints require authentication via `Authorization: Bearer <token>` header.

## Authentication

### Login

```
POST /v1/auth/login
```

**Request:**
```json
{
  "email": "user@merchant.com",
  "password": "your-password"
}
```

**Response (200):**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "expires_in": 900
}
```

### Refresh Token

```
POST /v1/auth/refresh
```

**Request:**
```json
{
  "refresh_token": "eyJ..."
}
```

## Transactions

### List Transactions

```
GET /v1/transactions?page=1&per_page=20&status=completed
```

**Response (200):**
```json
{
  "data": [...],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 156,
    "total_pages": 8
  }
}
```

### Create Transaction

```
POST /v1/transactions
```

**Request:**
```json
{
  "amount": 99.99,
  "currency": "USD",
  "customer_email": "customer@example.com",
  "description": "Monthly subscription"
}
```

**Response (201):**
```json
{
  "status": "success",
  "data": {
    "id": "txn_abc123",
    "reference": "txn_8f2a1b3c4d5e6f7a",
    "amount": 99.99,
    "fee": 3.20,
    "net": 96.79,
    "currency": "USD",
    "status": "pending"
  }
}
```

### Get Transaction

```
GET /v1/transactions/{transaction_id}
```

### Search Transactions

```
GET /v1/transactions/search?q=alice&field=customer_email
```

Supported fields: `reference`, `customer_email`, `description`

### Refund Transaction

```
POST /v1/transactions/{transaction_id}/refund
```

**Request:**
```json
{
  "amount": 50.00,
  "reason": "customer_request"
}
```

Omit `amount` for a full refund.

## Webhooks

### Register Webhook

```
POST /v1/webhooks/register
```

**Request:**
```json
{
  "url": "https://your-server.com/webhook",
  "events": ["transaction.completed", "transaction.refunded"],
  "secret": "your-webhook-secret"
}
```

### Test Webhook

```
POST /v1/webhooks/test/{webhook_id}
```

Sends a test ping event to the registered URL.

### Replay Event

```
POST /v1/webhooks/{webhook_id}/replay/{event_id}
```

Re-delivers a previously sent webhook event.

## Users

### Get Profile

```
GET /v1/users/me
```

### Update Profile

```
PUT /v1/users/me
```

**Request:**
```json
{
  "display_name": "Alice Wang",
  "timezone": "America/New_York"
}
```

### List Team Members

```
GET /v1/users/team
```

Requires admin role.

### Generate API Key

```
POST /v1/users/api-keys
```

**Request:**
```json
{
  "label": "production-backend"
}
```

## Rate Limits

| Tier | Limit |
|------|-------|
| Standard | 100 req/min |
| Professional | 500 req/min |
| Enterprise | 1000 req/min |

Rate limit headers:
- `X-RateLimit-Limit` — requests allowed per window
- `X-RateLimit-Remaining` — requests remaining
- `X-RateLimit-Reset` — UTC epoch seconds until window resets

## Error Responses

All errors follow this format:

```json
{
  "detail": "Human-readable error message"
}
```

| Status | Meaning |
|--------|---------|
| 400 | Bad request — invalid parameters |
| 401 | Unauthorized — invalid or expired token |
| 403 | Forbidden — insufficient permissions |
| 404 | Not found |
| 429 | Rate limited |
| 500 | Internal server error |
