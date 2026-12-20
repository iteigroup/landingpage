from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from events.models import Event


class Command(BaseCommand):
    def handle(self, **options):
        if not settings.DEBUG:
            raise CommandError("Chỉ dùng để phát triển")
        user, _ = User.objects.get_or_create(username="demo-owner")
        start = timezone.localtime().replace(
            hour=19, minute=30, second=0, microsecond=0
        ) + timedelta(days=7)
        Event.objects.get_or_create(
            slug="du-hoc-duc",
            defaults=dict(
                owner=user,
                title="Hội thảo du học Đức 2027",
                subtitle="Chinh phục tương lai cùng EI GROUP",
                start=start,
                end=start + timedelta(hours=2),
                status="public",
                platform="Zoom",
            ),
        )
