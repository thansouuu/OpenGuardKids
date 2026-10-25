# 🛡️ OpenGuard Kids – Backend Server (`OGK-Server`)

> **Tech Stack:** Python 3.11+ · FastAPI · SQLite (WAL Mode) · SQLAlchemy ORM · Pydantic · Argon2id · AES-256-GCM · HMAC-SHA256 · WebSocket

---

## 🚀 How to Run Backend Server

Mở **PowerShell / Terminal** và chạy:

```powershell
cd OpenGuardKids/backend
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi passlib pyjwt cryptography httpx pytest email-validator
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

- **Backend API Base URL:** `http://127.0.0.1:8000`
- **Swagger UI (Interactive API Docs):** `http://127.0.0.1:8000/docs`
- **Automated Test Suite (Unit & Integration Tests):** `python test_backend.py` *(hoặc `python -m pytest test_backend.py -v`)*
- **Interactive CLI Demo Flow:** `python demo_flow.py`

---

## 📂 Backend Directory Structure

```text
backend/
├── main.py           # FastAPI entry point, CORS Middleware, Router mounting & Background Retention Worker (90d)
├── database.py       # SQLite Engine & SessionLocal, auto-enables PRAGMA journal_mode=WAL & foreign_keys=ON
├── models.py         # 8 SQLAlchemy ORM Models (Database Schema)
├── schemas.py        # Pydantic Schemas, F3 7-Field Event Validation & Second-Level Domain Sanitization
├── security.py       # Argon2id Password Hashing, AES-256-GCM Encryption, HMAC-SHA256 Signing, JWT/CSRF & IDOR Guard
├── ws_manager.py     # Real-Time WebSocket Connection Manager & Pending Command Queue (< 5s latency)
├── routers/
│   ├── auth.py       # Authentication, Brute-Force Lockout (15m after 5 failed attempts), Session Cookie & Child Profiles
│   ├── enroll.py     # 8-Character One-Time Enrollment Code (10m TTL), Device Pairing & Token Rotation (15m)
│   ├── policy.py     # Policy CRUD, Version Increment, HMAC-SHA256 Signature, Audit Logging & WebSocket Broadcast
│   ├── telemetry.py  # 60s Heartbeat, Idempotent Batch Event Ingestion & Urgent WebSocket Commands
│   └── reports.py    # Child Unlock Requests, Activity Summary Reports, Audit Log Viewer & Data Wipe API
├── demo_flow.py      # End-to-End CLI Demo Script (Parent <-> OGK-Server <-> Agent)
└── test_backend.py   # Automated Test Suite covering all Backend features
```

---

## ✨ Key Backend Features

### 1. Authentication, Session Security & IDOR Protection (`routers/auth.py` & `security.py`)
- **Parent Registration (`POST /api/v1/auth/register`):** Validates password length ($\ge 10$ characters), hashes passwords with **Argon2id**, and initializes a default `Child` profile with a read-only `child_view_token`.
- **Login & Brute-Force Protection (`POST /api/v1/auth/login`):** Implements a **15-minute account lockout** (`HTTP 429 Too Many Requests`) after 5 consecutive failed login attempts. Issues an `HttpOnly`, `Secure`, `SameSite=Lax` **Session Cookie** (12-hour TTL) paired with a `csrf_token`.
- **Family Profile & IDOR Guard (`GET /api/v1/auth/me` & `POST /api/v1/auth/children`):** Supports a **1 Parent : $n$ Children : $m$ Devices** relationship and enforces `verify_child_ownership()` (`child.parent_id == current_user.id`) on every parent endpoint to prevent **IDOR (Insecure Direct Object Reference)**.

### 2. Device Enrollment & Token Rotation (`routers/enroll.py`)
- **One-Time Enrollment Code (`POST /api/v1/enroll/generate-code`):** Generates a unique **8-character alphanumeric code** with a strict **10-minute TTL** after verifying parental consent (`consent_confirmed=true`).
- **Device Pairing (`POST /api/v1/enroll/pair`):** Exchanges the 8-character code for a `device_id`, short-lived **Access Token** (15-minute TTL), long-lived **Refresh Token** (stored as a SHA-256 hash), per-device `hmac_secret` (encrypted at rest using **AES-256-GCM**), and the initial signed `Policy` payload.
- **Token Refresh (`POST /api/v1/enroll/refresh`):** Rotates device **Access Tokens** every 15 minutes and rejects revoked devices (`is_revoked == True`).

### 3. Policy Engine, $7 \times 48$ Weekly Schedule & HMAC-SHA256 Integrity (`routers/policy.py`)
- **Policy Management (`GET / PUT /api/v1/policy/{child_id}`):**
  - Configures Weekday/Weekend screen-time quotas, Curfew hours, and a **$7 \times 48$ Weekly Schedule Matrix** (30-minute slots).
  - Manages 6 Web Filter Categories (`education`, `entertainment`, `social`, `games`, `inappropriate`, `doh`), **SafeSearch VIP Enforcement**, Application Rules with **SHA-256 file hashes**, and the **Permanent Whitelist** (`111.vn`, `chinhphu.vn`, `*.edu.vn`).
  - Automatically increments `version += 1`, computes a canonical **HMAC-SHA256** `hmac_signature`, records an `AuditLog` entry, and pushes a `SYNC_POLICY` event over **WebSocket**.

### 4. 60s Heartbeat, Idempotent Batch Events & Real-Time WebSocket (`routers/telemetry.py` & `ws_manager.py`)
- **Device Heartbeat (`POST /api/v1/heartbeat`):** Updates device `is_online` status, daily usage counters, and compares `policy_version` to flag `sync_policy_required`.
- **Data-Minimized Batch Event Ingestion (`POST /api/v1/events/batch`):**
  - Strictly enforces the **7-field F3 Event Schema** (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) with Pydantic `extra="forbid"` (rejects `window_title` or `full_url`).
  - Automatically sanitizes full URLs into **Second-Level Domains** (e.g., `https://portal.fit.hcmus.edu.vn/login?...` $\rightarrow$ `hcmus.edu.vn`) and deduplicates offline retries via `idempotency_key`.
- **Urgent WebSocket Commands (`POST /api/v1/commands/{child_id}/urgent` & `WS /ws/device/{device_id}`):**
  - Pushes `LOCK_NOW`, `UNLOCK`, and `ADD_TIME` commands to all devices of a child or a specific `device_id` over WebSocket in **$< 5$ seconds**.

### 5. Child Unlock Requests, Two-Way Transparency & 90-Day Data Retention (`routers/reports.py` & `main.py`)
- **Unlock & Time-Extension Requests (`POST /api/v1/requests` & `POST /api/v1/requests/{id}/review`):** Allows the child to request extra time (`TIME_EXTENSION`) or domain unblocking (`UNBLOCK_DOMAIN`); parent approval triggers an immediate WebSocket push to the Agent.
- **Activity Summary & Audit Logs (`GET /api/v1/reports/{child_id}/summary` & `GET /api/v1/audit/{child_id}`):** Serves Top 10 `.exe` Applications, Top 10 Second-Level Domains, and the `AuditLog` history to both Parent sessions and read-only Child sessions (`X-Child-View-Token`).
- **Right to Erasure & 90-Day Auto-Purge (`DELETE /api/v1/children/{child_id}/data`):** Wipes all server-side events/requests for a child on demand, dispatches `WIPE_LOCAL_CACHE` to the Agent, and runs the background task `purge_expired_events_90d()` to delete events older than 90 days.

---

## 🗄️ Database Schema (8 SQLite Tables in `models.py`)

| # | Table Name | Primary Responsibility |
| :--- | :--- | :--- |
| 1 | `users` | Parent / Admin accounts (`Argon2id` password hash, `role`, brute-force lockout fields, AES-GCM `totp_secret`) |
| 2 | `children` | Child profiles (`parent_id` FK, `age_group` `6-11` / `12-15`, read-only `child_view_token`) |
| 3 | `devices` | Paired child PCs (`device_id`, online status, SHA-256 `refresh_token_hash`, AES-GCM `shared_hmac_secret_enc`) |
| 4 | `enrollment_codes` | 8-character one-time pairing codes with 10-minute expiration (`expires_at`, `is_used`) |
| 5 | `policies` | Versioned child policies (quotas, $7 \times 48$ schedule JSON, web/app rules, `version`, `hmac_signature`) |
| 6 | `events` | Strict 7-field F3 telemetry events (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) + `idempotency_key` |
| 7 | `unlock_requests` | Child time-extension / domain-unblock requests and parent review responses |
| 8 | `audit_logs` | Immutable audit trail (`actor_id`, `actor_name`, `ip_address`, `action`, `old_value_json`, `new_value_json`, `timestamp`) |
