from rest_framework import serializers

class EmployeeSummarySerializer(serializers.Serializer):
    employee_code = serializers.CharField()
    full_name = serializers.CharField()
    total_checkouts = serializers.IntegerField()
    currently_held = serializers.IntegerField()
    currently_overdue = serializers.IntegerField()
    mean_hold_duration_days = serializers.FloatField()
