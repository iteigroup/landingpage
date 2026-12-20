from datetime import timedelta
import os
import requests
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from events.models import Guest


class Command(BaseCommand):
    def handle(self, **options):
        now = timezone.now()
        crm = os.getenv("CRM_URL")
        if crm and not crm.startswith("https://"):
            raise CommandError("CRM_URL cần HTTPS")
        errors = 0
        for g in Guest.objects.select_related("event").filter(
            event__status="public", event__deleted=False
        ):
            e = g.event
            try:
                if crm and not g.synced:
                    res = requests.post(
                        crm,
                        json=dict(event=e.slug, email=g.email, name=g.name),
                        headers={
                            "Authorization": "Bearer " + os.environ["CRM_TOKEN"],
                            "Idempotency-Key": str(g.pk),
                        },
                        timeout=10,
                        allow_redirects=False,
                    )
                    if not 200 <= res.status_code < 300:
                        raise ValueError()
                    g.synced = True
                    g.save(update_fields=["synced"])
            except (requests.RequestException, ValueError, KeyError):
                self.stderr.write(f"CRM lỗi #{g.pk}")
                errors += 1
            if (
                settings.EMAIL_HOST
                and not g.reminded
                and now < e.start <= now + timedelta(minutes=30)
            ):
                try:
                    time = timezone.localtime(e.start).strftime("%H:%M %d/%m/%Y")
                    if send_mail(
                        e.title,
                        f"Sự kiện bắt đầu lúc {time} (GMT+7). Tham gia tại {settings.PUBLIC_URL}/{e.slug}",
                        None,
                        [g.email],
                    ):
                        g.reminded = True
                        g.save(update_fields=["reminded"])
                except (OSError, ValueError):
                    self.stderr.write(f"Email lỗi #{g.pk}")
                    errors += 1
        if errors:
            raise CommandError(f"{errors} lỗi")
