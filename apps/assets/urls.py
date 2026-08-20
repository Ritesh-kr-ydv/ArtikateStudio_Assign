from django.urls import path
from apps.assets.views.health import HealthCheckView
from apps.assets.views.asset import AssetListCreateView, AssetDetailView
from apps.assets.views.checkout import CheckOutCreateView, CheckOutReturnView
from apps.assets.views.employee import EmployeeSummaryView
from apps.assets.views.report import OverdueReportView

app_name = 'assets'

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('assets/', AssetListCreateView.as_view(), name='asset-list-create'),
    path('assets/<int:pk>/', AssetDetailView.as_view(), name='asset-detail'),
    path('checkouts/', CheckOutCreateView.as_view(), name='checkout-create'),
    path('checkouts/<int:pk>/return/', CheckOutReturnView.as_view(), name='checkout-return'),
    path('employees/<str:employee_code>/summary/', EmployeeSummaryView.as_view(), name='employee-summary'),
    path('reports/overdue/', OverdueReportView.as_view(), name='overdue-report'),
]
