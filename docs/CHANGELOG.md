# Changelog

## [2.3.1] - 2026-03-28

### Fixed
- Corrected fee calculation rounding for non-USD currencies
- Fixed webhook event timestamp using local time instead of UTC

### Changed
- Updated httpx dependency to 0.27.x

## [2.3.0] - 2026-03-15

### Added
- Webhook event replay endpoint (`POST /v2/webhooks/{id}/replay/{event_id}`)
- Transaction search by reference, email, or description
- Team member listing for admin users

### Changed
- Migrated all endpoints from `/v1/` to `/v2/` prefix
- Increased default webhook timeout from 10s to 30s

## [2.2.0] - 2026-02-01

### Added
- API key generation and management
- Partial refund support
- Transaction metadata field

### Removed
- **Removed `RateLimiter` middleware** — rate limiting now handled at the load balancer (AWS ALB) level. The `src/auth/rate_limiter.py` module has been deleted.

### Changed
- Moved all route handlers from `src/api/` to `app/routes/`
- Moved auth module from `src/auth/` to `app/middleware/`

## [2.1.0] - 2025-12-15

### Added
- Webhook HMAC-SHA256 signature verification
- Refresh token rotation
- Bulk transaction export (CSV)

### Fixed
- Fixed pagination returning empty results for page 1 (off-by-one)

### Security
- Upgraded JWT library to patch CVE-2025-33127

## [2.0.0] - 2025-11-01

### Breaking Changes
- Complete API rewrite on FastAPI (previously Flask)
- All endpoints versioned under `/v2/`
- New authentication system (JWT RS256, previously HS256)

### Added
- Async database access with SQLAlchemy 2.x
- Background task processing with Celery
- Webhook delivery system

### Removed
- Legacy `/api/` endpoints (deprecated since v1.5)
- Session-based authentication

## [1.5.0] - 2025-09-01

### Deprecated
- All `/api/` endpoints — use `/v1/` instead
- Session-based auth — migrate to JWT

### Added
- Transaction reference numbers
- Basic webhook support (no signatures)
