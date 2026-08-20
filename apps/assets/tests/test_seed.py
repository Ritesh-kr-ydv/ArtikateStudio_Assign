import pytest
from django.core.management import call_command
from apps.assets.models import Asset, Employee, CheckOut

@pytest.mark.django_db
def test_seed_demo_data_command():
    # First execution
    call_command('seed_demo_data')
    assert Asset.objects.count() >= 8
    assert Employee.objects.count() >= 4
    assert CheckOut.objects.count() >= 6

    # Re-run execution (idempotency check)
    call_command('seed_demo_data')
    assert Asset.objects.count() == 8
    assert Employee.objects.count() == 4
