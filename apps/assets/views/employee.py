from django.db.models import Count, Avg, F, Q, ExpressionWrapper, DurationField
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from apps.assets.models import Employee, CheckOut
from apps.assets.serializers.employee import EmployeeSummarySerializer

class EmployeeSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, employee_code, *args, **kwargs):
        try:
            employee = Employee.objects.get(employee_code=employee_code)
        except Employee.DoesNotExist:
            return Response(
                {"error": f"Employee with code '{employee_code}' not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        now = timezone.now()

        # Expression for hold duration on returned checkouts
        hold_duration_expr = ExpressionWrapper(
            F('returned_at') - F('checked_out_at'),
            output_field=DurationField()
        )

        # Single ORM aggregation query - no Python loops
        stats = CheckOut.objects.filter(employee=employee).aggregate(
            total_checkouts=Count('id'),
            currently_held=Count('id', filter=Q(returned_at__isnull=True)),
            currently_overdue=Count('id', filter=Q(returned_at__isnull=True, due_at__lt=now)),
            mean_hold_duration=Avg(hold_duration_expr, filter=Q(returned_at__isnull=False))
        )

        mean_duration = stats['mean_hold_duration']
        mean_days = 0.0
        if mean_duration is not None:
            mean_days = round(mean_duration.total_seconds() / 86400.0, 2)

        data = {
            'employee_code': employee.employee_code,
            'full_name': employee.full_name,
            'total_checkouts': stats['total_checkouts'] or 0,
            'currently_held': stats['currently_held'] or 0,
            'currently_overdue': stats['currently_overdue'] or 0,
            'mean_hold_duration_days': mean_days,
        }

        serializer = EmployeeSummarySerializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)
