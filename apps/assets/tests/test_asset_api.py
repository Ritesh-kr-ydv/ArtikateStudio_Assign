import pytest
from datetime import date
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from apps.assets.models import Asset, Employee, CheckOut, AssetCategory, AssetStatus

@pytest.mark.django_db
class TestAssetAPI:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(username='testuser', password='password123')
        self.client = APIClient()

    def test_asset_endpoints_authentication_required(self):
        res_list = self.client.get('/api/v1/assets/')
        assert res_list.status_code == status.HTTP_401_UNAUTHORIZED

        res_create = self.client.post('/api/v1/assets/', {})
        assert res_create.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_asset_success(self):
        self.client.force_authenticate(user=self.user)
        payload = {
            "asset_tag": "CAM-100",
            "name": "Sony FX3 Camera",
            "category": "CAMERA",
            "purchase_date": "2025-02-01"
        }
        res = self.client.post('/api/v1/assets/', payload, format='json')
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data['asset_tag'] == 'CAM-100'
        assert res.data['status'] == 'AVAILABLE'
        assert res.data['current_holder'] is None

    def test_list_assets_filtering_and_search(self):
        self.client.force_authenticate(user=self.user)
        Asset.objects.create(asset_tag="CAM-101", name="Canon EOS R5", category=AssetCategory.CAMERA, status=AssetStatus.AVAILABLE, purchase_date=date(2025, 1, 1))
        Asset.objects.create(asset_tag="LAP-201", name="Dell XPS 15", category=AssetCategory.LAPTOP, status=AssetStatus.CHECKED_OUT, purchase_date=date(2025, 1, 1))
        Asset.objects.create(asset_tag="SEN-301", name="Thermal Sensor", category=AssetCategory.SENSOR, status=AssetStatus.MAINTENANCE, purchase_date=date(2025, 1, 1))

        # Filter by category
        res = self.client.get('/api/v1/assets/?category=CAMERA')
        assert res.status_code == status.HTTP_200_OK
        assert len(res.data['results']) == 1
        assert res.data['results'][0]['asset_tag'] == 'CAM-101'

        # Filter by status
        res_status = self.client.get('/api/v1/assets/?status=MAINTENANCE')
        assert res_status.status_code == status.HTTP_200_OK
        assert len(res_status.data['results']) == 1
        assert res_status.data['results'][0]['asset_tag'] == 'SEN-301'

        # Search by tag or name
        res_search = self.client.get('/api/v1/assets/?search=Dell')
        assert res_search.status_code == status.HTTP_200_OK
        assert len(res_search.data['results']) == 1
        assert res_search.data['results'][0]['asset_tag'] == 'LAP-201'

    def test_retrieve_asset_detail_with_current_holder(self):
        self.client.force_authenticate(user=self.user)
        asset = Asset.objects.create(
            asset_tag="LAP-202",
            name="ThinkPad P1",
            category=AssetCategory.LAPTOP,
            status=AssetStatus.CHECKED_OUT,
            purchase_date=date(2025, 1, 1)
        )
        emp = Employee.objects.create(
            employee_code="EMP-777",
            full_name="Alice Smith",
            email="alice@example.com"
        )
        from django.utils import timezone
        CheckOut.objects.create(
            asset=asset,
            employee=emp,
            due_at=timezone.now() + timezone.timedelta(days=5)
        )

        res = self.client.get(f'/api/v1/assets/{asset.id}/')
        assert res.status_code == status.HTTP_200_OK
        assert res.data['current_holder'] == {
            "employee_code": "EMP-777",
            "full_name": "Alice Smith"
        }
