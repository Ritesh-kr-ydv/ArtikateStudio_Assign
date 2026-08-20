import pytest
from rest_framework.test import APIClient
from rest_framework import status

@pytest.mark.django_db
def test_health_check_unauthenticated():
    client = APIClient()
    response = client.get('/api/v1/health/')
    assert response.status_code == status.HTTP_200_OK
    assert response.data['status'] == 'ok'
    assert response.data['database'] == 'connected'
