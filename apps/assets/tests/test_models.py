import pytest
from datetime import date
from django.utils import timezone
from django.db.utils import IntegrityError
from apps.assets.models import Asset, Employee, CheckOut, OverdueNotice, AssetCategory, AssetStatus

@pytest.mark.django_db
class TestModels:

    def test_create_asset(self):
        asset = Asset.objects.create(
            asset_tag="CAM-001",
            name="Sony Alpha A7 IV",
            category=AssetCategory.CAMERA,
            purchase_date=date(2025, 1, 15)
        )
        assert asset.status == AssetStatus.AVAILABLE
        assert str(asset) == "CAM-001 - Sony Alpha A7 IV"

    def test_asset_tag_unique_constraint(self):
        Asset.objects.create(
            asset_tag="CAM-001",
            name="Camera 1",
            category=AssetCategory.CAMERA,
            purchase_date=date(2025, 1, 15)
        )
        with pytest.raises(IntegrityError):
            Asset.objects.create(
                asset_tag="CAM-001",
                name="Camera 2",
                category=AssetCategory.CAMERA,
                purchase_date=date(2025, 1, 16)
            )

    def test_create_employee(self):
        employee = Employee.objects.create(
            employee_code="EMP-101",
            full_name="Jane Doe",
            email="jane.doe@example.com"
        )
        assert employee.is_active is True
        assert str(employee) == "EMP-101 (Jane Doe)"

    def test_employee_code_unique(self):
        from django.db import transaction
        Employee.objects.create(
            employee_code="EMP-101",
            full_name="Jane Doe",
            email="jane@example.com"
        )
        with transaction.atomic():
            with pytest.raises(IntegrityError):
                Employee.objects.create(
                    employee_code="EMP-101",
                    full_name="Another Jane",
                    email="other@example.com"
                )

    def test_employee_email_unique(self):
        from django.db import transaction
        Employee.objects.create(
            employee_code="EMP-101",
            full_name="Jane Doe",
            email="jane@example.com"
        )
        with transaction.atomic():
            with pytest.raises(IntegrityError):
                Employee.objects.create(
                    employee_code="EMP-102",
                    full_name="John Smith",
                    email="jane@example.com"
                )

    def test_checkout_and_overdue_notice_constraints(self):
        asset = Asset.objects.create(
            asset_tag="LAP-001",
            name="MacBook Pro",
            category=AssetCategory.LAPTOP,
            purchase_date=date(2025, 1, 1)
        )
        employee = Employee.objects.create(
            employee_code="EMP-102",
            full_name="John Smith",
            email="john@example.com"
        )
        checkout = CheckOut.objects.create(
            asset=asset,
            employee=employee,
            due_at=timezone.now() + timezone.timedelta(days=7)
        )
        assert checkout.returned_at is None

        today = date.today()
        notice1 = OverdueNotice.objects.create(checkout=checkout, notice_date=today)
        assert notice1.id is not None

        # Unique constraint on (checkout, notice_date)
        with pytest.raises(IntegrityError):
            OverdueNotice.objects.create(checkout=checkout, notice_date=today)
