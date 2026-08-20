from django.db import transaction
from django.utils import timezone
from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from apps.assets.models import Asset, Employee, CheckOut, AssetStatus
from apps.assets.serializers.checkout import (
    CheckOutSerializer,
    CheckOutCreateSerializer,
    CheckOutReturnSerializer
)

class CheckOutCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = CheckOutCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        asset_tag = serializer.validated_data['asset_tag']
        employee_code = serializer.validated_data['employee_code']
        due_at = serializer.validated_data['due_at']

        # Rule 4: due_at must be in the future and no more than 30 days ahead
        now = timezone.now()
        if due_at <= now or due_at > now + timezone.timedelta(days=30):
            return Response(
                {"error": "due_at must be in the future and no more than 30 days ahead of current time"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Rule 8: Unknown asset_tag or employee_code -> 404
        try:
            employee = Employee.objects.get(employee_code=employee_code)
        except Employee.DoesNotExist:
            return Response(
                {"error": f"Employee with code '{employee_code}' not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            asset_exists = Asset.objects.filter(asset_tag=asset_tag).exists()
            if not asset_exists:
                return Response(
                    {"error": f"Asset with tag '{asset_tag}' not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
        except Asset.DoesNotExist:
            return Response(
                {"error": f"Asset with tag '{asset_tag}' not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Rule 2: Inactive employee -> 400 Bad Request
        if not employee.is_active:
            return Response(
                {"error": f"Employee '{employee_code}' is inactive"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Rules 1, 3, 5, 7: Concurrency lock, Atomic transaction, Status check, 3-open limit
        try:
            with transaction.atomic():
                # Rule 7: Use select_for_update() at DB level inside atomic transaction
                asset = Asset.objects.select_for_update().get(asset_tag=asset_tag)

                # Rule 1: Status must be AVAILABLE
                if asset.status != AssetStatus.AVAILABLE:
                    return Response(
                        {"error": f"Asset '{asset_tag}' is not AVAILABLE (current status: {asset.status})"},
                        status=status.HTTP_409_CONFLICT
                    )

                # Rule 3: Employee open checkouts limit (<= 3)
                open_checkouts_count = CheckOut.objects.filter(
                    employee=employee,
                    returned_at__isnull=True
                ).count()
                if open_checkouts_count >= 3:
                    return Response(
                        {"error": f"Employee '{employee_code}' already holds 3 open check-outs"},
                        status=status.HTTP_409_CONFLICT
                    )

                # Create checkout and update asset status atomically
                checkout = CheckOut.objects.create(
                    asset=asset,
                    employee=employee,
                    due_at=due_at
                )
                asset.status = AssetStatus.CHECKED_OUT
                asset.save(update_fields=['status', 'updated_at'])

            out_serializer = CheckOutSerializer(checkout)
            return Response(out_serializer.data, status=status.HTTP_201_CREATED)

        except (Asset.DoesNotExist, Employee.DoesNotExist):
            return Response(
                {"error": "Asset or Employee not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            from django.db import DatabaseError
            if isinstance(e, DatabaseError):
                return Response(
                    {"error": "Concurrent checkout conflict: asset locked by another transaction"},
                    status=status.HTTP_409_CONFLICT
                )
            raise e

class CheckOutReturnView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        serializer = CheckOutReturnSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        condition_note = serializer.validated_data.get('condition_note', '')
        needs_maintenance = serializer.validated_data.get('needs_maintenance', False)

        with transaction.atomic():
            checkout = CheckOut.objects.select_for_update().select_related('asset').filter(pk=pk).first()
            if not checkout:
                return Response(
                    {"error": f"CheckOut with ID {pk} not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Rule 6: Returning an already-returned checkout -> 409 Conflict
            if checkout.returned_at is not None:
                return Response(
                    {"error": "CheckOut has already been returned"},
                    status=status.HTTP_409_CONFLICT
                )

            now = timezone.now()
            checkout.returned_at = now
            if condition_note:
                checkout.condition_note = condition_note
            checkout.save()

            asset = checkout.asset
            if needs_maintenance:
                asset.status = AssetStatus.MAINTENANCE
            else:
                asset.status = AssetStatus.AVAILABLE
            asset.save(update_fields=['status', 'updated_at'])

        out_serializer = CheckOutSerializer(checkout)
        return Response(out_serializer.data, status=status.HTTP_200_OK)
