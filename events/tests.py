from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from PIL import Image
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from django.core import mail
from .models import Event, Guest


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class Workflow(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(username="owner")
        self.now = timezone.now()
        buf = BytesIO()
        Image.new("RGB", (30, 20)).save(buf, "PNG")
        self.e = Event.objects.create(
            title="Hội thảo",
            slug="duc",
            platform="Zoom",
            meeting="https://us02web.zoom.us/j/123456",
            banner=SimpleUploadedFile("test.png", buf.getvalue()),
            start=self.now + timedelta(hours=1),
            end=self.now + timedelta(hours=2),
            status="public",
            owner=self.user,
        )

    def test_public(self):
        for path in ["/", "/duc"]:
            response = self.client.get(path)
            self.assertContains(response, "Hội thảo")
            self.assertNotContains(response, self.e.meeting)
            self.assertContains(response, 'href="/duc/join"')
        self.assertContains(self.client.get("/duc/calendar.ics"), "BEGIN:VEVENT")
        self.assertEqual(self.client.get("/duc/qr")["Content-Type"], "image/png")

    def test_boundaries(self):
        for moment, status in [
            (self.now, 302),
            (self.e.start, 302),
            (self.e.end, 403),
        ]:
            with patch("events.views.timezone.now", return_value=moment):
                response = self.client.get("/duc/join")
                self.assertEqual(response.status_code, status)
                if status == 302:
                    self.assertEqual(response.url, self.e.meeting)
        self.assertEqual(self.e.hits.filter(click=True).count(), 2)

    def test_cancel_deleted(self):
        for status, deleted, expected in [
            ("cancel", False, 200),
            ("public", True, 404),
        ]:
            Event.objects.update(status=status, deleted=deleted)
            self.assertEqual(self.client.get("/duc").status_code, expected)
            self.assertIn(self.client.get("/duc/join").status_code, [403, 404])

    def test_links(self):
        self.e.full_clean()
        self.e.meeting = "http://zoom.us/j/12"
        with self.assertRaises(ValidationError):
            self.e.full_clean()
        self.e.platform = "Google Meet"
        self.e.meeting = "https://meet.google.com/abc-defg-hij"
        self.e.full_clean()
        self.e.slug = "admin"
        with self.assertRaises(ValidationError):
            self.e.full_clean()

    def test_admin(self):
        self.client.force_login(self.user)
        for path in [
            "/admin/",
            "/admin/events/event/",
            "/admin/events/event/add/",
            f"/admin/events/event/{self.e.pk}/stats/",
            "/duc/preview",
        ]:
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(
            self.client.get("/admin/events/event/slug/", {"v": "Du học Đức"}).json()[
                "value"
            ],
            "du-hoc-duc",
        )

    def test_staff(self):
        call_command("staffgroup")
        staff = User.objects.create(username="staff", is_staff=True)
        staff.groups.add(
            *self.user.groups.model.objects.filter(name="Nhân viên sự kiện")
        )
        self.client.force_login(staff)
        self.assertNotContains(self.client.get("/admin/events/event/"), "Hội thảo")
        self.assertEqual(self.client.get("/duc/preview").status_code, 404)
        self.assertEqual(
            self.client.get(f"/admin/events/event/{self.e.pk}/stats/").status_code, 404
        )

    @override_settings(EMAIL_HOST="localhost")
    def test_registration(self):
        for _ in range(2):
            self.assertEqual(
                self.client.post(
                    "/duc/register", {"name": "An", "email": "an@example.org"}
                ).status_code,
                302,
            )
        self.assertEqual(Guest.objects.count(), 1)
        Event.objects.update(start=self.now + timedelta(minutes=20))
        call_command("notify")
        call_command("notify")
        self.assertEqual(len(mail.outbox), 1)

    def test_upload(self):
        f = BytesIO()
        Image.new("RGB", (400, 200)).save(f, "PNG")
        self.e.banner = SimpleUploadedFile(
            "image.png", f.getvalue(), content_type="image/png"
        )
        self.e.full_clean()
        self.e.save()
        self.assertTrue(self.e.banner.name.endswith(".webp"))

    def test_publish_from_admin(self):
        self.client.force_login(self.user)
        buf=BytesIO()
        Image.new("RGB",(400,200)).save(buf,"PNG")
        response=self.client.post("/admin/events/event/add/",{
            "title":"Chào mừng","slug":"chao-mung",
            "banner":SimpleUploadedFile("demo.png",buf.getvalue(),content_type="image/png"),
            "start_0":"2030-02-01","start_1":"09:00:00",
            "end_0":"2030-02-01","end_1":"10:00:00",
            "early":"15","platform":"Google Meet","meeting":"https://hop.eigroup.io","status":"public","_save":"Save",
        })
        if response.status_code==200:self.fail(response.context["adminform"].form.errors.as_text())
        self.assertEqual(response.status_code,302)
        self.client.logout()
        self.assertContains(self.client.get("/chao-mung"),"Chào mừng")

    @patch("events.management.commands.meeting.requests.post")
    @patch.dict("os.environ",{"ZOOM_TOKEN":"mock","GOOGLE_TOKEN":"mock"})
    def test_provider_mapping(self,post):
        self.e.status="cancel"
        self.e.save()
        post.return_value.status_code=201
        for provider,key,url in [("zoom","join_url","https://zoom.us/j/456"),("meet","meetingUri","https://meet.google.com/aaa-bbbb-ccc")]:
            post.return_value.json.return_value={key:url}
            call_command("meeting",self.e.slug,provider)
            self.e.refresh_from_db()
            self.assertEqual(self.e.meeting,url)

    def test_custom_meeting_domain(self):
        for platform, link in [
            ("Zoom", "https://hop.eigroup.io"),
            ("Google Meet", "https://events.example.org/room?event=42"),
        ]:
            with self.subTest(platform=platform):
                self.e.platform = platform
                self.e.meeting = link
                self.e.full_clean()
                self.e.save()
                with patch("events.views.timezone.now", return_value=self.e.start):
                    self.assertRedirects(self.client.get("/duc/join"), link, fetch_redirect_response=False)

    def test_preview_link_before_start(self):
        self.client.force_login(self.user)
        response = self.client.get("/duc/preview")
        self.assertContains(response, f'href="{self.e.meeting}"')
        self.e.status = "cancel"
        self.e.save()
        self.assertNotContains(self.client.get("/duc/preview"), 'id="join"')
        self.client.logout()
        self.assertEqual(self.client.get("/duc/preview").status_code, 404)
        self.assertEqual(self.client.get("/duc/join").status_code, 403)

    def test_join_guide(self):
        for platform, link, code in [
            ("Zoom", "https://us02web.zoom.us/j/12345678901?pwd=privateToken", "12345678901"),
            ("Google Meet", "https://meet.google.com/abc-defg-hij?authuser=1", "abc-defg-hij"),
        ]:
            self.e.platform = platform
            self.e.meeting = link
            self.e.save()
            response = self.client.get("/duc")
            self.assertContains(response, f'readonly value="{code}"')
            self.assertNotContains(response, "privateToken")
            self.assertContains(response, "Sao chép mã")
            self.assertContains(response, '<section class="guide"')
            self.assertNotContains(response, "<details")

    def test_custom_code(self):
        self.e.meeting = "https://custom.example.org/j/123456789"
        self.e.save()
        self.assertContains(self.client.get("/duc"), "Nếu chưa có mã")
        self.e.meeting_code = "0123456789"
        self.e.save()
        self.assertContains(self.client.get("/duc"), 'readonly value="0123456789"')
        self.e.status = "cancel"
        self.e.save()
        self.assertNotContains(self.client.get("/duc"), "0123456789")

    def test_password_visibility(self):
        self.e.meeting_code = "123456789"
        self.e.meeting_password = "Room-042"
        self.e.save()
        self.assertNotContains(self.client.get("/duc"), "Room-042")
        self.e.show_password = True
        self.e.save()
        self.assertContains(self.client.get("/duc"), "Room-042")
        self.e.status = "cancel"
        self.e.save()
        self.assertNotContains(self.client.get("/duc"), "Room-042")

    def test_status_buttons(self):
        self.client.force_login(self.user)
        response = self.client.get("/admin/events/event/add/")
        self.assertContains(response, 'type="radio" name="status"', count=2)
        self.assertNotContains(response, "Bản nháp")
        self.assertNotContains(response, '<select name="status"')

    def test_unpublished_cancel_is_private(self):
        Event.objects.update(was_public=False, status="cancel")
        self.assertEqual(self.client.get("/duc").status_code, 404)

    def test_shared_banner(self):
        Event.objects.filter(pk=self.e.pk).update(mobile="legacy-mobile.webp")
        response = self.client.get("/duc")
        self.assertContains(response, f'class="hero" src="{self.e.banner.url}"')
        self.assertNotContains(response, "legacy-mobile.webp")
        self.client.force_login(self.user)
        for path in ("add", f"{self.e.pk}/change"):
            form = self.client.get(f"/admin/events/event/{path}/")
            self.assertContains(form, 'name="banner"')
            self.assertNotContains(form, 'name="mobile"')
