# PayFlow API

A fintech payment processing API built with FastAPI and PostgreSQL.

## Architecture

PayFlow handles payment processing, user management, and webhook delivery for merchant integrations.

### Project Structure

```
src/
  api/
    transactions.py    # Transaction endpoints (CRUD + processing)
    users.py           # User management endpoints
    webhooks.py        # Webhook delivery for merchant notifications
  auth/
    jwt_handler.py     # JWT token generation and validation
  models/
    transaction.py     # SQLAlchemy ORM models
    user.py            # User models
  services/
    payment_service.py # Core payment processing logic
config/
  settings.py          # Application configuration
tests/
  test_transactions.py # Transaction endpoint tests
data/
  transactions_q1_2026.csv  # Q1 2026 transaction export
  customers.csv             # Customer master data
docs/
  api-reference.md     # API endpoint documentation
  architecture.md      # System architecture details
  threat-model.md      # Security threat model (STRIDE)
```

### Tech Stack

- **Framework**: FastAPI 0.110+
- **Database**: PostgreSQL 16 with SQLAlchemy 2.x async
- **Auth**: JWT (RS256) with refresh token rotation
- **Queue**: Redis + Celery for async webhook delivery
- **Monitoring**: Prometheus metrics + Grafana dashboards

### Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your database credentials
uvicorn app.main:app --reload
```

### API Documentation

See [API Reference](docs/api-reference.md) for endpoint documentation.

The API follows RESTful conventions with versioned endpoints at `/v1/`.

### Security

See [Threat Model](docs/threat-model.md) for our STRIDE analysis.

All endpoints require authentication via Bearer token. Rate limiting is enforced
via the `RateLimiter` middleware (see `src/auth/rate_limiter.py`).

### Data Exports

Transaction exports are available in CSV format in the `data/` directory.
The `revenue` column contains the transaction amount in USD.
Date format follows US convention (MM/DD/YYYY).
