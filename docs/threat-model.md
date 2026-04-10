# PayFlow Threat Model

## Overview

This document applies the STRIDE threat modeling framework to the PayFlow payment processing system. The analysis covers the core authentication flow, transaction processing, and webhook delivery subsystems.

**Last updated:** 2026-01-15
**Scope:** Production API (v1 endpoints)
**Reviewed by:** Security Team

## System Context

PayFlow processes payment transactions between merchants and their customers. The system handles sensitive financial data including payment amounts, customer emails, and merchant credentials.

Key trust boundaries:
1. Client → API (external network)
2. API → Database (internal network)
3. API → Payment Gateway (external, encrypted)
4. API → Merchant Webhook Endpoints (external, signed)

## STRIDE Analysis

### 1. Spoofing

**Threat:** Attacker impersonates a legitimate merchant or user to access the API.

**Attack Vectors:**
- Stolen JWT tokens used to make unauthorized API calls
- Brute-force attack on login endpoint to guess credentials
- Token replay attack using intercepted access tokens

**Mitigations:**
- JWT tokens with 15-minute expiry limit the window for stolen tokens
- Refresh token rotation invalidates old tokens on each use
- Rate limiting on login endpoint (10 attempts/minute)
- All API traffic over TLS 1.3

**Residual Risk:** Medium — short token expiry mitigates impact but stolen refresh tokens remain a concern.

### 2. Tampering

**Threat:** Attacker modifies transaction data in transit or at rest.

**Attack Vectors:**
- Man-in-the-middle attack modifying transaction amounts
- Direct database manipulation via SQL injection
- Webhook payload modification between API and merchant

**Mitigations:**
- TLS 1.3 for all connections prevents MITM
- Parameterized SQL queries prevent injection
- HMAC-SHA256 webhook signatures ensure payload integrity
- Database audit logging for all transaction modifications

**Residual Risk:** Low — standard cryptographic protections in place.

### 3. Denial of Service

**Threat:** Attacker overwhelms the API to prevent legitimate transactions.

**Attack Vectors:**
- HTTP flood against transaction endpoints
- Slowloris attacks holding connections open
- Webhook replay causing excessive outbound traffic

**Mitigations:**
- Token bucket rate limiting (configurable per tier)
- AWS ALB with connection timeout (60s)
- Celery worker pool with configurable concurrency limits
- Webhook delivery timeout (30s) prevents indefinite hanging

**Residual Risk:** Medium — application-layer DDoS still possible above rate limits.

### 4. Elevation of Privilege

**Threat:** Standard user gains admin capabilities or accesses another merchant's data.

**Attack Vectors:**
- JWT claim manipulation to change role or merchant_id
- IDOR via sequential transaction IDs allowing cross-merchant access
- API key with excessive permissions

**Mitigations:**
- JWT signed with RS256 (asymmetric) — claims cannot be modified without private key
- All queries scoped to `merchant_id` from JWT claims (not user input)
- API keys scoped to merchant with minimal permissions
- Role-based access control on admin endpoints

**Residual Risk:** Low — strong tenant isolation via JWT-derived merchant scoping.

## Recommendations

1. **[HIGH]** Implement token blacklisting for compromised refresh tokens
2. **[MEDIUM]** Add IP-based anomaly detection for login attempts
3. **[MEDIUM]** Implement webhook URL validation (prevent internal network access)
4. **[LOW]** Add request signing for API-to-gateway communication
5. **[LOW]** Implement certificate pinning for payment gateway connections

## Appendix: Threat Summary

| Category | Threats Identified | Mitigated | Residual Risk |
|----------|-------------------|-----------|---------------|
| Spoofing | 3 | 3 | Medium |
| Tampering | 3 | 3 | Low |
| Denial of Service | 3 | 3 | Medium |
| Elevation of Privilege | 3 | 3 | Low |
