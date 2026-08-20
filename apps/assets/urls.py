from django.urls import path
from apps.assets.views.health import HealthCheckView
from apps.assets.views.asset import AssetListCreateView, AssetDetailView
from apps.assets.views.checkout import CheckOutCreateView, CheckOutReturnView

app_name = 'assets'

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('assets/', AssetListCreateView.as_view(), name='asset-list-create'),
    path('assets/<int:pk>/', AssetDetailView.as_view(), name='asset-detail'),
    path('checkouts/', CheckOutCreateView.as_view(), name='checkout-create'),
    path('checkouts/<int:pk>/return/', CheckOutReturnView.as_view(), name='checkout-return'),
]
