# Field Asset Check-Out Service

A production-quality Django REST backend service for managing field equipment check-outs, employee holds, background overdue flagging, and analytical reporting. Built with Python, Django REST Framework, PostgreSQL, Redis, Celery + Celery Beat, pytest-django, and Docker Compose.

---

## Quick Start & Setup Guide

### Option 1: Docker Compose (Recommended Production/Dev Setup)

Follow these exact steps from repository clone to a running API:

1. **Clone the repository**:
   ```bash
   git clone <repo-url>
   cd ArtikateStudio_Assignment
   ```

2. **Start all services with Docker Compose**:
   ```bash
   docker compose up -d --build
   ```
   *This starts 5 containers: PostgreSQL (`db`), Redis (`redis`), Django REST API (`web`), Celery Worker (`celery_worker`), and Celery Beat (`celery_beat`). Database migrations run automatically via `entrypoint.sh`.*

3. **Seed Demo Data**:
   ```bash
   docker compose exec web python manage.py seed_demo_data
   ```
   *Output will include the generated Admin Auth Token (e.g., `Authorization: Token <token>`).*

4. **Verify Health Check Endpoint**:
   ```bash
   curl http://localhost:8000/api/v1/health/
   ```

---

### Option 2: Local Development Setup (Virtual Environment)

1. **Create & Activate Virtual Environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .\.venv\Scripts\activate
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Apply Database Migrations**:
   ```bash
   python manage.py migrate
   ```

4. **Seed Initial Demo Data**:
   ```bash
   python manage.py seed_demo_data
   ```

5. **Run Development Server**:
   ```bash
   python manage.py runserver 8000
   ```

6. **Run Test Suite**:
   ```bash
   pytest
   ```

---

## API Documentation & Endpoints Overview

Base URL: `/api/v1/`

Authentication: All endpoints except `/health/` require HTTP header:
`Authorization: Token <token_key>`

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `GET` | `/health/` | Unauthenticated database connection status check | No |
| `POST` | `/assets/` | Create a new asset | Yes |
| `GET` | `/assets/` | List assets (filter by `status`, `category`; search by `name`, `asset_tag`) | Yes |
| `GET` | `/assets/{id}/` | Retrieve asset details including `current_holder` object | Yes |
| `POST` | `/checkouts/` | Check out an asset (`asset_tag`, `employee_code`, `due_at`) | Yes |
| `POST` | `/checkouts/{id}/return/` | Return an asset (`condition_note`, `needs_maintenance`) | Yes |
| `GET` | `/employees/{code}/summary/` | Summary metrics computed via single ORM query | Yes |
| `GET` | `/reports/overdue/` | List open overdue checkouts (sorted most overdue first, `select_related`) | Yes |

---

## Architectural Choices & Authentication

### Auth Method Chosen: DRF Token Authentication (`rest_framework.authtoken`)

**Rationale**:
- **Stateless & Microservice-Ready**: Tokens allow clean HTTP API access without browser session overhead or CSRF cookie handling.
- **Reliable & Built-in**: Django REST Framework provides native Token authentication backed by database persistence and fast lookup.
- **Simplicity for Clients**: Clients pass `Authorization: Token <key>` in headers, ideal for mobile, CLI, or microservice clients.

---

## Assumptions

1. **Category & Status Enums**: Asset categories are strictly enforced as `CAMERA`, `LAPTOP`, `SENSOR`, or `VEHICLE`. Initial status defaults to `AVAILABLE`.
2. **Current Holder Definition**: `current_holder` is populated when asset status is `CHECKED_OUT` by looking up active `CheckOut` records where `returned_at` is null.
3. **Database Concurrency Protection**: Database row-level locks (`select_for_update()`) inside an explicit `transaction.atomic()` block prevent simultaneous checkouts for the same asset.
4. **Hourly Overdue Task**: Celery Beat schedules `flag_overdue_checkouts` at `crontab(minute=0)` (hourly). Idempotency is enforced at database level via `UniqueConstraint(checkout, notice_date)` on `OverdueNotice`.

---

## Known Gaps

1. **OAuth2 / SSO Integration**: Currently uses DRF Token Auth. In a multi-tenant enterprise deployment, OAuth2/OIDC via Keycloak/Okta would be added.
2. **Rate Limiting**: Throttling class defaults to standard DRF rules. Production load could benefit from Redis-backed custom rate limits per employee/client.

---

## Screen Recording

- **Link to Video Demonstration**: [Insert Video Link Here]
