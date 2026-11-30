# راهبرد تشخیص برد آیفون

## هدف

پس از Restore با 3uTools، Dotpart Label Studio مستقل از 3uTools اتصال آیفون/برد را پایش می‌کند. هیچ API، فایل یا پردازش داخلی 3uTools استفاده نمی‌شود.

دو مسیر کاملاً جداگانه وجود دارد:

1. Normal / Setup Assistant: ارتباط از طریق Apple Mobile Device Service و usbmux.
2. Recovery / DFU: خواندن USB descriptorهای iBoot/DFU با PyUSB و libusb.

## مسیر Normal Mode

- کشف دستگاه: `pymobiledevice3.usbmux.list_devices()`
- اتصال اطلاعاتی: `pymobiledevice3.lockdown.create_using_usbmux()`
- مقادیر قابل درخواست: `lockdown.all_values`
- **Pairing خودکار غیرفعال است** (`autopair=False`). برنامه نباید برای ثبت Pairing تلاش کند یا پنجره Trust را به اجبار فعال کند.
- فقط درخواست‌های خواندنی اجرا می‌شوند. هیچ Activation، Restore، Pair، Jailbreak یا تغییر تنظیم دستگاه انجام نمی‌شود.

فیلدهای بررسی‌شونده: `ProductType`, `ProductVersion`, `DeviceName`, `ModelNumber`, `ModelNumberRegulatory`, `SerialNumber`, `InternationalMobileEquipmentIdentity`, `InternationalMobileEquipmentIdentity2`, `RegionInfo`, `TotalDiskCapacity`, `UniqueChipID`, `DeviceClass`, `ActivationState`.

نبودن مقدار به‌صورت خالی/نامشخص باقی می‌ماند. ظرفیت از نام مدل و ریجن از حدس یا دیتابیس غیرقطعی پر نمی‌شود.

## مسیر Recovery / DFU

مسیر دوم از `libusb-package` و PyUSB برای پیدا کردن USB deviceهای اپل با Vendor ID برابر `05AC` استفاده می‌کند. Product ID به کمک Enum رسمی `pymobiledevice3.irecv.Mode` تفسیر می‌شود.

از Serial Descriptor که iBoot/DFU ارائه می‌دهد، در صورت دسترسی این مقادیر خوانده می‌شوند:

- `ECID`
- `CPID` (Chip ID)
- `BDID` (Board ID)
- `SRTG` (نسخه iBoot)

با تطبیق CPID و BDID با جدول `IRECV_DEVICES` در pymobiledevice3، ProductType، نام دستگاه و Hardware Model تعیین می‌شود.

**این مسیر عمداً از کلاس `IRecv` استفاده نمی‌کند.** سازنده آن کلاس علاوه بر خواندن، USB configuration و interface را تنظیم می‌کند. اسکنر دات‌پارت فقط descriptorها را می‌خواند و هیچ فرمان iBoot، reboot، reset، تغییر auto-boot یا ارسال payload انجام نمی‌دهد.

در Recovery/DFU اطلاعات IMEI، Sales Region و ظرفیت حافظه از Serial Descriptor قابل دریافت نیستند و خالی می‌مانند. این اطلاعات فقط در صورتی از مسیر Normal/Lockdown خوانده می‌شوند که خود دستگاه آن‌ها را ارائه کند.

## پیش‌نیازهای ویندوز

### Normal Mode

- Apple Mobile Device Service از بسته کلاسیک Apple iTunes / Apple Mobile Device Support تأمین می‌شود.
- Setup وضعیت سرویس را بررسی می‌کند و در صورت نبودن، تلاش می‌کند مؤلفه رسمی اپل را با Windows Package Manager نصب کند.
- مسیر جایگزین از صفحه دانلود رسمی اپل استفاده می‌کند و پیش از اجرا امضای Authenticode را بررسی می‌کند.

مستندات pymobiledevice3، نصب کلاسیک iTunes را برای سرویس USB ویندوز توصیه می‌کنند و اجرای خود iTunes لازم نیست.

### Recovery / DFU

- بسته `libusb-package` و PyUSB همراه برنامه بسته‌بندی می‌شوند.
- DLL سطح پایین libusb به‌تنهایی درایور Kernel ویندوز را نصب یا جایگزین نمی‌کند.
- برای دسترسی مستقیم به برخی دستگاه‌های Recovery/DFU ممکن است درایور سازگار WinUSB یا libusbK لازم باشد.
- در نسخه فعلی، درایور دستگاه به‌صورت خودکار تغییر داده نمی‌شود؛ جایگزینی نادرست می‌تواند شناسایی دستگاه در 3uTools را مختل کند.
- تا پیش از آزمون با برد واقعی و ساخت مسیر Rollback، مسیر اصلی و بدون ریسک، Normal Mode است.

## وضعیت Activation Lock

Activation Lock مانع دور زدن یا حذف قفل توسط این برنامه نمی‌شود؛ برنامه چنین قابلیتی ندارد. ممکن است دستگاه در usbmux ظاهر شود اما Lockdown بعضی فیلدها را بدون Pairing یا در Setup Assistant ارائه نکند. در این حالت فقط داده‌های مجاز نمایش داده می‌شوند و فیلدهای دیگر به‌صورت نامشخص باقی می‌مانند.

## آزمون‌های سخت‌افزاری الزامی

1. Windows 10/11 x64 با Apple Mobile Device Service فعال.
2. آیفون عادی و ثبت مقادیر در Normal Mode.
3. برد iCloud Locked پس از Restore و توقف در Activation Lock.
4. بررسی دسترسی بدون Pairing به IMEI، Region، Serial و TotalDiskCapacity.
5. بردی که عمداً در Recovery قرار گرفته باشد؛ بررسی ECID، CPID، BDID و ProductType.
6. بررسی DFU روی برد آزمایشی و اطمینان از اینکه 3uTools پس از اسکن همچنان دستگاه را می‌بیند.
7. مقایسه داده‌های واقعی با اطلاعات چاپ‌شده در 3uTools برای سنجش صحت، نه استفاده از 3uTools به‌عنوان وابستگی برنامه.

تا قبل از این آزمون‌ها هیچ فیلدی «تضمین‌شده» تلقی نمی‌شود.

## حریم خصوصی

IMEI، Serial Number، UDID و ECID در گزارش‌های عیب‌یابی ماسک می‌شوند. اطلاعات کامل فقط در دیتابیس محلی برنامه ذخیره خواهند شد؛ فایل دیتابیس و نمونه واقعی دستگاه هرگز نباید وارد Git شوند.
