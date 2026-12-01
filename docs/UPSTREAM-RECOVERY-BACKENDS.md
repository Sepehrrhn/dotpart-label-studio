# بررسی پروژه‌های متن‌باز تشخیص iPhone / Recovery / DFU

تاریخ بررسی: 2026-12-01

## نتیجه اجرایی

هیچ پروژهٔ بررسی‌شده‌ای تمام نیازهای Dotpart Label Studio را یک‌جا پوشش نمی‌دهد: تشخیص برد، ثبت موجودی، طراحی لیبل فارسی، چاپ و مدیریت پروفایل پرینتر. بهتر است برنامهٔ دسکتاپ، دیتابیس و طراح چاپ دات‌پارت اختصاصی باقی بمانند و برای هر روش اتصال یک Backend جداگانه داشته باشیم.

برای Recovery/DFU، بهترین مرجع فنی و گزینهٔ بالقوهٔ Backend بومی، پروژهٔ رسمی `libimobiledevice/libirecovery` است. در نسخهٔ فعلی از جدول دستگاه‌های `pymobiledevice3` استفاده می‌کنیم و مسیر خواندن Descriptor را با الگوی ویندوزی libirecovery مقاوم کرده‌ایم. ادغام DLL بومی libirecovery را پس از عبور از آزمون‌های سخت‌افزاری و بررسی بسته‌بندی انجام می‌دهیم؛ تعویض درایور USB ویندوز به‌صورت خودکار جزو این طرح نیست.

## پروژه‌های بررسی‌شده

| پروژه | پوشش | ارزیابی برای Dotpart |
|---|---|---|
| [libirecovery](https://github.com/libimobiledevice/libirecovery) | کتابخانه و ابزار C برای ارتباط USB با iBoot/iBSS، حالت‌های Recovery/DFU و اطلاعات دستگاه؛ پشتیبانی از Windows/macOS/Linux؛ جدول داخلی مدل‌ها | بهترین Backend مرجع برای Recovery/DFU. استفاده از DLL یا اجرای ابزار CLI می‌تواند در مرحلهٔ بعد جایگزین/مکمل PyUSB شود. |
| [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) | پیاده‌سازی Python برای پروتکل‌ها و سرویس‌های iOS؛ کشف usbmux/Lockdown؛ جدول `IRECV_DEVICES` در پروژه | برای Normal Mode و تطبیق CPID/BDID مناسب است و هم‌اکنون dependency اصلی ماست. برای خواندن خام Descriptor در Windows باید مسیر خاص خودمان را داشته باشیم. |
| [irecovery-rs](https://github.com/doivedau/irecovery-rs) | پیاده‌سازی Rust از بخش شناسایی libirecovery؛ parser رشتهٔ iBoot، طبقه‌بندی USB و پایگاه دادهٔ مدل‌ها؛ بدون I/O USB | مرجع مفید برای آزمون parser و پوشش مدل‌هاست، اما خودش به دستگاه وصل نمی‌شود و Backend قابل استفادهٔ مستقیم برای برنامهٔ Python نیست. |
| [XiTools](https://github.com/Biteapps/XiTools) | ابزار کوچک Windows با Tkinter؛ استفاده از ابزارهای باینری libimobiledevice مانند `irecovery.exe` و `idevice*` | نمونهٔ الهام‌بخش برای بسته‌بندی CLI است؛ حجم پروژه و تاریخچهٔ محدود آن برای استفاده به‌عنوان Codebase اصلی کافی نیست. |

## تشخیص خطای فعلی

در PyUSB، ویژگی `device.serial_number` از `usb.util.get_string()` عبور می‌کند. اگر `device.langids` خالی باشد، این تابع قبل از درخواست رشتهٔ واقعی با `ValueError` متوقف می‌شود.

پیاده‌سازی Windows در libirecovery برای گرفتن رشتهٔ iBoot از یک USB control transfer خام استفاده می‌کند: درخواست `GET_DESCRIPTOR` با نوع String و `wIndex=0`. این مسیر LANGID را از پیش فهرست نمی‌کند. نسخهٔ 0.2.3 همین الگو را در تابع خواندنی `read_irecv_serial_descriptor()` پیاده‌سازی می‌کند:
- استفاده از `iSerialNumber` فقط به‌عنوان index رشته در Device Descriptor.
- ارسال درخواست استاندارد USB با `bmRequestType=0x80`، `bRequest=0x06` و `wIndex=0`.
- اعتبارسنجی نوع، طول و اندازهٔ زوج Descriptor.
- تکرار محدود درخواست برای خطای گذرا.
- حفظ تشخیص Recovery/DFU حتی در صورت در دسترس نبودن رشته.
- عدم Claim رابط USB و عدم ارسال فرمان iBoot، payload یا فرمان تغییر Firmware.

این پیاده‌سازی فقط بر اساس مسیر خواندن Descriptor است؛ موفقیت واقعی آن روی سخت‌افزار ویندوز تا تکرار آزمون iPhone 12 Pro تأییدشده محسوب نمی‌شود.

## طرح Backend پیشنهادی

1. **NormalBackend**: نگه‌داشتن `pymobiledevice3` و `usbmux/Lockdown`. Pairing همچنان فقط با اقدام صریح کاربر.
2. **RecoveryBackend فعلی**: تشخیص Product ID با PyUSB/libusb و خواندن رشته با درخواست خام Descriptor. این مسیر ساده، سبک و خواندنی است.
3. **RecoveryBackend native آینده**: wrapper باریک Python برای API رسمی libirecovery یا اجرای امن `irecovery -q` فقط برای query. اطلاعات خروجی باید به مدل داخلی `DetectedDevice` normalize شود.
4. **Fallback**: اگر Backend native load نشود یا USB access توسط Backend/driver در اختیار دیگری باشد، نتیجهٔ تشخیص Product ID حفظ شود و علت عدم دسترسی به اطلاعات فنی گزارش شود.
5. **Driver policy**: تغییر Apple USB Kernel Driver، نصب WinUSB/libusbK یا قطع‌کردن Apple Mobile Device Service خودکار انجام نشود. ابتدا روی ویندوز واقعی و کنار 3uTools، مسیر بازگشت باید آزمایش شود.
6. **Device profiles**: یک منبع canonical انتخاب شود؛ ترجیحاً جدول رسمی libirecovery یا جدول pymobiledevice3. دو جدول هم‌زمان بدون تست سازگاری و provenance مستقل نگهداری نشوند.

## تصمیم

- Codebase اصلی جدید را از XiTools یا پروژهٔ Rust fork نمی‌کنیم.
- UI، SQLite، قالب‌ها و چاپ Dotpart مستقل می‌مانند.
- در نسخهٔ 0.2.3 مسیر LANGID فعلی با روش خامی که در libirecovery استفاده می‌شود اصلاح شده است.
- پس از تأیید سخت‌افزاری مسیر جدید، ادغام DLL رسمی libirecovery به‌عنوان Backend مستقل بررسی می‌شود؛ این کار از بازنویسی مجدد پروتکل iBoot جلوگیری می‌کند و سطح ریسک کد اختصاصی را کاهش می‌دهد.
