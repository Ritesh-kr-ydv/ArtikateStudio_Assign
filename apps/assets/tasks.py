from datetime import date
from django.utils import timezone
from celery import shared_task
from apps.assets.models import CheckOut, OverdueNotice

@shared_task(name='apps.assets.tasks.flag_overdue_checkouts')
def flag_overdue_checkouts():
    now = timezone.now()
    today = date.today()

    open_overdue_checkouts = CheckOut.objects.filter(
        returned_at__isnull=True,
        due_at__lt=now
    )

    created_count = 0
    for checkout in open_overdue_checkouts:
        # Idempotent creation using get_or_create against UniqueConstraint(checkout, notice_date)
        _, created = OverdueNotice.objects.get_or_create(
            checkout=checkout,
            notice_date=today
        )
        if created:
            created_count += 1

    return f"Processed {open_overdue_checkouts.count()} overdue checkouts; created {created_count} new notices for {today}."
