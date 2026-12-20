from uuid import uuid4
from urllib.parse import urlencode, urlsplit
import qrcode
from django.conf import settings
from django.core.cache import cache
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from .models import Brand, Event, Guest


def throttle(get_response):
    def process(r):
        if r.method == "POST" or r.path.endswith(("/join", "/qr")):
            key = "rate:" + str(
                r.META.get("REMOTE_ADDR")
                if settings.DEBUG
                else r.META.get("HTTP_X_REAL_IP", r.META.get("REMOTE_ADDR"))
            )
            cache.add(key, 0, 60)
            if cache.incr(key) > 30:
                return HttpResponse("Thử lại sau một phút", status=429)
        return get_response(r)

    return process


def record(r, e, click=False):
    agent = r.headers.get("User-Agent", "").lower()
    device = (
        "Tablet"
        if "ipad" in agent or "tablet" in agent
        else "Mobile"
        if "mobile" in agent or "android" in agent
        else "Desktop"
    )
    visitor = r.session.setdefault("visitor", uuid4().hex)
    key = "source" + str(e.pk)
    if not click:
        try:
            ref = urlsplit(r.headers.get("Referer", "")).hostname
        except ValueError:
            ref = None
        r.session[key] = (r.GET.get("utm_source") or ref or "Trực tiếp")[:80]
    e.hits.create(
        visitor=visitor,
        click=click,
        device=device,
        source=r.session.get(key, "Trực tiếp"),
    )


def ics_text(s):
    return (
        s.replace(chr(92), chr(92) * 2)
        .replace(",", "\\,")
        .replace(";", "\\;")
        .replace("\r", "")
        .replace("\n", "\\n")
    )


def page(r, slug=None, action=None):
    now = timezone.now()
    public = Event.objects.filter(deleted=False).exclude(status="draft")
    preview = action == "preview"
    if not slug:
        active = public.filter(status="public", end__gt=now).order_by("start")
        e = active.first() or public.first()
        if not e:
            return render(r, "empty.html")
    elif preview and r.user.is_staff:
        e = get_object_or_404(Event, slug=slug)
        if not (r.user.is_superuser or e.owner == r.user):
            raise Http404
    else:
        e = get_object_or_404(public, slug=slug)
    base = e.get_absolute_url()
    url = r.build_absolute_uri(base) if settings.DEBUG else settings.PUBLIC_URL + base
    if action == "join":
        if e.status != "public" or not e.opens <= now < e.end or not e.meeting:
            return HttpResponse("Phòng chưa mở hoặc đã đóng", status=403)
        record(r, e, True)
        response = redirect(e.meeting)
        add_never_cache_headers(response)
        return response
    if action == "qr":
        response = HttpResponse(content_type="image/png")
        response["Content-Disposition"] = "attachment; filename=" + slug + ".png"
        qrcode.make(url + "?utm_source=QR").save(response, "PNG")
        return response
    if action == "register" and r.method == "POST":
        if not e.registration or e.status != "public" or now >= e.end:
            return HttpResponse(status=403)
        email = r.POST.get("email", "").strip().lower()
        name = r.POST.get("name", "").strip()
        try:
            validate_email(email)
        except ValidationError:
            return HttpResponse("Email chưa hợp lệ", status=400)
        if not 0 < len(name) <= 100 or len(email) > 254:
            return HttpResponse(status=400)
        Guest.objects.get_or_create(event=e, email=email, defaults={"name": name})
        return redirect(base + "?registered=1")
    fmt = "%Y%m%dT%H%M%SZ"
    start, end = e.start.strftime(fmt), e.end.strftime(fmt)
    if action == "calendar.ics":
        content = "\r\n".join(
            [
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//EI GROUP//Events//VI",
                "BEGIN:VEVENT",
                f"UID:{slug}@mt.eigroup.io",
                "DTSTAMP:" + now.strftime(fmt),
                "DTSTART:" + start,
                "DTEND:" + end,
                "SUMMARY:" + ics_text(e.title),
                "URL:" + url,
                "DESCRIPTION:" + url,
                "END:VEVENT",
                "END:VCALENDAR",
                "",
            ]
        )
        return HttpResponse(
            content,
            content_type="text/calendar; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=event.ics"},
        )
    if action not in (None, "preview") or preview and not r.user.is_staff:
        raise Http404
    if not preview:
        record(r, e)
    calendar = "https://calendar.google.com/calendar/render?" + urlencode(
        dict(action="TEMPLATE", text=e.title, dates=start + "/" + end, details=url)
    )
    art = e.social or e.banner
    image = r.build_absolute_uri(art.url if art else "/static/berlin.svg")
    brand = Brand.objects.first()
    response = render(
        r,
        "page.html",
        dict(
            e=e,
            brand=brand,
            now=now,
            url=url,
            base=base,
            preview=preview,
            calendar=calendar,
            image=image,
        ),
    )
    add_never_cache_headers(response)
    return response
