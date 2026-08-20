import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('field_asset_checkout')

# Load configuration from Django settings with namespace 'CELERY'
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks in registered Django apps
app.autodiscover_tasks()

app.conf.beat_schedule = {
    'flag-overdue-checkouts-hourly': {
        'task': 'apps.assets.tasks.flag_overdue_checkouts',
        'schedule': crontab(minute=0),  # Run hourly at top of the hour
    },
}
