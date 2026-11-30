# وضعیت ساخت — 0.1.0-dev

## انجام‌شده

- ساختار اولیه ماژولار پروژه
- مدل داخلی دستگاه و ماسک‌کردن شناسه‌ها در گزارش تشخیصی
- نرمال‌سازی فیلدهای قابل خواندن از Lockdown
- کشف دستگاه Normal Mode با pymobiledevice3 و Pairing خودکار خاموش
- اسکنر خواندنی Recovery/DFU با PyUSB و libusb-package
- طبقه‌بندی USB Product IDهای Recovery/DFU و تطبیق CPID/BDID با جدول سخت‌افزار
- Setup Wizard اولیه برای بررسی پیش‌نیازها و نصب خودکار Apple Mobile Device Support
- عدم تغییر خودکار Kernel Driver برای جلوگیری از تداخل احتمالی با 3uTools
- ابزار Device Doctor با گزارش امن
- پنل گرافیکی اولیه برای اسکن، مشاهده IMEI، Serial، مدل، ریجن و ظرفیت گزارش‌شده
- SQLite محلی با migration، مخزن BoardRepository، شناسه DP- و تست CRUD
- جداسازی ظرفیت تجاری تأییدشده از مقدار بایت خام گزارش‌شده توسط دستگاه
- CI لینوکس برای compile، pytest و Ruff
- CI ویندوز برای ساخت برنامه و کامپایل Setup با Inno Setup

## محدودیت‌ها و کارهای باقیمانده

- تست روی برد فیزیکی iCloud Locked پس از Restore
- تأیید دسترسی به IMEI / Region / Capacity در وضعیت Activation Lock
- تست Recovery/DFU روی Windows با درایور فعلی سیستم
- تصمیم‌گیری درباره نصب WinUSB با Rollback امن؛ فعلاً درایور تغییر نمی‌کند
- رابط مدیریت و ویرایش رکوردهای برد
- طراح بصری لیبل و قالب‌های پویا
- موتور چاپ A4 و کاغذ سفارشی
- امضای دیجیتال نرم‌افزار و بسته نصب

## تست‌های مورد انتظار روی سیستم واقعی

1. Windows 10/11 x64 با Apple Mobile Device Service.
2. آیفون عادی در Normal Mode.
3. برد iCloud Locked پس از Restore و توقف در Activation Lock.
4. اجرای dotpart-device-doctor --json.
5. بررسی اینکه بدون Pairing چه فیلدهایی واقعاً در دسترس هستند.
6. برد آزمایشی در Recovery و DFU؛ ثبت ECID/CPID/BDID و بررسی تداخل نداشتن با 3uTools.

## وضعیت اعتبارسنجی

- CI لینوکس: compile، تست‌های واحد و Ruff در آخرین اجرای تأییدشده موفق بوده‌اند.
- CI ویندوز: ساخت PyInstaller و کامپایل Setup در حال اعتبارسنجی است.
- USB، GUI و نصب‌کننده هنوز روی دستگاه/پرینتر واقعی آزمایش نشده‌اند.
