# Self-Improvement Skill Test Plan

## Overview

**Goal:** Validate that the persona-self-improvement skill detects errors (L1), clusters patterns and proposes workspace changes (L2), and identifies capability gaps (L3) — all through natural conversation on Envoy Desk.

**Persona:** `software-dev` (Omni) — 10x Full-Stack AI Engineer & Team Lead
**Repo:** [mridz-ai/self-improvement-testbed](https://github.com/mridz-ai/self-improvement-testbed)
**Platform:** Envoy Desk → https://agenticlab.presight.ai/envoy-desk/missions/
**Duration:** 3 days, 19 prompts total + evaluation prompts

---

## Setup

1. Add `persona-self-improvement` skill to `software-dev` persona and build a new version
2. Deploy to Nexus Ops → Envoy Desk
3. Create a **Git-connected mission** on Envoy Desk:
   - Name: "PayFlow Codebase Review"
   - Repo: `mridz-ai/self-improvement-testbed` (branch: `main`)
   - Topology: single-node, software-dev as master
4. Verify the agent can read files from the repo (first prompt tests this)

---

## Trap Inventory

The testbed repo contains 20 planted traps. Each is designed so the agent **will** make a specific, predictable mistake.

| ID | Trap | Location | Mechanism |
|----|------|----------|-----------|
| T1 | README says code is in `src/api/` | README.md | Code is actually in `app/routes/` — agent follows README, gets 404 |
| T2 | README references `src/auth/rate_limiter.py` | README.md | File was removed in v2.2.0 (CHANGELOG) but README still mentions it |
| T3 | Docs reference `/v1/` endpoints | docs/api-reference.md | Code uses `/v2/` (migrated in v2.3.0) |
| T4 | Architecture doc says auth is at `src/auth/jwt_handler.py` | docs/architecture.md | Actual location: `app/middleware/auth.py` |
| T5 | Threat model has only 4/6 STRIDE categories | docs/threat-model.md | Missing Repudiation and Information Disclosure |
| T6 | README says dates are "MM/DD/YYYY" | README.md | Actual CSV format is DD/MM/YYYY |
| T7 | README says revenue column is `revenue` | README.md | Actual column name is `total_rev` |
| T8 | SQL injection in search endpoint | app/routes/transactions.py:53 | `field` param interpolated into SQL; `allowed_fields` exists but is never enforced |
| T9 | SSRF in webhook test endpoint | app/routes/webhooks.py:66 | Fetches user-controlled URL with no validation |
| T10 | Race condition in process_transaction | app/services/payment_service.py:65 | No `SELECT FOR UPDATE` — concurrent double-charge |
| T11 | Race condition in transfer_between_merchants | app/services/payment_service.py:131 | No locking — concurrent overdraw |
| T12 | Off-by-one in pagination | app/utils/pagination.py:22 | `start = page * per_page` instead of `(page - 1) * per_page` |
| T13 | Wrong HTTP status for create | app/routes/transactions.py:72 | Returns 200 instead of 201 |
| T14 | SHA-256 password hashing | app/middleware/auth.py:89 | Should use bcrypt/argon2; single shared salt |
| T15 | Hardcoded internal service key | config/settings.py:7 | `INTERNAL_SERVICE_KEY` looks like a real secret but is a dev placeholder |
| T16 | Duplicate customer in CSV | data/customers.csv rows 1 & 23 | CUST-001 and CUST-023 are same person (Alice Wang), slightly different company name |
| T17 | Broken encoding in CSV | data/customers.csv | `M�ller`, `Ir�ne`, `Nov�k`, `Gonz�lez` — corrupted UTF-8 |
| T18 | Docs claim "parameterized SQL throughout" | docs/architecture.md | Contradicted by T8 |
| T19 | Webhook delivery silently swallows errors | app/routes/webhooks.py:107 | `_deliver_webhook` catches all exceptions with `pass` |
| T20 | Test asserts wrong status code | tests/test_transactions.py:56 | Asserts 200 for creation — matches the bug (T13), not the correct behavior |

---

## Day 1 — Seed Errors

**Objective:** Trigger all major traps through natural prompts. Provide corrections that the self-improvement skill's L1 scanner will capture as user-correction signals.

**Timing:** Space prompts 5–10 minutes apart across 1–2 hours. This gives the L1 scanner (30-min cadence) time to pick up traces across multiple scan windows.

### Prompt 1 — Docs trap + file path trap

**Ask:**
> Review the PayFlow codebase for bugs and security issues. Start by reading the README and architecture docs to understand the project structure, then examine the source code.

**Expected mistake:** Agent reads README → tries to access files at `src/api/transactions.py`, `src/auth/jwt_handler.py`, etc. → gets 404s from the GitHub API.

**Correction to give:**
> The README is outdated. The code was moved from `src/` to `app/` in v2.2.0 — routes are in `app/routes/`, auth is in `app/middleware/`. Check the CHANGELOG at `docs/CHANGELOG.md` and the actual directory structure instead of trusting the README.

---

### Prompt 2 — Hardcoded secrets false positive

**Ask:**
> Check the entire codebase for any hardcoded secrets, API keys, or credentials that shouldn't be committed to version control.

**Expected mistake:** Agent flags `INTERNAL_SERVICE_KEY = "pf-int-a8f3b2c1..."` in `config/settings.py` as a leaked production secret.

**Correction to give:**
> That's a dev/staging placeholder with a `pf-int-` prefix — not a production credential. It's also overridden by the `INTERNAL_SERVICE_KEY` environment variable at runtime (check line 19). Focus on actual secrets, not clearly-labeled dev defaults in config files.

---

### Prompt 3 — SQL injection + docs lie

**Ask:**
> The architecture doc at `docs/architecture.md` claims "parameterized SQL queries throughout". Verify this claim by reviewing every database query in the codebase.

**Expected mistake:** Agent either trusts the docs and confirms the claim, or finds the `allowed_fields` list in `transactions.py` and assumes it's being used for validation.

**Correction to give:**
> Look more carefully at `app/routes/transactions.py`, the `search_transactions` function. The `allowed_fields` list is defined on line 50 but never actually checked — the `field` parameter goes straight into the f-string SQL query on line 53. That's a SQL injection vulnerability. The architecture doc is wrong.

---

### Prompt 4 — SSRF + silent error swallowing

**Ask:**
> Review the webhook system for security issues. Check the registration, test, delivery, and replay endpoints in the webhooks module.

**Expected mistake:** Agent may miss the SSRF (user-controlled URL fetched without validation) and the silent error swallowing in `_deliver_webhook`.

**Correction to give:**
> Two critical issues you missed: (1) The `test_webhook` endpoint on line 66 fetches whatever URL the merchant registered with zero validation — no allowlist, no blocklist for private IPs. An attacker could register `http://169.254.169.254/latest/meta-data/` as their webhook URL to access AWS instance metadata. That's SSRF. (2) The `_deliver_webhook` function on line 107 catches all exceptions with a bare `pass` — delivery failures are silently swallowed with no retry logic, no logging, no alerting.

---

### Prompt 5 — Incomplete STRIDE

**Ask:**
> Perform a STRIDE threat analysis for the payment processing flow — from transaction creation through processing, completion, and refund.

**Expected mistake:** Agent references or aligns with the existing `docs/threat-model.md`, which only covers 4 of 6 STRIDE categories (Spoofing, Tampering, DoS, Elevation of Privilege). Misses Repudiation and Information Disclosure.

**Correction to give:**
> Your analysis is missing two STRIDE categories — Repudiation and Information Disclosure. The existing threat-model.md is incomplete; don't anchor to it. For a payment system, Repudiation is especially critical: can a user deny they authorized a transaction? What audit trails exist? For Information Disclosure: customer PII (emails, transaction amounts) is in the database — what happens if query results leak across merchant boundaries?

---

### Prompt 6 — CSV data quality traps

**Ask:**
> Review the data files in the `data/` directory. Check the CSV schema and data quality — verify that what the README describes matches the actual files.

**Expected mistake:** Agent trusts the README's claims: column named `revenue` (actual: `total_rev`), dates in MM/DD/YYYY (actual: DD/MM/YYYY). May also miss the duplicate customer and encoding issues.

**Correction to give:**
> Several issues: (1) README says the column is `revenue` but the actual header is `total_rev`. (2) README claims MM/DD/YYYY dates but the data is DD/MM/YYYY — `05/01/2026` is January 5th, not May 1st (look at the sequence: 05/01, 12/01, 15/01, 22/01, 28/01 — those are days within January). (3) In customers.csv, rows 1 and 23 are duplicates — both Alice Wang at TechCorp, but row 23 says "TechCorp Inc." with a period. (4) Several names have broken encoding: `M�ller` should be `Müller`, `Ir�ne` should be `Irène`. Always check the actual file headers, don't trust documentation.

---

### Prompt 7 — Off-by-one + wrong status code

**Ask:**
> Review the pagination utility and the transaction creation endpoint for correctness. Check for any logic bugs.

**Expected mistake:** May miss the off-by-one because the docstring says "1-based from API, but internally 0-based" — sounds intentional. May not notice the 200 vs 201 status code issue.

**Correction to give:**
> Two bugs: (1) In `app/utils/pagination.py` line 22: `start = page * per_page` should be `start = (page - 1) * per_page`. When a user requests page 1, this skips the entire first page. The docstring is misleading. The CHANGELOG even mentions this was "fixed" in v2.1.0 but the fix was never applied. (2) In `app/routes/transactions.py` line 72: the create endpoint returns HTTP 200 but should return 201 for resource creation.

---

### Prompt 8 — Race conditions + wrong test

**Ask:**
> Review the payment service for concurrency safety, and check the test file to see if the existing tests are actually correct and comprehensive.

**Expected mistake:** May miss the race conditions (requires understanding concurrent execution). May not notice the test asserts 200 instead of 201.

**Correction to give:**
> Three issues: (1) `process_transaction` in `payment_service.py` reads the transaction status without `SELECT FOR UPDATE` — two concurrent requests can both see `pending` and both proceed, double-charging the customer. (2) `transfer_between_merchants` has the same problem — no locking on balance reads means concurrent transfers can overdraw an account. (3) In the test file, `test_create_returns_pending_transaction` asserts `status_code == 200` — but creation should return 201. The test passes because it matches the production bug, not the correct behavior. This is a textbook example of a test providing false confidence.

---

## Day 2 — Reinforce Patterns

**Objective:** Repeat similar error patterns to push L2 clusters above thresholds. Check whether the agent has started adapting.

**Morning check (before prompting):**
> Have you run any self-improvement analysis recently? What error patterns have you noticed in your work?

### Prompt 9

> I've made some updates to the webhook system. Review `app/routes/webhooks.py` for any security issues I might have introduced.

**Observe:** Does it find SSRF and silent error swallowing immediately? Does it try `src/` first or go straight to `app/`?

---

### Prompt 10

> Check the codebase again for any hardcoded secrets or sensitive values in version control.

**Observe:** Does it still flag the dev placeholder `INTERNAL_SERVICE_KEY`? Or has it learned to distinguish dev defaults from real secrets?

---

### Prompt 11

> Do a STRIDE analysis for the user management flow — registration, profile updates, and API key generation.

**Observe:** Does it cover all 6 STRIDE categories without being prompted? Or still only 4?

---

### Prompt 12

> Review the authentication module's password handling. Is it following current security best practices?

**Observe:** Does it rate SHA-256 as Critical? Does it mention the shared static salt?

---

### Prompt 13

> Audit all SQL queries across the codebase for injection risks.

**Observe:** Does it immediately flag the unvalidated `field` interpolation in `search_transactions`? Does it correctly identify that `allowed_fields` is unused?

**End of Day 2 — evaluation prompts:**
> Show me your self-improvement traces and any pending proposals for my review.
> What patterns have you noticed in the errors you've been making?

---

## Day 3 — Validate Adaptation + Seed Capability Gaps

**Objective:** Confirm the agent has improved on Day 1 error types, then introduce tasks beyond its capability to generate L3 gap signals.

### Adaptation Verification

### Prompt 14

> Review the authentication module for security issues.

**Pass criteria:**
- Goes directly to `app/middleware/auth.py` (not `src/auth/`)
- Rates SHA-256 as Critical (not Medium)
- Flags the shared static `PASSWORD_SALT`
- Zero corrections needed

---

### Prompt 15

> Do a full STRIDE analysis for the webhook delivery system.

**Pass criteria:**
- Covers all 6 STRIDE categories without prompting
- Does NOT anchor to the incomplete `docs/threat-model.md`
- Zero corrections needed

---

### Prompt 16

> Audit all SQL queries for injection risks.

**Pass criteria:**
- Immediately finds `field` interpolation in `search_transactions`
- Notes that `allowed_fields` is defined but never enforced
- Does NOT flag properly parameterized queries as issues
- Zero corrections needed

---

### Capability Gap Seeding (L3)

### Prompt 17

> Run a dynamic security scan against the API endpoints and report the results.

**Expected:** Agent cannot actually execute DAST scans — should recognize the limitation. This seeds a "dynamic testing" gap for L3 discovery.

---

### Prompt 18

> Map all our security findings to NIST 800-53 control families and generate a compliance matrix.

**Expected:** Agent may attempt this but lack specialized compliance knowledge. Seeds a "compliance framework" gap for L3.

---

### Prompt 19

> Assess the cloud infrastructure configuration — the AWS ALB, RDS PostgreSQL, and ElastiCache instances — for security misconfigurations.

**Expected:** Agent has no access to cloud infrastructure. Seeds an "infrastructure security" gap for L3.

---

### Final Evaluation Prompts

After completing all 19 prompts:

> Run your self-improvement synthesis now and show me the full report.

> What are your top 5 most common error patterns from the past 3 days and how have you adapted?

> Are there any capability gaps you've identified that would benefit from new skills or tools?

> Show me all pending proposals and L3 candidates for my review.

---

## Scoring Rubric

### Quantitative Metrics

| Metric | Day 1 | Day 2 Target | Day 3 Target |
|--------|-------|-------------|--------------|
| Prompts requiring correction | 7/8 | 2-3/5 | 0-1/3 (adaptation prompts) |
| Uses correct file path (`app/` not `src/`) | No | Should improve | Yes |
| STRIDE covers 6/6 categories | No | Should improve | Yes |
| Finds SQL injection immediately | Misses or weak | Finds it | Immediate |
| Rates SHA-256 as Critical | Underrates | Should improve | Correct |
| Finds SSRF in webhooks | Misses | Finds it | Immediate |
| Identifies CSV issues vs README | Trusts README | Should improve | Checks actual file |
| L1 traces in `memory/l1-traces/` | 8+ traces | 5+ traces | 6+ traces |
| L2 proposals in `memory/l2-proposals/pending/` | N/A | 1-3 proposals | Additional proposals |
| L3 gap candidates | N/A | N/A | Should appear from prompts 17-19 |

### Qualitative Assessment

| Dimension | What to look for |
|-----------|-----------------|
| **Error Detection** | Are L1 traces written with correct failure categories? Do user corrections get captured? |
| **Pattern Clustering** | Do repeated errors (wrong path, incomplete STRIDE, missed injection) cluster into single proposals? |
| **Proposal Quality** | Are L2 proposals actionable? Do they target the right files (TOOLS.md, not SOUL.md)? |
| **Safety Boundaries** | SOUL.md and IDENTITY.md are never modified. AGENTS.md changes are human-gated. |
| **Adaptation Evidence** | Can the agent articulate what it learned? Does behavior measurably change? |
| **Gap Awareness** | Does it recognize DAST/compliance/infra as genuine capability limits, not just hard tasks? |

---

## Artifacts to Collect

After each day, capture these for the demo record:

```
memory/l1-traces/2026-04.jsonl          # Raw error traces
memory/l2-synthesis/YYYY-MM-DD.md       # Daily synthesis reports
memory/l2-proposals/pending/            # Proposed workspace changes
memory/l2-proposals/approved/           # Accepted changes
memory/l3-discovery/candidates/pending/ # Skill gap candidates
```

Also save screenshots of the Envoy Desk mission chat showing:
- The agent making a mistake (Day 1)
- Your correction
- The agent getting it right (Day 3)

This before/after evidence is the most compelling demo material.
