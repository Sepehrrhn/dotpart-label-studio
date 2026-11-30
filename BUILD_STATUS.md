# وضعیت ساخت — 0.1.0-dev

## انجام‌شده در این برش

- ساختار اولیه ماژولار پروژه
- مدل داخلی دستگاه و ماسک‌کردن شناسه‌ها در گزارش تشخیصی
- نرمال‌سازی فیلدهای قابل خواندن از Lockdown
- لایه کشف دستگاه Normal Mode با API رسمی pymobiledevice3
- Setup Wizard اولیه برای بررسی پیش‌نیازها
- تشخیص وضعیت Apple Mobile Device Service
- تلاش نصب خودکار Apple Mobile Device Support با winget در صورت موجود بودن
- تست‌های واحد برای نرمال‌سازی و حفاظت از شناسه‌ها
- مستند معماری Recovery/DFU و خطرات تعویض درایور

## هنوز انجام نشده

- تست روی برد فیزیکی iCloud Locked پس از Restore
- دریافت IMEI / Region / Capacity در وضعیت Activation Lock
- تشخیص قابل اتکای Recovery و DFU روی Windows
- نصب خودکار WinUSB با قابلیت Rollback امن
- ساخت رابط اصلی مدیریت بردها و طراح لیبل
- ساخت Setup.exe / Portable ZIP نهایی
- امضای دیجیتال نرم‌افزار
- انتشار GitHub

## تست‌هایی که باید روی سیستم واقعی اجرا شوند

1. Windows 10/11 x64 با 3uTools موجود.
2. Apple Mobile Device Service در حالت Running.
3. یک آیفون معمولی و سپس یک برد iCloud Locked پس از Restore.
4. اجرای `dotpart-device-doctor --json`.
5. بررسی اینکه 3uTools قبل و بعد از اجرای ابزار همچنان دستگاه را می‌بیند.

## وضعیت اعتبارسنجی محلی

کد با `compileall` و تست‌های واحد قابل بررسی است. اجرای GUI و USB روی این محیط Linux انجام‌پذیر نیست و باید در Windows واقعی تست شود.
- اسکریپت اولیه Build ویندوز و قالب Inno Setup اضافه شد؛ هنوز روی Windows Runner اجرا و تأیید نشده است.
- مسیر پایدار داده‌های کاربر از پوشه نصب جدا شد.
- وابستگی libusb-package برای بسته‌بندی DLL سطح پایین USB اضافه شد؛ درایور Kernel مربوط به Recovery/DFU همچنان تا تست برد واقعی بدون تغییر می‌ماند.
- قالب Inno Setup و دانلود/اعتبارسنجی امضای Microsoft Visual C++ Runtime اضافه شد.
- Setup Wizard قبل از پذیرش EULA/نصب مؤلفه Apple از کاربر تأیید می‌گیرد؛ هیچ درایور سیستم بدون تأیید و بررسی تغییر نمی‌کند.
- تست محلی: `compileall` موفق؛ سه تست واحد موفق. GUI، Windows installer و USB هنوز روی Windows واقعی اجرا نشده‌اند.
