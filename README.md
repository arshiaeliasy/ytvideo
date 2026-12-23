# ytvideo — Persian explainer video pipeline

خط تولید ویدیوهای توضیحی فارسی (مانند نمونهٔ «Earth Stops»): از یک فایل محتوای JSON تا ویدیوی نهایی با صداگذاری، کارت‌ها، کاراکتر، زیرنویس و نوار پیشرفت.

## اجزا

- **`build.ps1`** — اجرای کامل خط تولید برای یک محتوا: `‎.\build.ps1 -Content content\earth_stops.json -Slug earth_stops`
- **`tools/`** — ابزارهای هر مرحله: `cards.py` (کارت‌ها)، `character.py` (کاراکتر و انیمیشن)، `compose.py` (ترکیب دو مرحله‌ای و Ken Burns)، `tts.py` / `list_voices.py` (صداگذاری)، `make_chapters.py`، `make_thumb.py`، `verify_video.py` و ابزارهای اندازه‌گیری/پروب.
- **`content/`** — نمونهٔ محتوای فارسی: سناریو، فصل‌ها، تیترها، هوک‌ها و توضیحات.
- **`fonts/`** — فونت [Vazirmatn](https://github.com/rastikerdar/vazirmatn) (SIL OFL 1.1) برای متن فارسی.
- **`thumbnail_earth_stops.png`** — نمونهٔ تامنیل تولیدشده با `tools/make_thumb.py`.

## اجرا

پیش‌نیازها: Python 3.10+، `ffmpeg`/`ffprobe` در `PATH` و پکیج‌های پایتون مورد استفاده در ابزارها
(`pillow`، `numpy`، `edge-tts` و در صورت نیاز `arabic-reshaper`/`python-bidi`). سپس:

```powershell
.\build.ps1 -Content content\earth_stops.json -Slug earth_stops
```

خروجی‌ها در `build_<slug>/` و فایل `mp4` نهایی در ریشهٔ پروژه ساخته می‌شوند. ویدیوهای نمونه، فریم‌ها،
کتابخانه‌های vendored و `ffmpeg` به‌دلیل حجم در مخزن قرار داده نشده‌اند.
