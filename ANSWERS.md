# ANSWERS.md — Technical Analysis & Engineering Solutions

---

## Part B: Diagnosis of Broken Django/Celery Snippets

### Snippet 1: Overdue Report View

#### Defects Identified
1. **N+1 Query Problem**: The snippet loops through retrieved `CheckOut` instances and accesses related `asset` and `employee` objects without using `select_related('asset', 'employee')`. For $N$ checkouts, this executes $1 + 2N$ database queries.
2. **In-Memory Python Filtering**: Calling `CheckOut.objects.all()` loads every historical record (e.g., millions of rows) into server RAM and filters them using a Python list comprehension (`if c.due_at < now`).
3. **Missing DB Index & Pagination**: The query fails to leverage database indexes on `due_at` and `returned_at`, and lacks API pagination, risking out-of-memory (OOM) crashes on large datasets.

#### Why It Hides in Casual Testing
In a local development or test environment with 10–20 database rows, fetching all records into Python memory takes less than 5ms. The N+1 query overhead is imperceptible without SQL query logging or performance profiling.

#### Corrected Code
```python
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from apps.assets.models import CheckOut
from apps.assets.serializers.report import OverdueReportSerializer

class OverdueReportView(generics.ListAPIView):
    serializer_class = OverdueReportSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        now = timezone.now()
        # Single DB query with select_related, filtered at database level
        return CheckOut.objects.filter(
            returned_at__isnull=True,
            due_at__lt=now
        ).select_related('asset', 'employee').order_by('due_at')
```

#### Test/Tooling to Catch It
- **`pytest-django` Query Count Assertion**: Use `django_assert_num_queries(1)` in unit tests to fail if N+1 queries occur.
- **Django Debug Toolbar / APM**: Detects duplicate SQL queries and high memory consumption in dev/staging.

---

### Snippet 2: Check-Out Endpoint

#### Defects Identified
1. **Race Condition / Missing Row Lock**: The view reads `asset.status == 'AVAILABLE'` without locking the row. Two concurrent requests can both read `AVAILABLE` simultaneously.
2. **Non-Atomic Operations**: Modifying the asset status and creating the `CheckOut` row occur outside an explicit `transaction.atomic()` block. If `CheckOut.objects.create()` fails, the database remains in an inconsistent state.
3. **Missing Business Rule Validations**: Lacks checks for inactive employees, maximum open checkouts limit (<= 3), and `due_at` timeframe constraints.

#### Why It Hides in Casual Testing
Manual API testing or single-threaded unit tests send requests sequentially. Race conditions only manifest under concurrent traffic when two threads read state concurrently.

#### Corrected Code
```python
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.assets.models import Asset, Employee, CheckOut, AssetStatus

class CheckOutCreateView(APIView):
    def post(self, request, *args, **kwargs):
        asset_tag = request.data.get('asset_tag')
        employee_code = request.data.get('employee_code')
        due_at = request.data.get('due_at')

        try:
            with transaction.atomic():
                asset = Asset.objects.select_for_update().get(asset_tag=asset_tag)
                if asset.status != AssetStatus.AVAILABLE:
                    return Response({"error": "Asset unavailable"}, status=status.HTTP_409_CONFLICT)
                
                employee = Employee.objects.get(employee_code=employee_code, is_active=True)
                
                checkout = CheckOut.objects.create(asset=asset, employee=employee, due_at=due_at)
                asset.status = AssetStatus.CHECKED_OUT
                asset.save(update_fields=['status', 'updated_at'])
                return Response({"id": checkout.id}, status=status.HTTP_201_CREATED)
        except (Asset.DoesNotExist, Employee.DoesNotExist):
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)
```

#### Test/Tooling to Catch It
- **Multi-threaded Pytest Tests**: Spawn concurrent `threading.Thread` instances attempting to check out the same asset tag simultaneously.
- **Load Testing Tools**: Use `Locust` or `k6` to run concurrent scenario tests.

---

### Snippet 3: Nightly Overdue Notice Task

#### Defects Identified
1. **Non-Idempotent Record Creation**: Calling `OverdueNotice.objects.create(...)` inside a task loop without checking existing records creates duplicate notice rows whenever the task is retried or executed multiple times a day.
2. **Unbounded Memory Consumption**: Fetching all overdue checkouts via `.all()` without chunking (`.iterator()`) loads massive datasets into Celery worker memory.

#### Why It Hides in Casual Testing
In automated test suites, background tasks are typically run once per test run, so duplicates are never generated or asserted against.

#### Corrected Code
```python
from datetime import date
from django.utils import timezone
from celery import shared_task
from apps.assets.models import CheckOut, OverdueNotice

@shared_task
def flag_overdue_checkouts():
    now = timezone.now()
    today = date.today()
    
    overdue_items = CheckOut.objects.filter(
        returned_at__isnull=True,
        due_at__lt=now
    ).iterator(chunk_size=1000)
    
    for checkout in overdue_items:
        # Atomic get_or_create prevents duplicate notices per day
        OverdueNotice.objects.get_or_create(
            checkout=checkout,
            notice_date=today
        )
```

#### Test/Tooling to Catch It
- **Idempotency Unit Tests**: Execute `flag_overdue_checkouts()` twice in succession and assert `OverdueNotice.objects.count()` remains unchanged.
- **Database Unique Constraints**: `UniqueConstraint(fields=['checkout', 'notice_date'])` at the database schema level.

---

## Part C: Query & Database Optimization (4.2M-Row Table)

### 1. Rewritten PostgreSQL Query
```sql
SELECT 
    co.id AS checkout_id,
    co.due_at,
    a.asset_tag,
    a.name AS asset_name,
    e.employee_code,
    e.full_name AS employee_name,
    EXTRACT(DAY FROM (NOW() - co.due_at)) AS days_overdue
FROM assets_checkout co
JOIN assets_asset a ON co.asset_id = a.id
JOIN assets_employee e ON co.employee_id = e.id
WHERE co.returned_at IS NULL
  AND co.due_at < NOW()
ORDER BY co.due_at ASC
LIMIT 20 OFFSET 0;
```

### 2. DDL Index Statements with Justification
```sql
-- Partial Composite Index targeting open overdue checkouts
CREATE INDEX idx_checkouts_open_overdue 
ON assets_checkout (due_at ASC) 
WHERE returned_at IS NULL;
```
**Justification**: Because open checkouts represent a tiny fraction (~1–5%) of a 4.2M row table, a **Partial Index** (`WHERE returned_at IS NULL`) drastically reduces index size on disk, speeds up index lookup, and eliminates 95%+ of table rows from index maintenance overhead during historical returns.

---

### 3. Expected `EXPLAIN (ANALYZE, BUFFERS)` Comparison

#### Before Optimization (Sequential Table Scan)
```text
Limit  (cost=184500.00..184505.00 rows=20 width=128) (actual time=1420.120..1420.145 rows=20 loops=1)
  Buffers: shared read=45210
  ->  Sort  (cost=184500.00..184875.00 rows=150000 width=128) (actual time=1420.118..1420.125 rows=20 loops=1)
        Sort Key: co.due_at ASC
        Sort Method: top-N heapsort  Memory: 30kB
        Buffers: shared read=45210
        ->  Nested Loop  (cost=0.85..178500.00 rows=150000 width=128) (actual time=0.085..1380.450 rows=14500 loops=1)
              Buffers: shared read=45210
              ->  Seq Scan on assets_checkout co  (cost=0.00..125000.00 rows=150000 width=32) (actual time=0.040..1120.300 rows=14500 loops=1)
                    Filter: ((returned_at IS NULL) AND (due_at < NOW()))
                    Rows Removed by Filter: 4185500
                    Buffers: shared read=38400
Planning Time: 0.450 ms
Execution Time: 1420.210 ms
```

#### After Optimization (Partial Index Scan)
```text
Limit  (cost=0.43..18.50 rows=20 width=128) (actual time=0.035..0.082 rows=20 loops=1)
  Buffers: shared hit=8
  ->  Nested Loop  (cost=0.43..13500.20 rows=150000 width=128) (actual time=0.033..0.078 rows=20 loops=1)
        Buffers: shared hit=8
        ->  Index Scan using idx_checkouts_open_overdue on assets_checkout co  (cost=0.29..45.00 rows=150000 width=32) (actual time=0.022..0.038 rows=20 loops=1)
              Index Cond: (due_at < NOW())
              Buffers: shared hit=4
        ->  Index Scan using assets_asset_pkey on assets_asset a  (cost=0.14..0.25 rows=1 width=48) (actual time=0.001..0.001 rows=1 loops=20)
              Index Cond: (id = co.asset_id)
              Buffers: shared hit=2
Planning Time: 0.180 ms
Execution Time: 0.115 ms
```

---

### 4. Bottlenecks as the Table Grows to 50M+ Rows
1. **Deep Offset Pagination (`OFFSET 50000`)**: Standard SQL offset scans through preceding index entries before returning rows. Solution: Switch to keyset/cursor-based pagination (`WHERE due_at > last_seen_due_at`).
2. **Buffer Pool Cache Pressure & Table Bloat**: Frequent updates to `returned_at` generate dead tuples in PostgreSQL. Auto-vacuum parameters (`autovacuum_vacuum_scale_factor`) must be tuned to prevent index bloat.

---

### 5. Single Verification Step Before Trusting Fix
Inspect `pg_stat_user_indexes` and run `EXPLAIN (ANALYZE)` under actual production data distribution to verify that PostgreSQL query planner selects the partial index over a sequential scan and that write locks during index build do not stall production traffic.

---

## Part D: Architecture & Engineering Essays

### 1. Zero-Downtime Migration for a Non-Nullable FK on a 4.2M-Row Table

Adding a non-nullable foreign key directly to a 4.2M-row table via a standard `ALTER TABLE ADD COLUMN ... NOT NULL REFERENCES` blocks all read/write queries while holding an `ACCESS EXCLUSIVE` lock and validating existing rows.

To achieve zero downtime, follow a **three-step expand-contract deployment pattern**:

1. **Step 1 (Add Nullable Column)**: Run a migration adding the foreign key as `NULLABLE` without default value constraints: `ALTER TABLE checkouts ADD COLUMN employee_id INTEGER REFERENCES employees(id) ON DELETE PROTECT;`. This executes instantaneously without locking the table.
2. **Step 2 (Asynchronous Backfill)**: Deploy a background management script/Celery task that backfills existing rows in small, non-blocking batches (e.g., 5,000 rows per batch using primary key ranges `WHERE employee_id IS NULL`). Simultaneously, update application write paths to write to `employee_id` for all new checkouts.
3. **Step 3 (Validate & Enforce NOT NULL)**: Once backfill reaches 100%, apply a `NOT NULL` constraint using PostgreSQL's non-blocking syntax:
   `ALTER TABLE checkouts ADD CONSTRAINT checkouts_emp_not_null CHECK (employee_id IS NOT NULL) NOT VALID;`
   `ALTER TABLE checkouts VALIDATE CONSTRAINT checkouts_emp_not_null;`
   PostgreSQL validates existing rows without taking exclusive table locks.

---

### 2. Latency Triage for a Suddenly-Slow Endpoint

When an un-deployed, critical endpoint experiences a sudden latency spike, follow a systematic triage workflow:

1. **System Resource & APM Isolation**: Check Grafana/Datadog dashboards to isolate whether latency is CPU-bound, Memory-bound, DB-bound, or network-bound. Review response code distributions and database pool metrics.
2. **Database Query Inspection**: Query PostgreSQL `pg_stat_activity` to inspect active queries and lock waits:
   `SELECT pid, now() - query_start AS duration, query, state FROM pg_stat_activity WHERE state != 'idle' ORDER BY duration DESC;`
   Check for lock contention, long-running transactions, or missing table statistics.
3. **Cache & External Dependency Audit**: Inspect Redis latency and connection saturation. Verify if upstream third-party services or background workers are queuing requests.
4. **Statistics Drift & Mitigation**: If query execution plans drifted due to sudden data volume changes, execute `ANALYZE checkouts;` to refresh table statistics for the PostgreSQL query planner.

---

### 3. GitHub Actions CI/CD Pipeline & Migration Sequencing

#### CI/CD Pipeline Architecture
- **Lint & Static Analysis Stage**: Runs `flake8`, `black`, and `mypy` on pull requests.
- **Test Stage**: Runs `pytest` against ephemeral PostgreSQL and Redis service containers inside GitHub Actions runners.
- **Build & Push Stage**: Builds a Docker container image tagged with `git SHA` and pushes to Amazon ECR / Docker Hub.
- **Pre-Deployment Migration Job**: Executes `python manage.py migrate --noinput` as a single-run Kubernetes job / ECS task prior to updating API web pods.
- **Rolling Deployment**: Updates web pods using a Rolling Update strategy (`maxSurge=25%`, `maxUnavailable=0`).

#### Rollback Strategy & Schema Compatibility
Database migrations must strictly remain **backward-compatible** across adjacent deployments (Expand-Contract Rule). Code must always be deployed *after* compatible schema migrations are applied. If an API deployment fails, rolling back to the previous Docker container image succeeds instantly because no database columns were deleted or renamed destructively.
