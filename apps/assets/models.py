from django.db import models
from django.utils.translation import gettext_lazy as _

class AssetCategory(models.TextChoices):
    CAMERA = 'CAMERA', _('Camera')
    LAPTOP = 'LAPTOP', _('Laptop')
    SENSOR = 'SENSOR', _('Sensor')
    VEHICLE = 'VEHICLE', _('Vehicle')

class AssetStatus(models.TextChoices):
    AVAILABLE = 'AVAILABLE', _('Available')
    CHECKED_OUT = 'CHECKED_OUT', _('Checked Out')
    MAINTENANCE = 'MAINTENANCE', _('Maintenance')

class Asset(models.Model):
    asset_tag = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=32, choices=AssetCategory.choices)
    status = models.CharField(
        max_length=32,
        choices=AssetStatus.choices,
        default=AssetStatus.AVAILABLE
    )
    purchase_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"

class Employee(models.Model):
    employee_code = models.CharField(max_length=16, unique=True, db_index=True)
    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['employee_code']

    def __str__(self):
        return f"{self.employee_code} ({self.full_name})"

class CheckOut(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name='checkouts')
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='checkouts')
    checked_out_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField()
    returned_at = models.DateTimeField(null=True, blank=True)
    condition_note = models.TextField(blank=True)

    class Meta:
        ordering = ['-checked_out_at']

    def __str__(self):
        return f"CheckOut #{self.id}: Asset {self.asset.asset_tag} to {self.employee.employee_code}"

class OverdueNotice(models.Model):
    checkout = models.ForeignKey(CheckOut, on_delete=models.CASCADE, related_name='notices')
    notice_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-notice_date']
        constraints = [
            models.UniqueConstraint(
                fields=['checkout', 'notice_date'],
                name='unique_notice_per_checkout_per_day'
            )
        ]

    def __str__(self):
        return f"OverdueNotice for CheckOut #{self.checkout_id} on {self.notice_date}"
