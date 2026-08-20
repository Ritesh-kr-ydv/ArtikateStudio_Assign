import pytest
from datetime import date
from django.utils import timezone
from apps.assets.models import Asset, Employee, CheckOut, OverdueNotice, AssetCategory, AssetStatus
from apps.assets.tasks import flag_overdue_checkouts

@pytest.mark.django_db
class TestTasks:

    def test_flag_overdue_checkouts_idempotency(self):
        now = timezone.now()

        emp = Employee.objects.create(
            employee_code="EMP-TASK",
            full_name="Task Worker",
            email="task@example.com"
        )
        ast = Asset.objects.create(
            asset_tag="TASK-AST",
            name="Field Sensor",
            category=AssetCategory.SENSOR,
            purchase_date=date(2025, 1, 1),
            status=AssetStatus.CHECKED_OUT
        )

        checkout = CheckOut.objects.create(
            asset=ast,
            employee=emp,
            due_at=now - timezone.timedelta(days=2) # Overdue
        )

        # First run: should create 1 notice
        res1 = flag_overdue_checkouts()
        assert "created 1 new notices" in res1
        assert OverdueNotice.objects.filter(checkout=checkout, notice_date=date.today()).count() == 1

        # Second run: should create 0 new notices (idempotent)
        res2 = flag_overdue_checkouts()
        assert "created 0 new notices" in res2
        assert OverdueNotice.objects.filter(checkout=checkout, notice_date=date.today()).count() == 1
