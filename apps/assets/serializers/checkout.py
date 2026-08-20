from rest_framework import serializers
from apps.assets.models import CheckOut, Asset, Employee
from apps.assets.serializers.asset import AssetSerializer

class EmployeeSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = ['id', 'employee_code', 'full_name', 'email', 'is_active']

class CheckOutSerializer(serializers.ModelSerializer):
    asset_details = AssetSerializer(source='asset', read_only=True)
    employee_details = EmployeeSimpleSerializer(source='employee', read_only=True)

    class Meta:
        model = CheckOut
        fields = [
            'id',
            'asset',
            'asset_details',
            'employee',
            'employee_details',
            'checked_out_at',
            'due_at',
            'returned_at',
            'condition_note',
        ]
        read_only_fields = ['id', 'checked_out_at', 'returned_at']

class CheckOutCreateSerializer(serializers.Serializer):
    asset_tag = serializers.CharField(max_length=32, required=True)
    employee_code = serializers.CharField(max_length=16, required=True)
    due_at = serializers.DateTimeField(required=True)

class CheckOutReturnSerializer(serializers.Serializer):
    condition_note = serializers.CharField(required=False, allow_blank=True, default='')
    needs_maintenance = serializers.BooleanField(required=False, default=False)
