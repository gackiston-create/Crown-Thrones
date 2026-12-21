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
- اختلاف مهم: workflowهای شاخه victoria نصب ابزار گرافیکی را در setup.sh انجام می‌دادند، اما این فایل و workflowهای کامل آن شاخه هنوز در main نبودند. Workflowهای global نیز فقط با dispatch یا commit marker اجرا می‌شوند و آخرین اجراهای دیده‌شده Skip شده بودند.
- تصمیم: ابزارهای حجیم Blender/torch/graphics در محیط کامل مشترک تعریف شوند؛ مسیر CI پایه از composite action واحد استفاده کند. Workflowهای نقشهٔ اختصاصی victoria به main منتقل نشدند، چون شامل 319 commit جلوتر از main هستند و انتقالشان از محدودهٔ فاز ابزارها خارج است.

### تغییرات این فاز
- ایجاد `setup.sh` در ریشه برای نصب و بررسی ابزارهای سیستم، کتابخانه‌های geodata و graphics و ابزارهای glTF.
- ایجاد `Tools/requirements/graphics.txt` با نسخه‌های پین‌شده برای بسته‌های گرافیکی Python.
- ایجاد `Tools/doctor.sh` برای بررسی نسخه‌ها، import کتابخانه‌ها، ساخت نمونهٔ Blender، خروجی نمونهٔ FFmpeg/ImageMagick، ابزارهای glTF و اجرای تست/اعتبارسنجی پروژه.
- ایجاد `Tools/ci/blender_doctor.py` برای تولید نمونهٔ واقعی BLEND و GLB.
- ایجاد composite action مشترک در `.github/actions/regnaris-toolchain/action.yml`.
- ایجاد workflow مستقل `.github/workflows/environment-doctor.yml` برای اجرای doctor روی push تمام شاخه‌ها و pull requestها به main.
- به‌روزرسانی CI اصلی برای استفاده از composite action و اجرای doctor.
- ایجاد `REPO_MAP.md`؛ ساختار پوشه‌ها مستند شد.
- هیچ فایل Assets، RGHT، ProjectSettings یا Packages جابه‌جا/حذف/تغییر داده نشد. فایل باینری ابزار، رندر یا ویدیو به Git اضافه نشد. ابزار حذف نشد؛ ابزار اضافی اثبات‌شده‌ای شناسایی نشد.

### محدودیت‌ها و موارد تأییدنشده
- نسخه‌های بسته‌های pip و npm پین شده‌اند؛ نسخهٔ Blender/FFmpeg/ImageMagick/Node از مخازن Ubuntu 24.04 نصب می‌شوند و به شمارهٔ patch ثابت قفل نشده‌اند. برای قفل کامل باید نسخه‌های بستهٔ سیستم و image runner نیز تثبیت شوند.
- Workflowهای victoria هنوز در شاخهٔ جداگانه‌اند و این PR آن‌ها را به main منتقل نمی‌کند؛ تغییرات ابزار در این شاخه از هر شاخه‌ای که این commitها را دریافت کند قابل استفاده است.
- workflow اجرای doctor و CI پس از تغییرات باید در GitHub Actions تأیید شوند؛ اجرای واقعی Unity Android نیازمند secrets معتبر Unity است و در این فاز بدون نمایش/تغییر secrets اجرا نمی‌شود.
- نصب کامل محلی/روی دستگاه کاربر انجام نشده؛ فقط CI می‌تواند محیط runner را بسازد و آزمایش کند.

### ادامهٔ کار نقشه
پس از اتمام فاز آماده‌سازی، به کار اصلی نقشه در شاخه `agent/victoria-visual-quality` برمی‌گردیم. آخرین وضعیت ثبت‌شده: Mission Lap 010، بهبود جزئیات متریال زمین (A/B) در حال انجام؛ هنوز تأیید بصری نهایی و تست واقعی موبایل لازم است.

### پیگیری CI و وضعیت پایان فاز (2026-12-21)
- PR شماره 1 ساخته شد: https://github.com/gackiston-create/Crown-Thrones/pull/1
- اولین اجراهای doctor شکست خوردند؛ لاگ نشان داد `actions/checkout` برای SHA مستقیم commit از remote ref خطای `couldn't find remote ref` گرفت، پیش از نصب هر ابزاری. این شکست‌ها تست ابزار محسوب نمی‌شوند.
- برای رفع، checkout به نام شاخه (`github.ref_name`) تغییر کرد و CI/doctor مجدداً اجرا شدند.
- در آخرین مشاهده، checkout در چند run جدید همچنان `in_progress` بود و هنوز به setup/doctor نرسیده بود؛ بنابراین سبز بودن doctor، همه workflowها، یا موفقیت نصب اثبات نشده است.
- به دلیل نبود نتیجهٔ نهایی سبز، PR ادغام نشد و باز ماند. معیار پایان این فاز فعلاً برقرار نیست.
- runهای marker-gated مربوط به Unity license smoke، ساخت APK، تولید جهانی و previewهای سنگین در این PR اجرا نشده‌اند؛ این‌ها با runهای عادی CI قابل اثبات نیستند و برای تأیید به اجرای workflowهای مربوط با شرایط/دسترسی مناسب نیاز دارند.
