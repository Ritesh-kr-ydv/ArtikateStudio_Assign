from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from apps.assets.models import CheckOut
from apps.assets.serializers.report import OverdueReportSerializer

class OverdueReportView(generics.ListAPIView):
    serializer_class = OverdueReportSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        now = timezone.now()
        # Single query using select_related to avoid N+1 queries; sorted most overdue first
        return CheckOut.objects.filter(
            returned_at__isnull=True,
            due_at__lt=now
        ).select_related('asset', 'employee').order_by('due_at')
