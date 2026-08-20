from rest_framework import serializers
from apps.assets.models import Asset, AssetCategory, AssetStatus

class AssetSerializer(serializers.ModelSerializer):
    current_holder = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = [
            'id',
            'asset_tag',
            'name',
            'category',
            'status',
            'purchase_date',
            'created_at',
            'updated_at',
            'current_holder',
        ]
        read_only_fields = ['id', 'status', 'created_at', 'updated_at', 'current_holder']

    def get_current_holder(self, obj):
        if obj.status != AssetStatus.CHECKED_OUT:
            return None
        active_checkout = obj.checkouts.filter(returned_at__isnull=True).select_related('employee').first()
        if not active_checkout:
            return None
        return {
            'employee_code': active_checkout.employee.employee_code,
            'full_name': active_checkout.employee.full_name,
        }
