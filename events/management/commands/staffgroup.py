from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission


class Command(BaseCommand):
    def handle(self, **options):
        group, _ = Group.objects.get_or_create(name="Nhân viên sự kiện")
        group.permissions.set(
            Permission.objects.filter(
                content_type__app_label="events",
                codename__in=["view_event", "change_event", "add_event", "view_guest"],
            )
        )
