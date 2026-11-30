# Dotpart Label Studio

نرم‌افزار مستقل ویندوزی دات‌پارت برای شناسایی اطلاعات برد آیفون، مدیریت رکوردها، طراحی قالب‌های لیبل و چاپ.

## اصل استقلال

- هیچ وابستگی اجرایی به 3uTools ندارد.
- Python و کتابخانه‌ها در نسخه انتشار همراه برنامه بسته‌بندی می‌شوند.
- اطلاعات در SQLite محلی نگهداری می‌شود.
- عملیات روزمره آفلاین است؛ اینترنت فقط برای نصب پیش‌نیاز رسمی Apple در اولین راه‌اندازی یا دریافت به‌روزرسانی اختیاری لازم می‌شود.

## وضعیت توسعه

نسخه فعلی شامل Setup Wizard، بررسی سرویس USB اپل، شناسایی اولیه Normal Mode بدون Pairing خودکار، اسکنر خواندنی Recovery/DFU، نرمال‌سازی اطلاعات و ابزار Device Doctor است.

هنوز نسخه نصب‌شدنی نهایی یا تشخیص تأییدشده روی برد iCloud Locked نیست. IMEI، Region و Capacity فقط پس از تست روی برد واقعی قابل تأیید خواهند بود.

## فناوری‌ها

- Python 3.11+
- PySide6
- pymobiledevice3
- PyUSB و libusb-package
- SQLite (کتابخانه استاندارد Python)
- openpyxl و Segno برای مراحل بعدی

## اجرای ابزار تشخیص

در محیط توسعه Windows 10/11 x64:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
dotpart-device-doctor --json
```

گزارش JSON شناسه‌های منحصربه‌فرد را ماسک می‌کند.

## پیش‌نیاز USB

Normal Mode به Apple Mobile Device Service وابسته است. Setup Wizard وضعیت این سرویس را بررسی می‌کند و در صورت نیاز نصب خودکار Apple Mobile Device Support را امتحان می‌کند.

Recovery/DFU از PyUSB و libusb برای خواندن USB descriptorها استفاده می‌کند. ممکن است درایور WinUSB یا libusbK لازم باشد؛ این نسخه تا قبل از آزمون واقعی و ساخت Rollback امن، درایور Apple را تغییر نمی‌دهد.

جزئیات فنی در `docs/DEVICE-DETECTION-STRATEGY.md` آمده است.

## مجوز

`pymobiledevice3` با مجوز GPL-3.0-or-later منتشر شده است. این ریپو نیز فعلاً با همین مجوز تنظیم شده است. پیش از هرگونه توزیع بیرونی یا بسته‌بندی تجاری، وضعیت مجوز تمام وابستگی‌ها باید بازبینی شود.

## داده‌های ممنوع در Git

هیچ IMEI، Serial، UDID، ECID، فایل دیتابیس عملیاتی، فایل IPSW یا نسخه پشتیبان واقعی را Commit نکنید. فایل `.gitignore` این مسیرها را حذف می‌کند.

## ساخت نسخه Windows

روی ماشین Build با Windows 10/11 x64 و Python 3.11:

```powershell
.\scripts\build_windows.ps1
```

خروجی پوشه‌ای در `dist\DotpartLabelStudio` قرار می‌گیرد. سپس فایل `installer\DotpartLabelStudio.iss` را با Inno Setup 6 کامپایل کنید.

داده‌های کاربر در `%LOCALAPPDATA%\Dotpart\Label Studio` نگهداری می‌شوند، نه کنار EXE؛ در نتیجه به‌روزرسانی برنامه بانک اطلاعاتی را حذف نمی‌کند.
