from django.utils import timezone
from rest_framework import serializers
from apps.assets.models import CheckOut

class OverdueReportSerializer(serializers.ModelSerializer):
    asset_tag = serializers.CharField(source='asset.asset_tag', read_only=True)
    asset_name = serializers.CharField(source='asset.name', read_only=True)
    employee_code = serializers.CharField(source='employee.employee_code', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    days_overdue = serializers.SerializerMethodField()

    class Meta:
        model = CheckOut
        fields = [
            'id',
            'asset_tag',
            'asset_name',
            'employee_code',
            'employee_name',
            'checked_out_at',
            'due_at',
            'days_overdue',
        ]

    def get_days_overdue(self, obj):
        now = timezone.now()
        if obj.due_at < now:
            delta = now - obj.due_at
            return round(delta.total_seconds() / 86400.0, 2)
        return 0.0
