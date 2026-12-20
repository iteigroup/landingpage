from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count
from django.db.models.functions import TruncHour
from django.urls import path
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.utils.text import slugify
from .models import Event, Brand, Guest

admin.site.site_header = "EI GROUP · Quản lý sự kiện"
admin.site.site_title = "EI GROUP"
admin.site.index_title = "Tổng quan"


@admin.register(Brand)
class Branding(admin.ModelAdmin):
    def has_add_permission(self, r):
        return r.user.is_superuser and not Brand.objects.exists()


class Owned(admin.ModelAdmin):
    def get_queryset(self, r):
        qs = super().get_queryset(r)
        return qs if r.user.is_superuser else qs.filter(**{self.owner_field: r.user})


@admin.register(Guest)
class Guests(Owned):
    owner_field = "event__owner"
    list_display = ("name", "email", "event", "reminded", "synced")
    search_fields = ("name", "email", "event__title")

    def has_change_permission(self, r, obj=None):
        return False

    def has_add_permission(self, r):
        return False


@admin.register(Event)
class Events(Owned):
    exclude = ("early",)  # Preserve legacy values without enforcing an opening window.
    owner_field = "owner"
    list_display = ("title", "start", "platform", "phase_label", "actions_row")
    list_filter = ("status", "deleted", "platform")
    search_fields = ("title", "slug")
    actions = ("copy_event", "publish", "hide", "cancel", "trash", "restore")

    class Media:
        js = ("slug.js", "meeting.js")

    def has_delete_permission(self, r, obj=None):
        return False

    def save_model(self, r, obj, form, change):
        if not change:
            obj.owner = r.user
        super().save_model(r, obj, form, change)

    @admin.display(description="Trạng thái")
    def phase_label(self, e):
        return e.phase

    @admin.display(description="Công cụ")
    def actions_row(self, e):
        return format_html(
            '<a href="/{}/preview">Xem trước</a> · <a href="{}/stats/">Thống kê</a>',
            e.slug,
            e.pk,
        )

    def get_urls(self):
        wrap = self.admin_site.admin_view
        return [
            path("slug/", wrap(self.check_slug)),
            path("<int:pk>/stats/", wrap(self.stats)),
        ] + super().get_urls()

    def check_slug(self, r):
        value = slugify(r.GET.get("v", "").lower().replace("đ", "d"))[:100].strip("-")
        return JsonResponse(
            dict(
                value=value,
                taken=value in ("admin", "login", "static", "media", "api", "preview")
                or Event.objects.filter(slug=value).exists(),
            )
        )

    def stats(self, r, pk):
        e = get_object_or_404(self.get_queryset(r), pk=pk)
        hits = e.hits.filter(click=False)
        unique = hits.values("visitor").distinct()
        clicked = e.hits.filter(click=True)
        converted = (
            clicked.filter(visitor__in=unique).values("visitor").distinct().count()
        )
        groups = {
            name: hits.values(field).annotate(n=Count("id")).order_by("-n")
            for name, field in [("Thiết bị", "device"), ("Nguồn", "source")]
        }
        hours = (
            hits.annotate(hour=TruncHour("time"))
            .values("hour")
            .annotate(n=Count("id"))
            .order_by("-hour")[:48]
        )
        return render(
            r,
            "admin/stats.html",
            {
                **self.admin_site.each_context(r),
                "title": e.title,
                "e": e,
                "groups": groups,
                "hours": hours,
                "views": hits.count(),
                "visitors": unique.count(),
                "clicks": clicked.count(),
                "ratio": round(100 * converted / max(1, unique.count()), 1),
            },
        )

    @admin.action(description="Nhân bản thành bản nháp", permissions=["add"])
    def copy_event(self, r, qs):
        from uuid import uuid4

        for e in qs:
            e.pk = None
            e.owner = r.user
            e.slug = e.slug[:90] + "-" + uuid4().hex[:8]
            e.status = "draft"
            e.deleted = False
            e.save()

    @admin.action(description="Xuất bản", permissions=["change"])
    def publish(self, r, qs):
        qs.exclude(meeting="").exclude(banner="").update(status="public")

    @admin.action(description="Tạm ẩn", permissions=["change"])
    def hide(self, r, qs):
        qs.update(status="draft")

    @admin.action(description="Hủy sự kiện", permissions=["change"])
    def cancel(self, r, qs):
        qs.update(status="cancel")

    @admin.action(description="Chuyển vào thùng rác", permissions=["change"])
    def trash(self, r, qs):
        qs.update(deleted=True)

    @admin.action(description="Khôi phục thành bản nháp", permissions=["change"])
    def restore(self, r, qs):
        qs.update(deleted=False, status="draft")
