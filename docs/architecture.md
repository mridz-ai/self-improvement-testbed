# PayFlow Architecture

## System Overview

PayFlow is a payment processing platform that handles merchant transactions, webhook delivery, and user management. The system processes approximately 50,000 transactions per day across 200+ merchants.

## Component Architecture

```
┌─────────────┐     ┌─────────────┐     ┌──────────────┐
│   Clients   │────▶│  API Layer  │────▶│   Database   │
│  (Merchant  │     │  (FastAPI)  │     │ (PostgreSQL) │
│   Apps)     │     └──────┬──────┘     └──────────────┘
└─────────────┘            │
                    ┌──────┴──────┐
                    │  Celery     │
                    │  Workers    │
                    └──────┬──────┘
                    ┌──────┴──────┐
                    │  Webhook    │
                    │  Delivery   │
                    └─────────────┘
```

## Key Modules

### Authentication (`src/auth/jwt_handler.py`)

JWT-based authentication using RS256 algorithm. Tokens are issued with 15-minute
expiry and paired with 7-day refresh tokens. The JWT secret is loaded from the
`JWT_SECRET_KEY` environment variable.

Key functions:
- `create_access_token(user_id, merchant_id)` — generates a signed JWT
- `validate_token(token)` — decodes and validates JWT, returns user context
- `rotate_refresh_token(refresh_token)` — issues new token pair, invalidates old

### Transaction Processing (`src/api/transactions.py`)

Handles the full transaction lifecycle:
1. **Creation** — `POST /v1/transactions` creates a pending transaction
2. **Processing** — Background worker picks up pending transactions
3. **Completion** — Status updated to `completed` or `failed`
4. **Refund** — `POST /v1/transactions/{id}/refund` processes partial or full refunds

### Webhook System (`src/api/webhooks.py`)

Event-driven webhook delivery with HMAC-SHA256 signatures:
- Merchants register callback URLs via `POST /v1/webhooks/register`
- Events are delivered with exponential backoff (3 retries)
- Signatures use the merchant's webhook secret for verification

### Rate Limiting (`src/auth/rate_limiter.py`)

Token bucket rate limiter middleware:
- 100 requests/minute for standard tier
- 1000 requests/minute for enterprise tier
- Rate limit headers included in all responses

## Data Flow

### Transaction Processing Flow

```
Client → POST /v1/transactions → Validate → Create (pending)
                                              ↓
                                   Celery worker picks up
                                              ↓
                                   Call payment gateway
                                              ↓
                                   Update status (completed/failed)
                                              ↓
                                   Trigger webhook event
                                              ↓
                                   Deliver to merchant URL
```

### Authentication Flow

```
Client → POST /v1/auth/login (email + password)
                    ↓
         Validate credentials against DB
                    ↓
         Issue JWT access token (15min) + refresh token (7d)
                    ↓
         Client stores tokens
                    ↓
         Subsequent requests: Authorization: Bearer <access_token>
                    ↓
         On expiry: POST /v1/auth/refresh with refresh token
                    ↓
         New access token + rotated refresh token
```

## Database Schema

### Core Tables

- `merchants` — merchant accounts with billing info
- `users` — user accounts (belong to a merchant)
- `transactions` — payment transactions
- `refunds` — refund records linked to transactions
- `webhooks` — registered webhook endpoints
- `webhook_events` — event delivery log
- `api_keys` — hashed API keys for programmatic access

### Indexes

Performance-critical indexes:
- `ix_transactions_merchant_status` — merchant_id + status (most common query)
- `ix_transactions_merchant_created` — merchant_id + created_at (time-range queries)
- `ix_transactions_reference` — unique reference lookup

## Deployment

### Infrastructure

- **Compute**: 3x application servers behind AWS ALB
- **Database**: RDS PostgreSQL 16 (Multi-AZ)
- **Cache**: ElastiCache Redis (webhook queue + rate limiting)
- **Workers**: 2x Celery workers for async processing

### Environment Variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET_KEY` | RSA private key for JWT signing |
| `REDIS_URL` | Redis connection for Celery + rate limiting |
| `STRIPE_API_KEY` | Payment gateway API key |
| `WEBHOOK_TIMEOUT` | Delivery timeout in seconds (default: 30) |
| `PASSWORD_SALT` | Salt for password hashing |

## Security Considerations

- All API endpoints require authentication (JWT or API key)
- Rate limiting prevents abuse
- Webhook payloads are signed with HMAC-SHA256
- Passwords are hashed with SHA-256 + salt (bcrypt migration planned for v3)
- SQL queries use parameterized statements throughout
- CORS restricted to registered merchant domains
