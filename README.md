# EI GROUP — Sự kiện

Ứng dụng Django 5.2, Python 3.12, múi giờ Việt Nam. Trang chủ chọn sự kiện công khai đang diễn ra hoặc gần nhất. Mỗi trang có URL /<slug>.

## Phát triển

Cài uv rồi chạy trong thư mục dự án

```sh
./setup.sh
.venv/bin/python manage.py demo
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py test
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

SQLite, khóa phát triển và tệp tải lên nằm trong data/ và được bỏ qua bởi Git. Lệnh demo tùy chọn tạo /du-hoc-duc với lịch mẫu sau 7 ngày và không kết nối phòng thật. Chỉ dùng máy chủ phát triển trong môi trường riêng. Không đưa dữ liệu mẫu lên máy chủ thật.

## Vận hành

- Đăng nhập /admin/ bằng tài khoản vừa tạo. Tải logo và favicon chính thức tại Thương hiệu EI GROUP. SVG mặc định là bản dựng lại.
- Với nhân viên, đánh dấu trạng thái nhân viên và gán nhóm Nhân viên sự kiện. Không cấp quyền quản lý tài khoản. Nhân viên chỉ quản lý sự kiện và xem khách đăng ký của mình.
- Tạo sự kiện, kiểm tra đường dẫn, tải banner, đặt giờ GMT+7, nhập URL phòng họp HTTPS rồi chọn Công khai hoặc Đã hủy và lưu. Chỉ bật hiển thị mật khẩu nếu muốn mọi khách truy cập xem được. Sau khi chia sẻ nên giữ nguyên slug.
- Nút tham gia chuyển hướng qua /<slug>/join. Khách có thể bấm ngay sau khi công khai đến trước giờ kết thúc. Dùng phòng chờ và chính sách của Zoom/Meet cho cuộc họp riêng.
- Thống kê theo phiên trình duyệt và lượt chuyển hướng, không đo người thực sự tham dự. Thêm ?utm_source=zalo để theo dõi chiến dịch. Mã QR mặc định gắn nguồn QR.
- Mỗi lần lưu ảnh tạo WebP mới. Sao lưu và lập lịch xóa dữ liệu khách, ảnh cũ theo chính sách của đơn vị.

## Máy chủ chính thức

Cần máy chủ Docker Compose, bản ghi DNS mt.eigroup.io trỏ tới máy chủ, TCP 80/443 mở cho Caddy. Chỉ xuất cổng của proxy. Tạo .env riêng trên máy chủ lần đầu

```sh
umask 077
test -e .env || (printf 'SECRET_KEY=%s\nPOSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 48)" "$(openssl rand -hex 32)" > .env)
docker compose up -d --build
docker compose logs app
docker compose exec app python manage.py createsuperuser
curl -f https://mt.eigroup.io/admin/login/
```

Chờ migrate thành công trước khi tạo tài khoản. Không thay POSTGRES_PASSWORD của cơ sở dữ liệu đã có bằng cách tạo lại .env. Nếu môi trường build có CA riêng, truyền CA qua BuildKit với docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t landingpage-app . và gắn cùng image cho worker. Không tắt kiểm tra TLS.

PostgreSQL và ảnh dùng volume riêng. Lên lịch cron chạy backup.sh mỗi đêm, ví dụ `0 2 * * * /srv/landingpage/backup.sh`. Chỉ sao chép thư mục data/backups có tệp complete sang kho lưu trữ bảo mật ngoài máy chủ. Kiểm tra khôi phục bằng pg_restore và giải nén media vào môi trường tách biệt.

## Kết nối tùy chọn

- Điền SMTP_HOST, SMTP_PORT (mặc định 587 STARTTLS), SMTP_USER, SMTP_PASSWORD, SMTP_FROM trong .env. Worker chạy notify mỗi phút, gửi một email trong 30 phút trước giờ bắt đầu. Chỉ chạy một worker.
- CRM_URL là webhook HTTPS nhận JSON gồm event, email, name với Authorization Bearer CRM_TOKEN và Idempotency-Key. Khi bật, worker gửi cả đăng ký cũ chưa đồng bộ của sự kiện công khai. Kiểm tra quyền xử lý dữ liệu trước khi bật.
- Để tạo phòng tự động, cấp OAuth access token có quyền tạo phòng cho ZOOM_TOKEN hoặc GOOGLE_TOKEN. Chạy `docker compose exec app python manage.py meeting ten-su-kien zoom` hoặc thay zoom bằng meet. Lệnh tạo phòng mới và ghi đè URL của sự kiện ở trạng thái Đã hủy. Token do hệ thống bên ngoài cấp và làm mới. Có thể nhập link trực tiếp mà không cần token.
- Sau khi thay đổi .env chạy lại docker compose up -d. Không commit thông tin truy cập.
