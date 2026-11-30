# وضعیت ساخت — 0.1.0-dev

## انجام‌شده

- ساختار اولیه ماژولار پروژه
- مدل داخلی دستگاه و ماسک‌کردن شناسه‌ها در گزارش تشخیصی
- نرمال‌سازی فیلدهای قابل خواندن از Lockdown
- کشف دستگاه Normal Mode با API رسمی pymobiledevice3
- غیرفعال‌کردن Pairing خودکار برای جلوگیری از ایجاد Pair Record یا درخواست Trust
- اسکنر خواندنی Recovery/DFU بر پایه PyUSB و libusb-package
- استخراج ECID، CPID، BDID و تطبیق مدل سخت‌افزاری از جدول IRECV_DEVICES
- Setup Wizard اولیه برای بررسی پیش‌نیازها
- تشخیص وضعیت Apple Mobile Device Service
- تلاش نصب خودکار Apple Mobile Device Support با winget و مسیر پشتیبان رسمی Apple
- ابزار Device Doctor با گزارش امن
- تست‌های واحد برای Lockdown normalization و parser مربوط به iBoot/DFU
- مستند معماری Recovery/DFU و خطرات تغییر درایور
- اسکریپت اولیه Build ویندوز و قالب Inno Setup

## محدودیت‌ها و کارهای باقیمانده

- تست روی برد فیزیکی iCloud Locked پس از Restore
- تأیید دسترسی به IMEI / Region / Capacity در وضعیت Activation Lock
- تست Recovery/DFU روی Windows با درایور فعلی سیستم
- تصمیم‌گیری درباره نصب WinUSB با Rollback امن؛ فعلاً درایور تغییر نمی‌کند
- رابط اصلی مدیریت بردها و طراح بصری لیبل
- موتور چاپ A4 و کاغذ سفارشی
- ساخت و اجرای واقعی Setup.exe / Portable ZIP روی Windows Runner
- امضای دیجیتال نرم‌افزار و بسته نصب

## تست‌های مورد انتظار روی سیستم واقعی

1. Windows 10/11 x64 با Apple Mobile Device Service.
2. آیفون عادی در Normal Mode.
3. برد iCloud Locked پس از Restore و توقف در Activation Lock.
4. اجرای `dotpart-device-doctor --json`.
5. بررسی اینکه بدون Pairing هم فیلدهای مجاز قابل خواندن هستند.
6. برد آزمایشی در Recovery و DFU؛ ثبت ECID/CPID/BDID و بررسی تداخل نداشتن با 3uTools.

## وضعیت اعتبارسنجی

- CI قبلی: compile و سه تست اولیه موفق؛ Lint به‌خاطر موارد import/format و هشدارهای Ruff شکست خورده بود.
- نسخه جدید: اصلاحات Lint و تست‌های جدید اضافه شده‌اند؛ نتیجه CI جدید هنوز باید بررسی شود.
- GUI، USB و نصب‌کننده هنوز روی Windows واقعی اجرا نشده‌اند.
