# وضعیت ساخت — 0.1.0-dev

## پیاده‌سازی‌شده

### تشخیص سخت‌افزار
- Normal Mode از طریق pymobiledevice3/usbmux/Lockdown.
- Pairing خودکار خاموش؛ هیچ تلاش برای Trust یا ایجاد Pair Record انجام نمی‌شود.
- پایش اتصال و جداسازی USB؛ با اتصال برد جدید، اسکن به‌صورت خودکار آغاز می‌شود.
- اسکن خواندنی Recovery/DFU با PyUSB/libusb-package و طبقه‌بندی Product IDهای اپل.
- استخراج ECID، CPID، BDID و تطبیق با جدول IRECV_DEVICES.
- نرمال‌سازی اطلاعات Lockdown و ماسک شناسه‌ها در گزارش تشخیصی.
- پنل گرافیکی شناسایی و ثبت رکورد در موجودی.
- پایش اتصال و جداسازی USB هر ۲٫۵ ثانیه با Probe سبک usbmux/libusb؛ اسکن کامل فقط هنگام تغییر واقعی اتصال انجام می‌شود و polling هیچ Lockdown یا Pairing اجرا نمی‌کند.
- جلوگیری از ثبت مجدد برد با IMEI/Serial/ECID تکراری.

### Setup
- Setup Wizard برای بررسی وضعیت Apple Mobile Device Service و آغاز خودکار نصب/فعال‌سازی در صورت نبودن یا متوقف‌بودن سرویس.
- راه‌اندازی WinGet از App Installer رسمی مایکروسافت در صورت نبودن.
- بررسی ناشر بسته Apple Mobile Device Support پیش از نصب.
- اجرای عملیات سیستمی از طریق UAC.
- عدم تغییر خودکار Kernel Driver برای جلوگیری از تداخل احتمالی با 3uTools.

### موجودی
- SQLite محلی با schema migration و BoardRepository.
- شناسه خودکار DP-، جستجو، CRUD و ظرفیت تجاری تأییدشده.
- جداسازی ظرفیت تجاری از بایت خام گزارش‌شده توسط دستگاه.
- ویرایش دستی نام دستگاه، مدل، Part Number، Region، IMEIها، Serial، ECID، وضعیت و توضیحات.
- ورود و خروج CSV/Excel با حفظ شناسه‌ها به‌صورت متن و رد سطرهای تکراری.

### طراح لیبل و چاپ
- قالب JSON نسخه‌بندی‌شده و نگهداری دارایی‌های تصویر به‌صورت قابل‌حمل.
- ویرایشگر بصری با Drag & Drop و مشخصات میلی‌متری.
- متن متغیر، مستطیل، خط، تصویر/لوگو، QR و Barcode.
- قالب پیش‌فرض ۳۰×۲۰ میلی‌متر دات‌پارت.
- انتخاب گروهی بردها از موجودی و تولید PDF چندصفحه‌ای.
- چاپ مستقیم با Qt PrintSupport از همان Renderer.
- چیدمان A4/A5/Letter/Legal و صفحه سفارشی با حاشیه، gap، ردیف و ستون.
- برگه کالیبراسیون ۱۰۰ میلی‌متری.
- پروفایل چاپگر با Scale X/Y و Offset X/Y و اعمال اصلاح در چاپ مستقیم.

### مهندسی و CI
- CI برای compile، pytest و Ruff.
- CI ویندوز برای PyInstaller، Inno Setup و Artifact.
- خروجی Portable ZIP و Setup EXE در Workflow تعریف شده‌اند.

## محدودیت‌ها / باقی‌مانده

- تست روی برد فیزیکی iCloud Locked پس از Restore.
- تأیید دسترسی واقعی به IMEI / Region / Capacity در وضعیت Activation Lock.
- تست Recovery/DFU روی Windows با درایور فعلی سیستم.
- درایور WinUSB یا libusbK عمداً تغییر نمی‌کند تا مسیر بازگشت امن طراحی شود.
- آزمایش نصب خودکار App Installer و Apple Mobile Device Support روی Windows تمیز.
- آزمایش Setup.exe و Portable ZIP روی Windows واقعی.
- چاپ کالیبراسیون با HP LaserJet، تنظیم پروفایل و چاپ دسته‌ای واقعی.
- بررسی QR/Barcode با اسکنر واقعی و آزمون فونت‌های فارسی روی لیبل کوچک.
- امضای دیجیتال فایل اجرایی و Setup برای انتشار عمومی.

## تست سخت‌افزاری مورد انتظار

1. Windows 10/11 x64 با سرویس Apple Mobile Device.
2. آیفون عادی در Normal Mode.
3. برد iCloud Locked پس از Restore و توقف در Activation Lock.
4. اجرای Device Doctor و بررسی فیلدهای قابل‌دسترسی بدون Pairing.
5. Recovery/DFU روی برد آزمایشی و بررسی اینکه 3uTools بعد از اسکن همچنان دستگاه را می‌بیند.
6. چاپ برگه ۱۰۰ میلی‌متری با HP در Actual Size و اندازه‌گیری افقی/عمودی.
7. ذخیره پروفایل چاپگر و چاپ چند برچسب A4 با بررسی اسکن‌پذیری QR/Barcode.

## وضعیت اعتبارسنجی

- آزمون‌های واحد و lint در CI روی نسخه‌های اخیر اجرا شده‌اند؛ نتیجه آخرین Commit باید از GitHub Actions تأیید شود.
- ساخت Windows در CI تا دریافت نتیجه سبز نهایی تأییدشده نیست.
- USB، GUI، نصب‌کننده و چاپگر روی سخت‌افزار واقعی هنوز آزمایش نشده‌اند.
