from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.authtoken.models import Token
from apps.assets.models import Asset, Employee, CheckOut, AssetCategory, AssetStatus

class Command(BaseCommand):
    help = 'Seeds database with initial demo assets, employees, checkouts, and admin token.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting demo data seed process...'))

        # 1. Create Superuser & Auth Token for easy API testing
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@artikate.com',
                'is_staff': True,
                'is_superuser': True
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write('Created superuser "admin" with password "admin123"')

        token, _ = Token.objects.get_or_create(user=admin_user)
        self.stdout.write(self.style.SUCCESS(f'Admin Auth Token: {token.key}'))

        # 2. Seed Employees (4 total: 3 active, 1 inactive)
        employees_data = [
            {"employee_code": "EMP-001", "full_name": "Alice Johnson", "email": "alice@field.com", "is_active": True},
            {"employee_code": "EMP-002", "full_name": "Bob Smith", "email": "bob@field.com", "is_active": True},
            {"employee_code": "EMP-003", "full_name": "Charlie Brown", "email": "charlie@field.com", "is_active": True},
            {"employee_code": "EMP-004", "full_name": "Diana Prince (Inactive)", "email": "diana@field.com", "is_active": False},
        ]
        employees = {}
        for emp_info in employees_data:
            emp, _ = Employee.objects.get_or_create(
                employee_code=emp_info["employee_code"],
                defaults=emp_info
            )
            employees[emp.employee_code] = emp
        self.stdout.write(f'Seeded {len(employees)} employees.')

        # 3. Seed Assets (8 total across all 4 categories)
        assets_data = [
            {"asset_tag": "CAM-001", "name": "Sony FX6 Cinema Camera", "category": AssetCategory.CAMERA, "purchase_date": date(2024, 3, 10), "status": AssetStatus.AVAILABLE},
            {"asset_tag": "CAM-002", "name": "RED Komodo 6K Camera", "category": AssetCategory.CAMERA, "purchase_date": date(2024, 5, 20), "status": AssetStatus.CHECKED_OUT},
            {"asset_tag": "LAP-001", "name": "MacBook Pro M3 Max 16-inch", "category": AssetCategory.LAPTOP, "purchase_date": date(2024, 1, 15), "status": AssetStatus.CHECKED_OUT},
            {"asset_tag": "LAP-002", "name": "Dell Precision 7780 Workstation", "category": AssetCategory.LAPTOP, "purchase_date": date(2024, 2, 1), "status": AssetStatus.AVAILABLE},
            {"asset_tag": "SEN-001", "name": "Velodyne LiDaR Field Sensor", "category": AssetCategory.SENSOR, "purchase_date": date(2023, 11, 5), "status": AssetStatus.CHECKED_OUT},
            {"asset_tag": "SEN-002", "name": "FLIR Thermal Infrared Camera", "category": AssetCategory.SENSOR, "purchase_date": date(2023, 12, 12), "status": AssetStatus.MAINTENANCE},
            {"asset_tag": "VEH-001", "name": "Toyota Hilux Field Rig 4x4", "category": AssetCategory.VEHICLE, "purchase_date": date(2022, 8, 30), "status": AssetStatus.CHECKED_OUT},
            {"asset_tag": "VEH-002", "name": "DJI Matrice 350 RTK Drone Vehicle", "category": AssetCategory.VEHICLE, "purchase_date": date(2024, 4, 18), "status": AssetStatus.AVAILABLE},
        ]
        assets = {}
        for ast_info in assets_data:
            ast, _ = Asset.objects.get_or_create(
                asset_tag=ast_info["asset_tag"],
                defaults=ast_info
            )
            assets[ast.asset_tag] = ast
        self.stdout.write(f'Seeded {len(assets)} assets.')

        # 4. Seed CheckOuts (5 total: 2 currently overdue, 2 returned on time, 1 returned late)
        now = timezone.now()

        # CheckOut 1: Currently Overdue #1 (CAM-002 to EMP-001, due 5 days ago)
        co1, c1 = CheckOut.objects.get_or_create(
            asset=assets["CAM-002"],
            employee=employees["EMP-001"],
            returned_at=None,
            defaults={
                "checked_out_at": now - timezone.timedelta(days=12),
                "due_at": now - timezone.timedelta(days=5),
                "condition_note": "Field filming assignment"
            }
        )

        # CheckOut 2: Currently Overdue #2 (LAP-001 to EMP-002, due 3 days ago)
        co2, c2 = CheckOut.objects.get_or_create(
            asset=assets["LAP-001"],
            employee=employees["EMP-002"],
            returned_at=None,
            defaults={
                "checked_out_at": now - timezone.timedelta(days=10),
                "due_at": now - timezone.timedelta(days=3),
                "condition_note": "Geospatial data rendering"
            }
        )

        # CheckOut 3: Open Active (SEN-001 to EMP-003, due in 10 days)
        co3, c3 = CheckOut.objects.get_or_create(
            asset=assets["SEN-001"],
            employee=employees["EMP-003"],
            returned_at=None,
            defaults={
                "checked_out_at": now - timezone.timedelta(days=2),
                "due_at": now + timezone.timedelta(days=10),
                "condition_note": "Seismic survey testing"
            }
        )

        # CheckOut 4: Returned On Time #1 (VEH-002 to EMP-001)
        co4_due = now - timezone.timedelta(days=15)
        co4_ret = now - timezone.timedelta(days=17) # Returned 2 days BEFORE due date
        co4, c4 = CheckOut.objects.get_or_create(
            asset=assets["VEH-002"],
            employee=employees["EMP-001"],
            returned_at=co4_ret,
            defaults={
                "due_at": co4_due,
                "condition_note": "Aerial mapping completed cleanly"
            }
        )
        CheckOut.objects.filter(pk=co4.pk).update(checked_out_at=now - timezone.timedelta(days=25))

        # CheckOut 5: Returned On Time #2 (SEN-002 to EMP-002)
        co5_due = now - timezone.timedelta(days=10)
        co5_ret = now - timezone.timedelta(days=10) # Returned exactly on due date
        co5, c5 = CheckOut.objects.get_or_create(
            asset=assets["SEN-002"],
            employee=employees["EMP-002"],
            returned_at=co5_ret,
            defaults={
                "due_at": co5_due,
                "condition_note": "Sensor sent to maintenance afterwards"
            }
        )
        CheckOut.objects.filter(pk=co5.pk).update(checked_out_at=now - timezone.timedelta(days=20))

        # CheckOut 6: Returned Late #1 (VEH-001 to EMP-003)
        co6_due = now - timezone.timedelta(days=8)
        co6_ret = now - timezone.timedelta(days=2) # Returned 6 days AFTER due date (Late)
        co6, c6 = CheckOut.objects.get_or_create(
            asset=assets["VEH-001"],
            employee=employees["EMP-003"],
            returned_at=co6_ret,
            defaults={
                "due_at": co6_due,
                "condition_note": "Vehicle returned late due to severe weather delay"
            }
        )
        CheckOut.objects.filter(pk=co6.pk).update(checked_out_at=now - timezone.timedelta(days=20))

        self.stdout.write(self.style.SUCCESS('Successfully seeded database with assets, employees, checkouts, and admin token!'))
