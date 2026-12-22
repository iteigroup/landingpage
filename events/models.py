import re
from urllib.parse import urlsplit
from io import BytesIO
from uuid import uuid4
from PIL import Image, ImageOps
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


def image_limit(f):
    if f.size > 8 * 1024**2:
        raise ValidationError("Tối đa 8 MB")
    with Image.open(f) as im:
        if im.format not in ("JPEG", "PNG", "WEBP") or im.width * im.height > 24000000:
            raise ValidationError("Dùng JPG, PNG hoặc WebP dưới 24 megapixel")


class Artwork(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        for field in self._meta.fields:
            if isinstance(field, models.ImageField):
                f = getattr(self, field.name)
                if f and not f._committed:
                    image_limit(f)
                    im = ImageOps.exif_transpose(Image.open(f))
                    im.thumbnail((2048, 2048))
                    buf = BytesIO()
                    im.save(buf, "WEBP", quality=90)
                    f.save(
                        uuid4().hex + ".webp", ContentFile(buf.getvalue()), save=False
                    )
        super().save(*args, **kwargs)


class Brand(Artwork):
    logo = models.ImageField("Logo", validators=[image_limit])
    icon = models.ImageField("Favicon", validators=[image_limit])

    class Meta:
        verbose_name_plural = "Thương hiệu EI GROUP"

    def __str__(self):
        return "EI GROUP"


class Event(Artwork):
    owner = models.ForeignKey(User, on_delete=models.PROTECT, editable=False)
    title = models.CharField("Tên sự kiện", max_length=180)
    slug = models.SlugField("Đường dẫn", unique=True, max_length=100)
    subtitle = models.CharField("Tiêu đề phụ", max_length=200, blank=True)
    description = models.TextField("Giới thiệu", blank=True)
    banner = models.ImageField(
        "Banner",
        validators=[image_limit],
        blank=True,
        help_text="Cần banner khi xuất bản. Tối đa 8 MB.",
    )
    mobile = models.ImageField(
        "Banner điện thoại", validators=[image_limit], blank=True
    )
    start = models.DateTimeField("Bắt đầu (GMT+7)")
    end = models.DateTimeField("Kết thúc (GMT+7)")
    early = models.IntegerField(
        "Mở trước (phút)",
        choices=[(i, str(i)) for i in (0, 5, 10, 15, 30, 60)],
        default=15,
    )
    platform = models.CharField(
        "Nền tảng",
        max_length=20,
        choices=[("Zoom", "Zoom"), ("Google Meet", "Google Meet")],
    )
    meeting = models.URLField("Phòng họp", blank=True, max_length=1000)
    meeting_code = models.CharField(
        "Mã tham gia công khai", max_length=64, blank=True,
        help_text="Nhập ID Zoom hoặc mã Google Meet cho link tùy chỉnh. Để trống để tự nhận từ link chuẩn. Không nhập mật khẩu.",
    )

    meeting_password = models.CharField("Mật khẩu phòng họp", max_length=64, blank=True)
    show_password = models.BooleanField(
        "Hiển thị mật khẩu cạnh mã tham gia", default=False,
        help_text="Khi bật, bất kỳ ai xem trang sự kiện đều thấy mật khẩu phòng họp.",
    )
    was_public = models.BooleanField(default=False, editable=False)

    def save(self, *args, **kwargs):
        if self.status == "public":
            self.was_public = True
        super().save(*args, **kwargs)

    @property
    def join_code(self):
        if self.meeting_code:
            return self.meeting_code
        url = urlsplit(self.meeting)
        host = url.hostname or ""
        if self.platform == "Zoom" and any(
            host == domain or host.endswith("." + domain) for domain in ("zoom.us", "zoom.com")
        ):
            match = re.fullmatch(r"/(?:j|s|w|wc/join)/([0-9]{9,11})/?", url.path)
        elif self.platform == "Google Meet" and host == "meet.google.com":
            match = re.fullmatch(r"/([a-z]{3}-[a-z]{4}-[a-z]{3})/?", url.path, re.I)
        else:
            return ""
        return match.group(1) if match else ""

    replay = models.URLField("Xem lại", blank=True)
    status = models.CharField(
        "Trạng thái",
        max_length=12,
        choices=[("public", "Công khai"), ("cancel", "Đã hủy")],
        default="public",
    )
    deleted = models.BooleanField("Thùng rác", default=False, editable=False)
    seo = models.CharField("Tiêu đề SEO", blank=True, max_length=180)
    summary = models.TextField("Mô tả SEO", blank=True)
    social = models.ImageField("Ảnh chia sẻ", blank=True, validators=[image_limit])
    registration = models.BooleanField("Nhận đăng ký", default=True)

    class Meta:
        verbose_name = "sự kiện"
        verbose_name_plural = "Sự kiện"
        ordering = ["-start"]

    def __str__(self):
        return self.title

    def clean(self):
        if (
            self.slug in ("admin", "api", "login", "static", "media", "preview")
            or self.slug != slugify(self.slug)
            or "_" in self.slug
        ):
            raise ValidationError(
                {"slug": "Chọn đường dẫn chữ thường, số và dấu gạch ngang khác."}
            )
        if self.status == "public" and not self.banner:
            raise ValidationError({"banner": "Hãy tải banner sự kiện"})
        if self.start and self.end and self.end <= self.start:
            raise ValidationError({"end": "Phải sau thời điểm bắt đầu"})
        if self.status == "public" and not self.meeting:
            raise ValidationError({"meeting": "Nhập link phòng họp để xuất bản."})
        if self.meeting:
            try:
                url = urlsplit(self.meeting)
                if (url.scheme != "https" or not url.hostname
                        or url.username is not None or "\\" in self.meeting):
                    raise ValueError
            except ValueError:
                raise ValidationError({"meeting": "Nhập link HTTPS hợp lệ, không kèm thông tin đăng nhập."})
        if self.show_password and not self.meeting_password:
            raise ValidationError({"meeting_password": "Nhập mật khẩu hoặc tắt hiển thị mật khẩu."})
        if self.show_password and not self.join_code:
            raise ValidationError({"meeting_code": "Nhập mã tham gia để hiển thị cùng mật khẩu."})
        if self.replay and not self.replay.startswith("https://"):
            raise ValidationError({"replay": "Cần HTTPS"})

    @property
    def phase(self):
        now = timezone.now()
        if self.deleted:
            return "Thùng rác"
        if self.status != "public":
            return self.get_status_display()
        if now >= self.end:
            return "Đã kết thúc"
        if now >= self.start:
            return "Đang diễn ra"
        return "Sắp diễn ra"

    def get_absolute_url(self):
        return "/" + self.slug


class Hit(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="hits")
    visitor = models.CharField(max_length=36)
    click = models.BooleanField(default=False)
    device = models.CharField(max_length=20)
    source = models.CharField(max_length=80)
    time = models.DateTimeField(auto_now_add=True)


class Guest(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="guests", verbose_name="Sự kiện"
    )
    name = models.CharField("Họ tên", max_length=100)
    email = models.EmailField()
    reminded = models.BooleanField("Đã nhắc", default=False)
    synced = models.BooleanField("Đã gửi CRM", default=False)

    class Meta:
        unique_together = ("event", "email")
        verbose_name_plural = "Khách đăng ký"

    def __str__(self):
        return self.name
