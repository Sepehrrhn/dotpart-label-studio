# راهبرد تشخیص برد آیفون

## هدف نسخه اول

پس از Restore با 3uTools، کاربر فقط کابل را متصل می‌کند. Dotpart Label Studio به‌صورت مستقل اتصال را تشخیص می‌دهد، اطلاعاتی را که دستگاه و درایور رسمی اپل در اختیار سیستم می‌گذارند می‌خواند و فیلدهای قابل‌دسترسی را برای تأیید کاربر نمایش می‌دهد.

برنامه به 3uTools متصل نمی‌شود، فایل‌های داخلی آن را نمی‌خواند و برای تشخیص به اجرای آن وابسته نیست.

## مسیر A: Normal iOS / Setup Assistant

- کشف دستگاه: `pymobiledevice3.usbmux.list_devices()`
- اتصال اطلاعاتی: `pymobiledevice3.lockdown.create_using_usbmux()`
- مقادیر خوانده‌شده: `lockdown.all_values`
- فقط عملیات خواندنی؛ هیچ Restore، Activation، Pairing اجباری یا تغییر وضعیت روی دستگاه انجام نمی‌شود.
- در صورت نیاز به Trust/Pair، برنامه فقط وضعیت را گزارش می‌کند؛ برای برد iCloud Locked فرض نمی‌کند که Pairing حتماً ممکن است.

فیلدهای مورد بررسی: `ProductType`, `ProductVersion`, `DeviceName`, `ModelNumber`, `SerialNumber`, `InternationalMobileEquipmentIdentity`, `InternationalMobileEquipmentIdentity2`, `RegionInfo`, `TotalDiskCapacity`, `UniqueChipID`, `DeviceClass`, `ActivationState`.

هیچ‌یک از IMEI، Region یا ظرفیت از روی نام مدل حدس زده نمی‌شود. نبودن داده به‌صورت «در دسترس نیست» نمایش داده می‌شود.

## مسیر B: Recovery / DFU

`pymobiledevice3` برای Recovery و DFU روی Windows از libusb استفاده می‌کند و مستندات فعلی پروژه برای دسترسی Windows به دستگاه، درایور WinUSB را ذکر می‌کنند.

**قانون ایمنی:** نصب WinUSB روی شناسه دستگاه Apple بدون تست ممنوع است. جایگزینی درایور Apple با WinUSB ممکن است باعث شود 3uTools یا Apple Mobile Device Service دیگر دستگاه را از مسیر قبلی نبینند. بنابراین نسخه اولیه:

1. وجود مسیر Normal Mode و سرویس Apple را آماده می‌کند.
2. وجود/وضعیت Recovery یا DFU را جداگانه تشخیص و در گزارش ثبت می‌کند.
3. تا قبل از تست روی یک برد واقعی، درایور Kernel را تغییر نمی‌دهد.
4. در مرحله بعد، اگر لازم شد، Driver Profile Manager با قابلیت ذخیره درایور قبلی و بازگردانی خودکار طراحی می‌شود.

## پیش‌نیازهای نصب

- فایل DLL کتابخانه libusb از بسته `libusb-package` داخل خروجی برنامه قرار می‌گیرد؛ نصب دستی DLL در Windows/System32 انجام نمی‌شود. این DLL به‌تنهایی درایور Kernel ویندوز را نصب یا جایگزین نمی‌کند.

### بسته‌های برنامه

PySide6، pymobiledevice3 و وابستگی‌های پایتون داخل خروجی برنامه بسته‌بندی می‌شوند. کاربر Python، pip یا کتابخانه‌ها را نصب نمی‌کند.

### سرویس اپل

در Windows، مسیر usbmux به Apple Mobile Device Service وابسته است. Setup وضعیت سرویس را بررسی می‌کند و در صورت نبودن، تلاش می‌کند Apple Mobile Device Support را با Windows Package Manager نصب کند. پس از نصب، وجود و اجرای سرویس دوباره بررسی می‌شود.

Setup نباید نسخه Microsoft Store را به‌عنوان راه‌حل قطعی فرض کند؛ مستندات جاری pymobiledevice3 نصب کلاسیک iTunes را برای سرویس USB ویندوز توصیه می‌کنند.

## محدودیت‌ها و آزمون‌های لازم

این موارد فقط با برد فیزیکی و کابل واقعی قابل تأییدند:

- آیا برد پس از Restore و در صفحه Activation Lock در usbmux ظاهر می‌شود؟
- آیا Lockdown اجازه خواندن `all_values` را بدون Trust/Pair می‌دهد؟
- آیا IMEI در این وضعیت در دسترس است؟
- آیا `RegionInfo` و `ModelNumber` واقعاً موجودند؟
- `TotalDiskCapacity` ظرفیت اسمی NAND است یا فضای قابل‌استفاده گزارش‌شده؟
- کدام مدل‌ها برای خواندن ECID یا IMEI به Recovery/DFU نیاز دارند؟

تا قبل از این آزمون‌ها، فیلدها تضمین‌شده تلقی نمی‌شوند.

## حریم خصوصی

IMEI، Serial Number، UDID و ECID در گزارش‌های عیب‌یابی به‌صورت ماسک‌شده ثبت می‌شوند. اطلاعات کامل فقط در دیتابیس محلی برنامه ذخیره خواهند شد؛ فایل‌های دیتابیس و نمونه‌های واقعی دستگاه وارد Git نمی‌شوند.

## روش نصب خودکار Apple Mobile Device Support

Setup ابتدا بسته مستقل Apple Mobile Device Support را از منبع winget بررسی می‌کند و تنها در صورت تطبیق ناشر `Apple Inc.` آن را نصب می‌کند. اگر winget موجود نباشد یا بسته تأیید نشود، مسیر پشتیبان از لینک نصب‌کننده کلاسیک ویندوز در دامنه رسمی Apple استفاده می‌کند و پیش از اجرا امضای Authenticode را بررسی می‌کند. نسخه Microsoft Store به‌عنوان fallback خودکار انتخاب نمی‌شود.
