import pytest
from datetime import date
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from apps.assets.models import Asset, Employee, CheckOut, AssetCategory, AssetStatus

@pytest.mark.django_db
class TestEmployeeSummaryAPI:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(username='reportuser', password='password123')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.employee = Employee.objects.create(
            employee_code="EMP-SUM-1",
            full_name="Summary Tester",
            email="summary@example.com"
        )

    def test_employee_summary_metrics(self):
        now = timezone.now()

        # 1. Returned checkout held for exactly 2 days
        ast1 = Asset.objects.create(asset_tag="AST-1", name="Camera 1", category=AssetCategory.CAMERA, purchase_date=date(2025, 1, 1))
        c1 = CheckOut.objects.create(
            asset=ast1,
            employee=self.employee,
            due_at=now + timezone.timedelta(days=5)
        )
        c1.checked_out_at = now - timezone.timedelta(days=4)
        c1.returned_at = now - timezone.timedelta(days=2) # 2 days hold duration
        c1.save()

        # 2. Open checkout, not overdue
        ast2 = Asset.objects.create(asset_tag="AST-2", name="Laptop 1", category=AssetCategory.LAPTOP, purchase_date=date(2025, 1, 1), status=AssetStatus.CHECKED_OUT)
        c2 = CheckOut.objects.create(
            asset=ast2,
            employee=self.employee,
            due_at=now + timezone.timedelta(days=5)
        )

        # 3. Open checkout, currently overdue
        ast3 = Asset.objects.create(asset_tag="AST-3", name="Sensor 1", category=AssetCategory.SENSOR, purchase_date=date(2025, 1, 1), status=AssetStatus.CHECKED_OUT)
        c3 = CheckOut.objects.create(
            asset=ast3,
            employee=self.employee,
            due_at=now - timezone.timedelta(days=3)
        )

        res = self.client.get(f'/api/v1/employees/{self.employee.employee_code}/summary/')
        assert res.status_code == status.HTTP_200_OK
        data = res.data
        assert data['employee_code'] == 'EMP-SUM-1'
        assert data['total_checkouts'] == 3
        assert data['currently_held'] == 2
        assert data['currently_overdue'] == 1
        assert data['mean_hold_duration_days'] == 2.0

    def test_employee_summary_non_existent_returns_404(self):
        res = self.client.get('/api/v1/employees/NON-EXISTENT/summary/')
        assert res.status_code == status.HTTP_404_NOT_FOUND
