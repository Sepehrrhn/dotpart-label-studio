# راهبرد تشخیص برد آیفون

## هدف و مرزها

پس از Restore با 3uTools، Dotpart Label Studio مستقل از 3uTools اتصال آیفون/برد را پایش می‌کند. هیچ API، فایل یا پردازش داخلی 3uTools استفاده نمی‌شود.

برنامه فقط اطلاعاتی را می‌خواند که رابط‌های استاندارد اپل ارائه می‌کنند. هیچ Activation Lock را دور نمی‌زند و هیچ فرمان Restore، Jailbreak، تغییر Firmware یا ارسال فرمان iBoot اجرا نمی‌کند.

## Normal Mode / Setup Assistant

- کشف دستگاه: pymobiledevice3.usbmux.list_devices()
- اتصال اطلاعاتی: pymobiledevice3.lockdown.create_using_usbmux()
- داده‌های قابل‌درخواست: lockdown.all_values
- Pairing در اسکن خودکار خاموش است (autopair=False, pair_timeout=0).
- فقط درخواست‌های خواندنی اجرا می‌شوند.

فیلدهای بررسی‌شونده: ProductType، ProductVersion، DeviceName، ModelNumber، ModelNumberRegulatory، SerialNumber، InternationalMobileEquipmentIdentity، InternationalMobileEquipmentIdentity2، RegionInfo، TotalDiskCapacity، UniqueChipID، DeviceClass و ActivationState.

نبودن مقدار به‌صورت خالی باقی می‌ماند. بدون Pairing، Lockdown فقط مجموعهٔ کوچکی از اطلاعات عمومی را ارائه می‌کند و ممکن است فقط ProductType در دسترس باشد. برای گوشی روشن و قابل‌استفاده، اپراتور می‌تواند با کلیک روی «درخواست Trust برای اطلاعات کامل»، Pairing را به‌صورت صریح آغاز کند؛ برنامه تا ۹۰ ثانیه منتظر تأیید پیام Trust روی خود آیفون می‌ماند. Pair Record پس از تأیید روی گوشی در پروفایل محلی همین کاربر ذخیره می‌شود. ظرفیت خام Lockdown به ظرفیت تجاری تبدیل نمی‌شود و Region از نام محصول حدس زده نمی‌شود.

## پایش اتصال USB

پنل شناسایی هر ۲٫۵ ثانیه حضور USB دستگاه‌های اپل را با تابع probe_device_presence در Worker جداگانه پایش می‌کند. این Probe برای Normal Mode از usbmux و برای Recovery/DFU از libusb descriptor استفاده می‌کند. با اتصال، جداسازی، اتصال مجدد یا تغییر حالت دستگاه، پنل اسکن کامل را آغاز می‌کند تا نتایج قبلی نیز تازه شوند. پایش دوره‌ای فقط امضای اتصال را می‌خواند؛ در هر نوبت Lockdown باز نمی‌کند و Pairing یا فرمانی به دستگاه نمی‌فرستد.

## درخواست Trust در Normal Mode

درخواست Pairing فقط از مسیر دکمهٔ مستقل UI و پس از تأیید پنجرهٔ داخل برنامه انجام می‌شود. این مسیر `autopair=True` و مهلت انتظار ۹۰ ثانیه دارد تا کاربر گوشی را باز کند و Trust را روی خود دستگاه بپذیرد. پایش USB و اسکن عادی همچنان `autopair=False` باقی می‌مانند. این فرایند فقط Pair Record استاندارد اپل را ایجاد می‌کند و هیچ داده یا تنظیم دیگری روی گوشی تغییر نمی‌دهد. اگر کاربر Trust را رد کند یا گوشی در Activation Lock/Setup Assistant باشد، دسترسی کامل تضمین نمی‌شود. خطای MCProtectedError نشان‌دهندهٔ منع اقدام توسط سیاست پیکربندی/MDM است؛ سایر خطاها به‌تنهایی وضعیت Activation Lock را مشخص نمی‌کنند.

## Recovery / DFU

مسیر دوم از libusb-package و PyUSB برای پیدا کردن USB deviceهای اپل با Vendor ID برابر 05AC استفاده می‌کند. Product IDهای Recovery/DFU به‌صورت خواندنی طبقه‌بندی می‌شوند. در polling سبک، شناسهٔ bus/address به‌همراه Product ID به‌کار می‌رود تا هر ۲٫۵ ثانیه Descriptor رشته‌ای خوانده نشود.

از Serial Descriptor در صورت دسترسی این مقادیر خوانده می‌شوند. برای جلوگیری از خطای PyUSB در دستگاه‌هایی که LANGID قابل فهرست‌کردن ندارند، درخواست خام GET_DESCRIPTOR با `wIndex=0` و اعتبارسنجی پاسخ استفاده می‌شود؛ این همان الگوی شاخهٔ Windows در libirecovery است. درخواست فقط خواندنی است و رابط USB Claim نمی‌شود:
- ECID
- CPID (Chip ID)
- BDID (Board ID)
- SRTG (نسخه iBoot)

با تطبیق CPID و BDID با جدول IRECV_DEVICES در pymobiledevice3، ProductType، نام دستگاه و Hardware Model تعیین می‌شود.

این مسیر عمداً از کلاس IRecv استفاده نمی‌کند؛ اسکنر فقط USB descriptor را می‌خواند و هیچ فرمان iBoot، reboot، reset، تغییر auto-boot یا ارسال payload انجام نمی‌دهد.

در Recovery/DFU، IMEI، Sales Region و ظرفیت حافظه از Serial Descriptor قابل دریافت نیستند و خالی می‌مانند.

## Activation Lock

Activation Lock ممکن است دسترسی Lockdown به بعضی فیلدها را محدود کند. دیده‌شدن دستگاه در usbmux به معنی دسترسی به تمام اطلاعات نیست. این موضوع باید روی برد iCloud Locked واقعی، پس از Restore و در حالت Setup Assistant آزمایش شود. تا پیش از آن، استخراج IMEI/Region/Capacity تضمین‌شده تلقی نمی‌شود.

## پیش‌نیاز Windows

Normal Mode به Apple Mobile Device Service وابسته است. Setup Wizard ابتدا وضعیت سرویس را بررسی می‌کند و در صورت نبودن یا متوقف‌بودن، بدون درخواست دستی فرایند آماده‌سازی را آغاز می‌کند؛ تأیید UAC ویندوز همچنان لازم است. اگر WinGet موجود نباشد، تلاش می‌کند App Installer رسمی مایکروسافت را از https://aka.ms/getwinget دریافت و برای کاربر ثبت کند؛ سپس بسته Apple.AppleMobileDeviceSupport را پس از بررسی Publisher نصب می‌کند. عملیات لازم از طریق UAC انجام می‌شود.

PyUSB و libusb همراه برنامه بسته‌بندی می‌شوند، اما DLL سطح پایین libusb جایگزین Kernel Driver نیست. برای برخی دستگاه‌های Recovery/DFU ممکن است WinUSB/libusbK لازم باشد؛ در نسخه فعلی این درایورها به‌صورت خودکار تغییر نمی‌کنند تا شناسایی دستگاه در 3uTools مختل نشود.

## سخت‌افزار و حریم خصوصی

آزمون‌های الزامی:
1. آیفون عادی در Normal Mode.
2. برد iCloud Locked پس از Restore.
3. بررسی دسترسی بدون Pairing به IMEI، Region، Serial و TotalDiskCapacity.
4. Recovery و DFU روی برد آزمایشی؛ بررسی ECID/CPID/BDID و عدم تداخل با 3uTools.

IMEI، Serial، UDID و ECID در گزارش‌های عیب‌یابی ماسک می‌شوند. اطلاعات کامل فقط در دیتابیس محلی نگهداری می‌شوند؛ دیتابیس عملیاتی یا رکورد واقعی هرگز نباید وارد Git شود.
