from django.db import connection
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        db_status = "connected"
        try:
            connection.ensure_connection()
        except Exception as e:
            db_status = f"disconnected: {str(e)}"
            return Response(
                {"status": "error", "database": db_status},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        return Response(
            {"status": "ok", "database": db_status},
            status=status.HTTP_200_OK
        )
