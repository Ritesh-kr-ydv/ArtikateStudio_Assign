import pytest
from datetime import date
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from apps.assets.models import Asset, Employee, CheckOut, AssetCategory, AssetStatus

@pytest.mark.django_db
class TestOverdueReportAPI:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(username='overdueuser', password='password123')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.emp = Employee.objects.create(
            employee_code="EMP-R1",
            full_name="Report Worker",
            email="report@example.com"
        )

    def test_overdue_report_list_and_sorting(self):
        now = timezone.now()

        # 1. Overdue by 5 days (most overdue)
        ast1 = Asset.objects.create(asset_tag="REP-1", name="Heavy Drone", category=AssetCategory.VEHICLE, purchase_date=date(2025, 1, 1), status=AssetStatus.CHECKED_OUT)
        c1 = CheckOut.objects.create(
            asset=ast1,
            employee=self.emp,
            due_at=now - timezone.timedelta(days=5)
        )

        # 2. Overdue by 2 days
        ast2 = Asset.objects.create(asset_tag="REP-2", name="Field Camera", category=AssetCategory.CAMERA, purchase_date=date(2025, 1, 1), status=AssetStatus.CHECKED_OUT)
        c2 = CheckOut.objects.create(
            asset=ast2,
            employee=self.emp,
            due_at=now - timezone.timedelta(days=2)
        )

        # 3. Not overdue (due in 3 days)
        ast3 = Asset.objects.create(asset_tag="REP-3", name="Rugged Laptop", category=AssetCategory.LAPTOP, purchase_date=date(2025, 1, 1), status=AssetStatus.CHECKED_OUT)
        c3 = CheckOut.objects.create(
            asset=ast3,
            employee=self.emp,
            due_at=now + timezone.timedelta(days=3)
        )

        # 4. Returned item (was overdue, but returned)
        ast4 = Asset.objects.create(asset_tag="REP-4", name="GPS Sensor", category=AssetCategory.SENSOR, purchase_date=date(2025, 1, 1), status=AssetStatus.AVAILABLE)
        c4 = CheckOut.objects.create(
            asset=ast4,
            employee=self.emp,
            due_at=now - timezone.timedelta(days=10),
            returned_at=now - timezone.timedelta(days=1)
        )

        res = self.client.get('/api/v1/reports/overdue/')
        assert res.status_code == status.HTTP_200_OK
        results = res.data['results']
        assert len(results) == 2

        # Most overdue first
        assert results[0]['asset_tag'] == 'REP-1'
        assert results[0]['employee_code'] == 'EMP-R1'
        assert results[0]['days_overdue'] >= 4.9

        assert results[1]['asset_tag'] == 'REP-2'
        assert results[1]['days_overdue'] >= 1.9
