# REGNARIS Development Laps

## فاز آماده‌سازی

این فاز زیرساختی است و جزو دورهای توسعه/کیفیت نقشه محسوب نمی‌شود.

### وضعیت آغاز
- دستور کار بر اساس درخواست کاربر در 2026-12-21 ثبت شد.
- فایل LAPS.md در شاخه اصلی `main` وجود نداشت؛ نسخه فعال و مفصل در شاخه `agent/victoria-visual-quality` خوانده شد.
- شاخه کاری مستقل: `agent/environment-preparation`، ساخته‌شده از `main`.
- `git status` محلی از طریق اتصال GitHub در دسترس نیست؛ شاخه تازه از main ساخته شد و تغییرات فقط به‌صورت commitهای جداگانه روی همین شاخه اعمال شدند.
- آخرین runهای مخزن بررسی شدند؛ run فعال باقی‌مانده‌ای مشاهده نشد. آخرین regional preview روی شاخه victoria موفق بود؛ global renders در همان موج به‌صورت شرطی Skip شدند.

### بازبینی Workflowها
- در main: `ci.yml`, `license-smoke-apk.yml`, `regional-preview.yml`.
- در شاخه کاری قبلی نقشه: علاوه بر موارد بالا، `blender-geometry-smoke.yml`, `global-natural-map-renders.yml`, `global-unity-world-renders.yml`.
- ابزارهای فعلی: Python 3.12 و کتابخانه‌های geodata (NumPy, Rasterio, Fiona, boto3)؛ Unity 6.7.0f1 و GameCI برای تست/ساخت؛ Blender برای تولید/اعتبارسنجی mesh و FBX/GLB؛ FFmpeg/ffprobe برای ویدیو؛ ImageMagick برای ابعاد/بازبینی تصاویر؛ OpenCV, Pillow, scikit-image, LPIPS, PyTorch برای سنجش تصویر؛ Trimesh و PyMeshLab برای هندسه؛ glTF Validator و gltf-transform برای اعتبارسنجی GLB.
- اختلاف مهم: workflowهای شاخه victoria نصب ابزار گرافیکی را در setup.sh انجام می‌دادند، اما این فایل و workflowهای کامل آن شاخه هنوز در main نبودند. Workflowهای مخصوص نقشه در این فاز به‌صورت عمدی از شاخهٔ victoria به main منتقل نشدند، چون آن شاخه 319 commit جلوتر از main است و ادغام آن از محدودهٔ آماده‌سازی ابزارها خارج است.
- تصمیم: ابزارهای حجیم Blender/torch/graphics در محیط کامل مشترک تعریف شوند؛ مسیر CI پایه از composite action واحد استفاده کند. Workflowهای نقشهٔ اختصاصی victoria به main منتقل نشدند، چون شامل 319 commit جلوتر از main هستند و انتقالشان از محدودهٔ فاز ابزارها خارج است.

### تغییرات این فاز
- ایجاد `setup.sh` در ریشه برای نصب و بررسی ابزارهای سیستم، کتابخانه‌های geodata و graphics و ابزارهای glTF.
- ایجاد `Tools/requirements/graphics.txt` با نسخه‌های پین‌شده برای بسته‌های گرافیکی Python.
- ایجاد `Tools/doctor.sh` برای بررسی نسخه‌ها، import کتابخانه‌ها، ساخت نمونهٔ Blender، خروجی نمونهٔ FFmpeg/ImageMagick، ابزارهای glTF و اجرای تست/اعتبارسنجی پروژه.
- ایجاد `Tools/ci/blender_doctor.py` برای تولید نمونهٔ واقعی BLEND و GLB.
- ایجاد composite action مشترک در `.github/actions/regnaris-toolchain/action.yml`.
- ایجاد workflow مستقل `.github/workflows/environment-doctor.yml` برای اجرای doctor روی push تمام شاخه‌ها؛ PRها نیز از مسیر CI اصلی doctor را اجرا می‌کنند.
- به‌روزرسانی CI اصلی برای استفاده از composite action و اجرای doctor.
- ایجاد `REPO_MAP.md`؛ ساختار پوشه‌ها مستند شد.
- هیچ فایل Assets، RGHT، ProjectSettings یا Packages جابه‌جا/حذف/تغییر داده نشد. فایل باینری ابزار، رندر یا ویدیو به Git اضافه نشد. ابزار حذف نشد؛ ابزار اضافی اثبات‌شده‌ای شناسایی نشد.

### محدودیت‌ها و موارد تأییدنشده
- نسخه‌های Python، بسته‌های geodata و graphics، ابزارهای npm و بسته‌های اصلی سیستم Ubuntu (Blender 4.0.2، FFmpeg 6.1.1، ImageMagick 6.9.12، Node.js 18.19.1 و npm 9.2.0) پین شده‌اند. image runner با برچسب `ubuntu-24.04` انتخاب می‌شود و نسخهٔ ایمیج میزبانی‌شده را GitHub کنترل می‌کند.
- Workflowهای victoria هنوز در شاخهٔ جداگانه‌اند و این PR آن‌ها را به main منتقل نمی‌کند؛ تغییرات ابزار در این شاخه از هر شاخه‌ای که این commitها را دریافت کند قابل استفاده است.
- Workflow مربوط به Unity license smoke و ساخت APK به‌دلیل شرط `[license-smoke]` و نیاز به Unity credentials، در بررسی عادی اجرا نشده است. Workflow منطقه‌ای نیز شرط `[regional-preview]` یا dispatch دارد؛ هنوز اجرای جدید آن در این PR انجام نشده است.
- نصب کامل محلی/روی دستگاه کاربر انجام نشده؛ فقط CI می‌تواند محیط runner را بسازد و آزمایش کند.

### ادامهٔ کار نقشه
پس از اتمام فاز آماده‌سازی، به کار اصلی نقشه در شاخه `agent/victoria-visual-quality` برمی‌گردیم. آخرین وضعیت ثبت‌شده: Mission Lap 010، بهبود جزئیات متریال زمین (A/B) در حال انجام؛ هنوز تأیید بصری نهایی و تست واقعی موبایل لازم است.

### پیگیری CI و وضعیت پایان فاز (2026-12-21)
- PR شماره 1 ساخته شد: https://github.com/gackiston-create/Crown-Thrones/pull/1
- اولین اجراهای doctor شکست خوردند؛ لاگ نشان داد `actions/checkout` برای SHA مستقیم commit از remote ref خطای `couldn't find remote ref` گرفت، پیش از نصب هر ابزاری. این شکست‌ها تست ابزار محسوب نمی‌شوند.
- بررسی دقیق لاگ نشان داد GitHub repository از الگوریتم SHA-256 برای شناسهٔ Git استفاده می‌کند، درحالی‌که `actions/checkout@v4` با Git کلاینت SHA-1 runner ناسازگار بود (`mismatched algorithms: client sha1; server sha256`). راه‌حل: دریافت tarball همان commit از GitHub API به‌جای checkout گیت؛ این روش در CI و doctor موفق شد.
- در ابتدا `GITHUB_API_URL` در shell محیط موجود نبود و backslashهای ادامهٔ خط نیز دوبل بودند؛ URL به `https://api.github.com` اصلاح و ادامه‌خط‌ها تصحیح شدند.
- در لاگ Blender، هشدار اختیاری نبودن کتابخانهٔ Draco دیده شد؛ خروجی BLEND/GLB با موفقیت تولید شد و اعتبارسنجی glTF و gltf-transform سبز بود. فشرده‌سازی Draco در این smoke test استفاده نمی‌شود.
- runهای marker-gated مربوط به Unity license smoke، ساخت APK، تولید جهانی و previewهای سنگین در این PR اجرا نشده‌اند؛ این‌ها با runهای عادی CI قابل اثبات نیستند و برای تأیید به اجرای workflowهای مربوط با شرایط/دسترسی مناسب نیاز دارند.

### تأیید نهایی فاز آماده‌سازی (2026-12-21)
- `Tools/doctor.sh` روی GitHub Actions موفق شد: run `50773183162`، commit `dbd2cca41727bd4760e5fb0a9b7168c0e9ec39a3b92cd53382bd6ebf653288a2`.
- CI اصلی موفق شد: run `50773186952`، همان commit. نصب ابزار مشترک، doctor، تست‌های geodata، اعتبارسنجی manifest، ساختار Unity و سیاست natural-only همگی PASS شدند.
- نسخه‌های پین‌شدهٔ apt نیز در همان setup اجرا شدند. doctor نمونهٔ Blender/BLEND/GLB ساخت؛ FFmpeg نمونهٔ ویدیو تولید کرد؛ ImageMagick تصویر را خواند؛ کتابخانه‌های Python وارد شدند؛ glTF Validator و gltf-transform PASS شدند.
- ابزارهای اصلی در `setup.sh` و یک composite action مشترک متمرکز شدند. CI و doctor از همان action استفاده می‌کنند؛ هر دو job از regional preview نیز به همین action متصل شدند. Action مسیر setup را از محل خودش پیدا می‌کند تا در root یا پوشهٔ project قابل استفاده باشد.
- Workflowهای قدیمی شکست‌خورده ناشی از checkout SHA-1/URL اشتباه بودند؛ بعد از اصلاح، CI و doctor سبز شدند. شکست‌های قدیمی مربوط به نسخه‌های قبل از اصلاح‌اند.
- Workflowهای license-smoke/APK و regional-preview به‌صورت marker-gated هستند و در این فاز روی main اجرا نشده‌اند؛ این دو مورد در گزارش نهایی به‌عنوان تأییدنشده باقی می‌مانند. Workflowهای global و Blender مخصوص شاخهٔ victoria نیز در شاخهٔ جداگانه‌اند.
- PR شمارهٔ 1 فقط شامل ابزارها، Workflowها و مستندات است؛ هیچ کد runtime نقشه، Assets یا دادهٔ RGHT تغییر نکرده است. ادغام فقط پس از بررسی وضعیت نهایی PR انجام می‌شود.
- نتیجه: doctor و CI اصلی تأیید شده‌اند؛ تأیید APK و preview منطقه‌ای هنوز انجام نشده است.


### تکمیل اجرای Workflowهای اصلی و بررسی APK (2026-12-21)
- PR شمارهٔ 1 با commit `7f59ff0a4c5bd7ab0ccc849e1458f998052cef1028f8c61c5dcd411fb4567c52` در main ادغام شد.
- CI اصلی و doctor روی commit ادغام‌شده موفق شدند: CI run `50774027711`، doctor run `50774027826`.
- regional preview روی main نیز کامل موفق شد: run `50774027690`؛ هر دو job تولید RGHT منطقه‌ای و رندر Unity، اعتبارسنجی تصاویر و آپلود خروجی‌ها PASS شدند.
- PR شمارهٔ 2 زیرساخت مشترک را بدون تغییر کد نقشه به شاخهٔ `agent/victoria-visual-quality` رساند و ادغام شد: commit `7dfe6ce7e74043ac24826deb56a0a0f5ae380b96cec158d61b24cb41806af9d7`. Doctor روی شاخهٔ نقشه PASS شد (run `50775008297`) و Blender Geometry Smoke نیز PASS شد (run `50775008941`).
- Global Natural Map و Global Unity World workflows به‌صورت شرطی Skip شدند؛ این‌ها تولید جهانی چندساعته و marker مخصوص خود را می‌خواهند و در این فاز عمداً فعال نشدند.
- اولین اجرای License Smoke APK run `50774027847` secrets لازم را پیدا کرد و Unity Android/IL2CPP build را تا مرحلهٔ Gradle رساند. به‌دلیل بیش از 15 دقیقه نبودِ تغییر در وضعیت مرحلهٔ سطح‌بالا، run لغو شد؛ لاگ بعد از لغو نشان داد build هنوز در حال پیشرفت بوده و به Gradle رسیده بود، پس این لغو به معنی خطای build نیست.
- اجرای دوم License Smoke با marker `[license-smoke]` دوباره آغاز می‌شود تا APK کامل شود. نتیجهٔ APK هنوز PASS محسوب نمی‌شود.
- helper موقت لغو run پس از استفاده حذف شد؛ در مخزن باقی نمی‌ماند.


### Android APK Gradle failure diagnosis and correction (2026-12-21)
- Unity Personal login succeeded and the Android/IL2CPP native build reached Gradle. Failure was specifically the Gradle plugin-marker lookup for `com.android.application:9.1.1`; Unity used Gradle 9.3.1 and its generated build failed before packaging. This was not a Unity credential or C# compile failure.
- Added `Assets/Plugins/Android/settingsTemplate.gradle` and its Unity .meta files. The template maps `com.android.application` and `com.android.library` directly to `com.android.tools.build:gradle:<version>`, preserving Google's Maven repository and Unity's required module placeholders.
- `CiBuild.PrepareForUnityBuildAutomation` enables this custom settings template through PlayerSettings for Android builds. No ProjectSettings or Packages file was modified.
- APK workflow completed successfully in run `50779459595` (commit `19dbf08b13a73238490f823fdfe10fee148f64d2fda4b2f12c586f10fd9c500a`). The run conclusion was `success`; the `REGNARIS-license-smoke-APK` artifact (artifact ID `17429496687`) was uploaded and confirmed not expired at verification time. Its archive size was 31,160,171 bytes and its expiry was 2027-01-20. The APK inside the archive was manually checked; this confirms a CI smoke APK, not a store-ready release.


## تکمیل مراحل ۱ تا ۳: حاکمیت مخزن و مستندات (2026-12-21)

- مرحلهٔ ۱: فایل `.github/dependabot.yml` برای بررسی هفتگی GitHub Actions و وابستگی‌های Python در `Tools/geodata` اضافه شد. فایل `Tools/requirements/graphics.txt` نام استاندارد manifest مورد پشتیبانی Dependabot برای pip را ندارد؛ عمداً rename یا جابه‌جا نشد، بنابراین نباید ادعا کرد Dependabot آن فایل را پوشش می‌دهد.
- مرحلهٔ ۲: فایل `SECURITY.md` با مسیر گزارش مسئولانهٔ آسیب‌پذیری اضافه شد. گزارش عمومیِ آسیب‌پذیری توصیه نمی‌شود؛ در صورت فعال بودن Private Vulnerability Reporting از تب Security استفاده شود و در غیر این صورت از راه ارتباطی پروفایل GitHub مالک مخزن تماس گرفته شود.
- مرحلهٔ ۳: `README.md`، `REPO_MAP.md` و همین فایل به‌روزرسانی شدند. وضعیت APK بر اساس اجرای موفق واقعی و artifact موجود ثبت شد؛ همچنین مدت نگهداری artifactها به تفکیک workflow اصلاح شد.
- تغییرات این مرحله فقط شامل فایل‌های مستندات و پیکربندی Dependabot است؛ هیچ فایل Unity، Assets، RGHT، ProjectSettings، Packages یا workflow اجرایی تغییر نکرد.
- این تغییرات به‌صورت یک شاخه و Pull Request مستقل ارائه می‌شوند؛ ادغام در `main` بدون بررسی PR انجام نمی‌شود.
