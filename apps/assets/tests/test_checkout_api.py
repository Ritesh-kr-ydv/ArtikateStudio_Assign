import pytest
from datetime import date
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from apps.assets.models import Asset, Employee, CheckOut, AssetCategory, AssetStatus

@pytest.mark.django_db
class TestCheckOutAPI:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(username='testadmin', password='password123')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.asset1 = Asset.objects.create(
            asset_tag="CAM-001",
            name="Sony A7",
            category=AssetCategory.CAMERA,
            purchase_date=date(2025, 1, 1),
            status=AssetStatus.AVAILABLE
        )
        self.employee1 = Employee.objects.create(
            employee_code="EMP-001",
            full_name="John Active",
            email="john@example.com",
            is_active=True
        )

    def test_checkout_success(self):
        due_at = (timezone.now() + timezone.timedelta(days=7)).isoformat()
        payload = {
            "asset_tag": "CAM-001",
            "employee_code": "EMP-001",
            "due_at": due_at
        }
        res = self.client.post('/api/v1/checkouts/', payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED

        self.asset1.refresh_from_db()
        assert self.asset1.status == AssetStatus.CHECKED_OUT

    def test_checkout_rule1_not_available_returns_409(self):
        self.asset1.status = AssetStatus.MAINTENANCE
        self.asset1.save()

        due_at = (timezone.now() + timezone.timedelta(days=5)).isoformat()
        payload = {"asset_tag": "CAM-001", "employee_code": "EMP-001", "due_at": due_at}
        res = self.client.post('/api/v1/checkouts/', payload, format='json')
        assert res.status_code == status.HTTP_409_CONFLICT
        assert "not AVAILABLE" in res.data['error']

    def test_checkout_rule2_inactive_employee_returns_400(self):
        inactive_emp = Employee.objects.create(
            employee_code="EMP-999",
            full_name="Jane Inactive",
            email="inactive@example.com",
            is_active=False
        )
        due_at = (timezone.now() + timezone.timedelta(days=5)).isoformat()
        payload = {"asset_tag": "CAM-001", "employee_code": "EMP-999", "due_at": due_at}
        res = self.client.post('/api/v1/checkouts/', payload, format='json')
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "inactive" in res.data['error']

    def test_checkout_rule3_three_open_checkouts_limit_returns_409(self):
        # Create 3 open checkouts for employee1
        now = timezone.now()
        for i in range(3):
            ast = Asset.objects.create(
                asset_tag=f"TAG-{i}",
                name=f"Asset {i}",
                category=AssetCategory.LAPTOP,
                purchase_date=date(2025, 1, 1),
                status=AssetStatus.CHECKED_OUT
            )
            CheckOut.objects.create(asset=ast, employee=self.employee1, due_at=now + timezone.timedelta(days=5))

        due_at = (now + timezone.timedelta(days=5)).isoformat()
        payload = {"asset_tag": "CAM-001", "employee_code": "EMP-001", "due_at": due_at}
        res = self.client.post('/api/v1/checkouts/', payload, format='json')
        assert res.status_code == status.HTTP_409_CONFLICT
        assert "already holds 3 open check-outs" in res.data['error']

    def test_checkout_rule4_due_at_validation_returns_400(self):
        now = timezone.now()
        # Past due_at
        past_payload = {"asset_tag": "CAM-001", "employee_code": "EMP-001", "due_at": (now - timezone.timedelta(days=1)).isoformat()}
        res_past = self.client.post('/api/v1/checkouts/', past_payload, format='json')
        assert res_past.status_code == status.HTTP_400_BAD_REQUEST

        # Over 30 days future
        far_payload = {"asset_tag": "CAM-001", "employee_code": "EMP-001", "due_at": (now + timezone.timedelta(days=31)).isoformat()}
        res_far = self.client.post('/api/v1/checkouts/', far_payload, format='json')
        assert res_far.status_code == status.HTTP_400_BAD_REQUEST

    def test_checkout_rule8_unknown_asset_or_employee_returns_404(self):
        due_at = (timezone.now() + timezone.timedelta(days=5)).isoformat()

        # Unknown asset tag
        res_asset = self.client.post('/api/v1/checkouts/', {"asset_tag": "UNKNOWN", "employee_code": "EMP-001", "due_at": due_at}, format='json')
        assert res_asset.status_code == status.HTTP_404_NOT_FOUND

        # Unknown employee code
        res_emp = self.client.post('/api/v1/checkouts/', {"asset_tag": "CAM-001", "employee_code": "EMP-UNKNOWN", "due_at": due_at}, format='json')
        assert res_emp.status_code == status.HTTP_404_NOT_FOUND

    def test_return_checkout_success(self):
        due_at = timezone.now() + timezone.timedelta(days=5)
        checkout = CheckOut.objects.create(asset=self.asset1, employee=self.employee1, due_at=due_at)
        self.asset1.status = AssetStatus.CHECKED_OUT
        self.asset1.save()

        res = self.client.post(f'/api/v1/checkouts/{checkout.id}/return/', {"condition_note": "Slight scratch", "needs_maintenance": False}, format='json')
        assert res.status_code == status.HTTP_200_OK
        assert res.data['returned_at'] is not None

        self.asset1.refresh_from_db()
        assert self.asset1.status == AssetStatus.AVAILABLE

    def test_return_checkout_with_needs_maintenance(self):
        due_at = timezone.now() + timezone.timedelta(days=5)
        checkout = CheckOut.objects.create(asset=self.asset1, employee=self.employee1, due_at=due_at)
        self.asset1.status = AssetStatus.CHECKED_OUT
        self.asset1.save()

        res = self.client.post(f'/api/v1/checkouts/{checkout.id}/return/', {"condition_note": "Broken lens", "needs_maintenance": True}, format='json')
        assert res.status_code == status.HTTP_200_OK

        self.asset1.refresh_from_db()
        assert self.asset1.status == AssetStatus.MAINTENANCE

    def test_return_already_returned_checkout_returns_409(self):
        now = timezone.now()
        checkout = CheckOut.objects.create(
            asset=self.asset1,
            employee=self.employee1,
            due_at=now + timezone.timedelta(days=5),
            returned_at=now
        )
        res = self.client.post(f'/api/v1/checkouts/{checkout.id}/return/', {}, format='json')
        assert res.status_code == status.HTTP_409_CONFLICT
        assert "already been returned" in res.data['error']
