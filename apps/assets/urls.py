from django.urls import path
from apps.assets.views.health import HealthCheckView

app_name = 'assets'

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
]
