import os
import requests
from django.core.management.base import BaseCommand, CommandError
from events.models import Event


class Command(BaseCommand):
    help = "Tạo phòng cho sự kiện đã hủy bằng token OAuth của đơn vị tổ chức"

    def add_arguments(self, parser):
        parser.add_argument("slug")
        parser.add_argument("provider", choices=["zoom", "meet"])

    def handle(self, slug, provider, **options):
        event = Event.objects.get(slug=slug, status="cancel", deleted=False)
        zoom = provider == "zoom"
        key = "ZOOM_TOKEN" if zoom else "GOOGLE_TOKEN"
        if not os.getenv(key):
            raise CommandError("Thiếu " + key)
        if zoom:
            url = "https://api.zoom.us/v2/users/me/meetings"
            payload = dict(
                topic=event.title,
                type=2,
                start_time=event.start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                duration=max(1, int((event.end - event.start).total_seconds() / 60)),
            )
        else:
            url = "https://meet.googleapis.com/v2/spaces"
            payload = {}
        response = requests.post(
            url,
            json=payload,
            headers={"Authorization": "Bearer " + os.environ[key]},
            timeout=20,
            allow_redirects=False,
        )
        if not 200 <= response.status_code < 300:
            raise CommandError(f"API HTTP {response.status_code}")
        event.meeting_code = ""
        event.meeting_password = ""
        event.show_password = False
        event.meeting = response.json()["join_url" if zoom else "meetingUri"]
        event.platform = "Zoom" if zoom else "Google Meet"
        event.full_clean()
        event.save()
