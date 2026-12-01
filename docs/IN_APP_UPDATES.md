# به‌روزرسانی درون‌برنامه‌ای Dotpart Label Studio

## معماری

کلاینت هیچ دسترسی GitHub، توکن یا رمز عبوری ندارد. مخزن کد عمومی است و نسخهٔ پایدار از فایل \`stable.json\` در آخرین GitHub Release عمومی خوانده می‌شود:

- فید پایدار: \`https://github.com/Sepehrrhn/dotpart-label-studio/releases/latest/download/stable.json\`
- الگوی فایل نصب: \`https://github.com/Sepehrrhn/dotpart-label-studio/releases/download/v{version}/DotpartLabelStudio-Setup-{version}-x64.exe\`

ساختار فید:

\`\`\`json
{
  "schema_version": 1,
  "app_id": "{B1E4A5CD-7D9D-4DF1-83FD-3C2E8B4F779A}",
  "app_name": "Dotpart Label Studio",
  "channel": "stable",
  "version": "0.2.3",
  "published_at": "2026-12-01T10:00:00Z",
  "release_notes": "Release notes",
  "installer": {
    "filename": "DotpartLabelStudio-Setup-0.2.3-x64.exe",
    "url": "https://github.com/Sepehrrhn/dotpart-label-studio/releases/download/v0.2.3/DotpartLabelStudio-Setup-0.2.3-x64.exe",
    "sha256": "<64 hexadecimal characters>",
    "size_bytes": 78000000
  }
}
\`\`\`

کلاینت AppId، نام محصول، کانال، نسخهٔ عددی، نام فایل، اندازه، SHA-256 و مسیر دقیق asset را کنترل می‌کند. مسیر فید و فایل نصب باید به GitHub Releases همین مخزن اشاره کنند. دانلود GitHub با تغییرمسیر انجام می‌شود؛ مقصد تغییرمسیر پیش از دنبال‌شدن بررسی می‌شود و فقط \`github.com\` با مسیر مجاز Release و دو میزبان \`release-assets.githubusercontent.com\` و \`objects.githubusercontent.com\` برای دریافت فایل پذیرفته می‌شوند. ارتباط HTTPS اجباری است. فید حداکثر ۵۱۲ کیلوبایت و فایل نصب‌کننده حداکثر ۲۵۰ مگابایت پذیرفته می‌شود.

SHA-256 تمامیت فایل دانلودشده را نسبت به مقداری که از فید HTTPS دریافت شده کنترل می‌کند. این کنترل جایگزین امضای رمزنگاری‌شدهٔ مستقل فید یا امضای Authenticode برنامه نیست؛ امضای دیجیتال ناشر هنوز برای انتشار عمومی باقی مانده است. محافظت حساب GitHub و محدودیت دسترسی نوشتن به Releaseها همچنان بخش مهم زنجیره اعتماد هستند.

## تجربه کاربر

1. حدود ۳٫۵ ثانیه پس از شروع برنامه، بررسی نسخه به‌صورت پس‌زمینه انجام می‌شود.
2. در صورت وجود نسخه جدید، متن دکمه سربرگ به «نسخه جدید x.y.z» تغییر می‌کند.
3. کلیک کاربر روی دکمه، پنجره وضعیت و نوار پیشرفت را باز می‌کند و دانلود را شروع می‌کند؛ نصب بدون کلیک تأییدی دوم انجام می‌شود.
4. فایل ابتدا با نام موقت \`.part\` نوشته می‌شود و فقط پس از تطبیق طول و SHA-256 به نام نهایی تغییر می‌کند.
5. Helper جداگانه PowerShell منتظر بسته‌شدن PID برنامه می‌ماند، نصب‌کننده را با همان مسیر نصب و حالت بی‌صدا اجرا می‌کند و پس از بررسی فایل اجرایی، برنامه را دوباره اجرا می‌کند.
6. گزارش عملیات در \`%LOCALAPPDATA%\\Dotpart\\Label Studio\\logs\\in-app-update.log\` نوشته می‌شود.

نصب‌کننده کامل استفاده شده تا هر نسخه بتواند مستقل از نسخه پایه به‌روزرسانی شود. با این انتخاب حجم دانلود حدود حجم Setup کامل خواهد بود؛ مزیت آن سادگی و حذف زنجیره پیچیده بسته‌های تفاضلی است.

## تولید بسته فید در CI

پس از ساخت Setup در ویندوز:

\`\`\`powershell
.\\scripts\\Create-UpdateFeed.ps1 \`
  -Version "0.2.3" \`
  -InstallerPath "release\\DotpartLabelStudio-Setup-0.2.3-x64.exe" \`
  -OutputRoot "release\\DotpartLabelStudio-UpdateFeed"
Compress-Archive \`
  -Path "release\\DotpartLabelStudio-UpdateFeed\\*" \`
  -DestinationPath "release\\DotpartLabelStudio-UpdateFeed.zip" \`
  -CompressionLevel Optimal -Force
\`\`\`

GitHub Actions نسخه را مستقیماً از \`pyproject.toml\` می‌خواند، فید را با آدرس asset همان tag تولید می‌کند و \`stable.json\` و نصب‌کننده را به Release عمومی همان نسخه پیوست می‌کند. این فرایند برای نسخه‌های بعدی نیز از شماره نسخه پروژه استفاده می‌کند و دیگر به بارگذاری دستی در WordPress یا نگهداری رمز هاست نیاز ندارد.

## انتشار نسخه جدید

برای هر انتشار پایدار، شماره نسخه در \`pyproject.toml\` را افزایش دهید و همان نسخه را با tag هم‌نام با پیشوند \`v\` منتشر کنید؛ برای نمونه \`0.2.4\` و \`v0.2.4\`. Workflow انتشار بررسی می‌کند که نسخه tag با نسخه برنامه برابر باشد. سپس فایل نصب، manifest و assetها را می‌سازد و Release را منتشر می‌کند.

پس از انتشار موفق، GitHub مسیر ثابت زیر را به آخرین Release پایدار هدایت می‌کند:

\`https://github.com/Sepehrrhn/dotpart-label-studio/releases/latest/download/stable.json\`

فایل \`stable.json\` در Release حاوی URL نسخه‌دار همان نصب‌کننده است. بنابراین updater از یک فید ثابت، نسخه جدید را می‌شناسد و نصب‌کننده دقیقاً همان نسخه را دانلود می‌کند. Releaseهای Draft و Pre-release برای کانال stable در نظر گرفته نشده‌اند.

## انتقال از نسخه فعلی

نصب فعلی کاربر ۰.۲.۲ است و آن نسخه هیچ رابط بررسی/نصب درون‌برنامه‌ای ندارد. بنابراین یک بار باید ZIP تفاضلی \`0.2.2-to-0.2.3\` را با اسکریپت قبلی اجرا کرد. Workflow انتشار نسخه ۰.۲.۳ همچنین بستهٔ گذار از ۰.۱.۰ را حفظ می‌کند. پس از نصب ۰.۲.۳ و انتشار اولین Release عمومی پایدار، نسخه‌های بعدی از داخل خود برنامه به‌روزرسانی می‌شوند.

## تست‌ها و محدودیت‌ها

- تست‌های واحد manifest معتبر/نامعتبر، ترتیب نسخه‌ها، رد میزبان نامعتبر، کنترل مسیر دقیق GitHub Release، کنترل مقصد تغییرمسیر، اندازه و SHA-256 دانلود و حذف فایل ناقص را پوشش می‌دهند.
- CI اسکریپت‌های PowerShell را Parse می‌کند و برنامه را در Windows بسته‌بندی می‌کند.
- آزمون end-to-end با Release واقعی و نصب/راه‌اندازی مجدد روی رایانه کاربر باید پس از اولین انتشار عمومی انجام شود.
- در صورت آفلاین بودن یا خطای سرور، برنامه به کار عادی ادامه می‌دهد و بررسی مجدد از دکمه سربرگ امکان‌پذیر است.
- این به‌روزرسانی فقط نسخه پایدار را می‌گیرد؛ کانال آزمایشی/بتا هنوز تعریف نشده است.
