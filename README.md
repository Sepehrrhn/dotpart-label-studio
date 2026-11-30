# Dotpart Label Studio

نرم‌افزار مستقل ویندوزی دات‌پارت برای شناسایی اطلاعات برد آیفون، مدیریت رکوردها، طراحی قالب‌های لیبل و چاپ.

## اصل استقلال

- هیچ وابستگی اجرایی به 3uTools ندارد.
- Python و کتابخانه‌ها در نسخه انتشار همراه برنامه بسته‌بندی می‌شوند.
- اطلاعات در SQLite محلی نگهداری می‌شود.
- اینترنت فقط برای نصب اولیه پیش‌نیازهای رسمی ویندوز/اپل یا دریافت به‌روزرسانی اختیاری لازم می‌شود؛ عملیات روزمره آفلاین است.

## وضعیت توسعه

نسخه فعلی یک اسکلت اجرایی برای مرحله اول است: Setup Wizard، بررسی سرویس USB اپل، شناسایی اولیه از طریق usbmux/Lockdown، نرمال‌سازی اطلاعات و ابزار Device Doctor. هنوز نسخه نصب‌شدنی نهایی یا تشخیص تأییدشده روی برد iCloud Locked نیست.

## فناوری‌ها

- Python 3.11+
- PySide6
- pymobiledevice3
- libusb-package (DLL for the low-level USB path; does not itself install a Windows kernel driver)
- SQLite (کتابخانه استاندارد Python)
- openpyxl و Segno برای مراحل بعدی

## محیط توسعه

روی Windows 10/11 x64:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

اجرای برنامه:

```powershell
dotpart-label-studio
```

اجرای Setup Wizard:

```powershell
dotpart-setup
```

اجرای ابزار تشخیص و گزارش امن:

```powershell
dotpart-device-doctor --json
```

## آزمون‌ها

```powershell
pytest
ruff check .
```

## نصب پیش‌نیاز USB

در ویندوز، `pymobiledevice3` برای Normal Mode به Apple Mobile Device Service نیاز دارد. Setup Wizard وضعیت این سرویس را بررسی می‌کند و در صورت نبودن، نصب خودکار Apple Mobile Device Support را از مسیر Windows Package Manager یا نصب‌کننده کلاسیک رسمی Apple امتحان می‌کند. پس از نصب، سرویس را دوباره بررسی می‌کند.

برای Recovery/DFU وضعیت متفاوت است: کتابخانه به libusb و درایور سازگار WinUSB نیاز دارد. تغییر درایور Apple بدون تست ممکن است با 3uTools تداخل ایجاد کند؛ بنابراین در نسخه اولیه درایور دستگاه به‌صورت کورکورانه تغییر داده نمی‌شود. جزئیات در `docs/DEVICE-DETECTION-STRATEGY.md` آمده است.

## نکته مجوز

`pymobiledevice3` با مجوز GPL-3.0-or-later منتشر شده است. این ریپو نیز فعلاً با همین مجوز تنظیم شده تا استفاده از آن به‌عنوان وابستگی داخل برنامه با انتخاب مجوز سازگار انجام شود. پیش از هرگونه توزیع بیرونی یا بسته‌بندی تجاری، وضعیت مجوز تمام وابستگی‌ها باید بازبینی شود.

## داده‌های ممنوع در Git

هیچ IMEI، Serial، UDID، ECID، فایل دیتابیس عملیاتی، فایل IPSW یا نسخه پشتیبان واقعی را Commit نکنید. `.gitignore` این مسیرها را حذف می‌کند.

## ساخت خروجی ویندوز

روی ماشین توسعه Windows 10/11 x64 و با Python 3.11 و PyInstaller:

```powershell
.\scripts\build_windows.ps1
```

خروجی پوشه‌ای در `dist\DotpartLabelStudio` قرار می‌گیرد. سپس فایل `installer\DotpartLabelStudio.iss` را با Inno Setup 6 کامپایل کنید تا `Setup.exe` ساخته شود. فایل اجرایی و کتابخانه‌ها برای کاربر نهایی بسته‌بندی می‌شوند؛ Python روی سیستم مقصد لازم نیست.

داده‌های واقعی کاربر در `%LOCALAPPDATA%\Dotpart\Label Studio` ذخیره می‌شوند، نه کنار EXE؛ در نتیجه به‌روزرسانی برنامه بانک اطلاعاتی را حذف نمی‌کند.
