import pytest
import threading
from datetime import date
from django.utils import timezone
from django.db import connection, transaction
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from apps.assets.models import Asset, Employee, CheckOut, AssetCategory, AssetStatus

@pytest.mark.django_db(transaction=True)
def test_simultaneous_checkout_concurrency():
    user = User.objects.create_user(username='concurrent_user', password='password123')
    asset = Asset.objects.create(
        asset_tag="CONC-100",
        name="High-Demand Drone",
        category=AssetCategory.CAMERA,
        purchase_date=date(2025, 1, 1),
        status=AssetStatus.AVAILABLE
    )
    emp1 = Employee.objects.create(
        employee_code="EMP-C1",
        full_name="Worker One",
        email="w1@example.com"
    )
    emp2 = Employee.objects.create(
        employee_code="EMP-C2",
        full_name="Worker Two",
        email="w2@example.com"
    )

    results = []

    def make_checkout_request(employee_code):
        # Close old DB connections for separate threads
        connection.close()

        client = APIClient()
        client.force_authenticate(user=user)
        due_at = (timezone.now() + timezone.timedelta(days=5)).isoformat()
        res = client.post(
            '/api/v1/checkouts/',
            {
                "asset_tag": "CONC-100",
                "employee_code": employee_code,
                "due_at": due_at
            },
            format='json'
        )
        results.append(res.status_code)

    thread1 = threading.Thread(target=make_checkout_request, args=("EMP-C1",))
    thread2 = threading.Thread(target=make_checkout_request, args=("EMP-C2",))

    thread1.start()
    thread2.start()

    thread1.join()
    thread2.join()

    # Exactly one request must succeed (201) and the other must fail with conflict (409)
    assert 201 in results
    assert 409 in results
    assert len(results) == 2

    # Exactly one checkout record created
    assert CheckOut.objects.filter(asset=asset).count() == 1

    asset.refresh_from_db()
    assert asset.status == AssetStatus.CHECKED_OUT
