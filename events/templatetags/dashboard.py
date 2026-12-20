from django import template
from django.utils.timezone import now
from events.models import Event

register = template.Library()


@register.simple_tag
def counts(user):
    qs = Event.objects.filter(deleted=False)
    if not user.is_superuser:
        qs = qs.filter(owner=user)
    live = qs.filter(status="public", end__gt=now())
    return {
        "Tổng sự kiện": qs.count(),
        "Sắp diễn ra": live.filter(start__gt=now()).count(),
        "Đang diễn ra": live.filter(start__lte=now()).count(),
    }
