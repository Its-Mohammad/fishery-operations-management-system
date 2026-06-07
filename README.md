# Fishery Operations Management System

سامانه مدیریت عملیات شیلات، یک پروژه Django برای ثبت و کنترل چرخه کامل قراردادهای مزارع پرورش ماهی است. سیستم از مرحله ثبت مزرعه و تایید قرارداد شروع می‌کند و تا بازرسی، ارسال نمونه به آزمایشگاه، ثبت نتایج، برداشت، حمل‌ونقل، فرآوری، موجودی قراردادی، خروجی اکسل و تسویه ادامه دارد.

این پروژه برای استفاده داخلی تیم‌های شیلات، قراردادها، کنترل کیفیت، آزمایشگاه، برداشت، فرآوری و حمل‌ونقل طراحی شده است.

## قابلیت‌های اصلی

- ثبت مزرعه، مالک، موقعیت جغرافیایی، نوع ماهی، تناژ تخمینی و اطلاعات قراردادی
- گردش کار تایید قرارداد توسط مدیر قرارداد و مدیر شیلات
- تخصیص بازرس، ثبت نتیجه بازرسی، بارگذاری گزارش و تایید/رد فنی
- ثبت ارسال نمونه به آزمایشگاه و نگهداری کد تست، تعداد نمونه و آزمایشگاه‌های مقصد
- ثبت نتایج آزمایشگاه برای تست‌های میکروبی و باقی‌مانده آنتی‌بیوتیک
- تخصیص بازرس برداشت، ثبت گزارش برداشت، قفل‌کردن برداشت و تکمیل مرحله برداشت
- ثبت فایل تسویه و فایل امضاشده تسویه
- ثبت عملیات فرآوری با فرم دستی یا import از فایل Excel
- مدیریت خروجی فرآوری، موجودی کارخانه و موجودی قراردادها بر اساس سایزبندی محصول
- import فایل‌های خروجی قرارداد و کنترل کمبود موجودی قبل از خروج
- ثبت هزینه‌ها و اطلاعات حمل‌ونقل، یخ، راننده، کارگر و مقصد
- گزارش‌گیری، خروجی Excel، گزارش چاپی و داشبورد مدیریتی
- ثبت audit log برای فعالیت‌های مهم
- اعلان‌های داخلی و WebSocket notification برای کاربرها
- API فقط‌خواندنی برای لیست و جزئیات مزارع و گزارش‌های برداشت

## نقش‌های کاربری

سیستم از نقش‌های زیر پشتیبانی می‌کند:

- `fishery_staff`: ثبت و پیگیری اطلاعات اولیه مزارع
- `fishery_manager`: تایید مدیریتی و مشاهده روندها
- `deputy_manager`: دسترسی مدیریتی سطح بالاتر
- `qc_manager`: تخصیص بازرس و کنترل کیفیت
- `inspector`: ثبت بازرسی و ارسال نمونه
- `contract_manager`: تایید اولیه قرارداد، بارگذاری قرارداد و تسویه
- `lab_controller`: ثبت نتیجه آزمایشگاه
- `processing_staff`: ثبت فرآوری، خروجی و موجودی
- `transport_staff`: ثبت حمل‌ونقل و هزینه‌های مرتبط
- `admin`: مدیریت کامل سیستم

## گردش کار عملیاتی

1. کاربر مزرعه را ثبت می‌کند و سیستم یک شماره مرجع تولید می‌کند.
2. مدیر قرارداد اطلاعات اولیه و قیمت پیشنهادی را بررسی و تایید یا رد می‌کند.
3. مدیر شیلات مرحله مدیریتی را تایید می‌کند.
4. مدیر کنترل کیفیت بازرس را به مزرعه اختصاص می‌دهد.
5. بازرس نتیجه بازرسی را ثبت می‌کند و در صورت تایید، نمونه را به آزمایشگاه ارسال می‌کند.
6. آزمایشگاه نتیجه‌های لازم را ثبت می‌کند. تایید کامل آزمایشگاه، پرونده را وارد مرحله برداشت می‌کند.
7. بازرس برداشت تعیین می‌شود و گزارش‌های برداشت ثبت می‌شوند.
8. بعد از تکمیل برداشت، تسویه و امضای تسویه ثبت می‌شود.
9. عملیات فرآوری ثبت می‌شود و موجودی محصول بر اساس قرارداد و سایزبندی ساخته می‌شود.
10. خروجی قرارداد با Excel import می‌شود و سیستم کمبود موجودی را هشدار می‌دهد.
11. پس از تکمیل فرآوری و کنترل نهایی، پرونده می‌تواند completed شود.

## موجودیت‌های مهم

- `Farm`: پرونده اصلی مزرعه و قرارداد
- `Inspection`: تخصیص و نتیجه بازرسی
- `LabResult`: نتایج آزمایشگاه
- `HarvestLog`: گزارش‌های برداشت
- `Processing`: رکوردهای فرآوری و سایزبندی محصول
- `ProcessingExport`: خروجی فرآوری از سایت تولید
- `ContractExportBatch` و `ContractExportLine`: import خروجی قرارداد و کنترل موجودی
- `ContractInventoryOpening`: موجودی اولیه قراردادها از فایل All Remains
- `Transportation`: هزینه‌ها و جزئیات حمل‌ونقل
- `ActivityLog`: تاریخچه تغییرات و عملیات
- `Notification`: اعلان‌های داخلی سیستم

## امکانات Excel

پروژه از `openpyxl` برای خواندن و تولید فایل Excel استفاده می‌کند:

- import فایل فرآوری و استخراج metadata، وزن‌ها، سایزبندی‌ها، تعداد کارتن و شاخص‌های افت
- import خروجی قرارداد با ساختار contract در row 1، category در row 2، وزن‌ها در row 3 و row 4، و تعداد کارتن در row 5
- import موجودی اولیه از sheet با نام `All Remains`
- export گزارش‌های مزرعه و خلاصه‌ها برای بررسی مدیریتی

## API

API با Django REST Framework پیاده‌سازی شده و به صورت پیش‌فرض نیاز به session authentication دارد.

مسیرهای اصلی:

- `GET /api/farms/`: لیست مزارع با فیلتر status و fish_type
- `GET /api/farms/<id>/`: جزئیات کامل مزرعه
- `GET /api/farms/stats/`: آمار کلی پرونده‌ها
- `GET /api/harvest-logs/`: گزارش‌های برداشت

## تکنولوژی‌ها

- Python
- Django 4.2
- Django REST Framework
- Django Channels و Daphne برای WebSocket
- django-filter
- django-import-export
- django-axes برای محدودسازی تلاش‌های login
- django-cleanup برای مدیریت فایل‌های آپلودی
- openpyxl برای فایل‌های Excel
- Bootstrap، Bootstrap Icons، Leaflet، Chart.js و Driver.js در frontend

## اجرای محلی

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

بعد از اجرا:

- پنل اصلی: `http://127.0.0.1:8000/dashboard/`
- پنل ادمین: `http://127.0.0.1:8000/admin/`

برای اجرای ASGI و WebSocket:

```bash
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

## متغیرهای محیطی

نمونه تنظیمات در `deployment.env.example` قرار دارد.

متغیرهای مهم:

```bash
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_ALLOWED_HOSTS=your-domain.com,server-ip
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.com
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_SESSION_COOKIE_SECURE=True
DJANGO_CSRF_COOKIE_SECURE=True
DJANGO_USE_X_FORWARDED_PROTO=True
```

در production حتما `DJANGO_SECRET_KEY` واقعی و امن تنظیم شود و `DJANGO_DEBUG=False` باشد.

## ساختار پروژه

```text
apps/
  accounts/       کاربران، نقش‌ها، پروفایل و تنظیمات ظاهری
  api/            API فقط‌خواندنی سیستم
  core/           middleware، validator، mixin و helperهای مشترک
  farms/          مدل‌ها، فرم‌ها، viewها و workflow اصلی شیلات
  notifications/  اعلان‌ها و WebSocket
  reports/        خروجی‌ها و گزارش‌ها
config/           تنظیمات Django، URL، ASGI و WSGI
static/           فایل‌های CSS/JS و vendor assets
templates/        قالب‌های HTML سیستم
media/            فایل‌های آپلودی runtime، داخل Git ذخیره نمی‌شود
logs/             لاگ runtime، داخل Git ذخیره نمی‌شود
```

## فایل‌هایی که عمدا در Git نیستند

برای اینکه repository تمیز و امن بماند، این موارد commit نمی‌شوند:

- دیتابیس محلی `db.sqlite3`
- فایل‌های آپلودی `media/`
- لاگ‌ها `logs/`
- cacheهای Python مثل `__pycache__`
- آرشیوها، wheelها و پوشه‌های package آفلاین
- فایل‌های `.env`

## تست و بررسی سلامت

برای بررسی سریع:

```bash
python manage.py check
python manage.py test
```

برای بررسی production:

```bash
python manage.py check --deploy
```

## Deployment

خلاصه اجرای production:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

در production باید `staticfiles/` و `media/` توسط web server یا reverse proxy سرو شوند.

جزئیات بیشتر در `DEPLOYMENT.md` آمده است.

## نکات عملیاتی

- قبل از import یا reset موجودی، از دیتابیس backup بگیرید.
- فایل‌های Excel ورودی باید ساختار مورد انتظار سیستم را داشته باشند.
- برای راه‌اندازی اولیه، کاربر admin را با `createsuperuser` بسازید.
- اطلاعات واقعی قراردادها، فایل‌های آزمایشگاه، تسویه و آپلودها نباید داخل Git قرار بگیرند.
