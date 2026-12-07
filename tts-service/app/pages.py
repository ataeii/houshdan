"""Static, search-engine-friendly Farsi pages (one per search topic). They reuse the home page's stylesheet.
Each page has its own title, description, canonical URL, H1, structured data and internal links."""
import json
import re
from pathlib import Path

WEB = Path(__file__).parent / "web"
PHONE_FA, PHONE = "۰۹۱۰۴۰۸۳۶۶۹", "09104083669"
_CSS = re.search(r"<style>(.*?)</style>", (WEB / "index.html").read_text(), re.S).group(1)
_EXTRA = """
.pub{display:flex;gap:14px;font-size:14.5px;margin-inline-start:10px}.pub a{white-space:nowrap}.pub a{text-decoration:none;color:var(--muted)}.pub a:hover{color:var(--ink)}
.page{max-width:820px;margin:0 auto;padding:40px 0 20px}
.page h1{font-size:34px;line-height:1.35;margin:0 0 12px}.page .lead{color:var(--muted);font-size:18px;margin:0 0 22px}
.page h2{font-size:23px;margin:34px 0 10px}.page p,.page li{color:var(--muted)}.page li{margin-bottom:6px}
.page b{color:var(--ink)}.page table{width:100%;border-collapse:collapse;margin:10px 0 18px;font-size:15px}
.page th,.page td{border-bottom:1px solid var(--line);padding:9px 8px;text-align:start}.page th{color:var(--ink)}
.page td code,.page li code{direction:ltr;unicode-bidi:embed;background:var(--bg2);border-radius:6px;padding:1px 6px;font-size:13px}
.crumbs{font-size:13px;color:var(--muted);margin-bottom:10px}.crumbs a{color:var(--muted)}
footer .links{display:flex;gap:18px;flex-wrap:wrap;margin-bottom:8px}footer .links a{color:var(--muted)}
@media (max-width:760px){.pub{display:none}.page h1{font-size:26px}}
"""

NAV = [("/", "خانه"), ("/ai-fintech", "گواهی فین‌تک"), ("/courses", "دوره‌ها"), ("/text-to-speech", "تبدیل متن به گفتار"), ("/text-to-speech-api", "API")]
FOOTER = ('<footer><div class="wrap"><div class="links"><a href="/">صفحه‌ی اصلی</a><a href="/ai-fintech">گواهی فین‌تک</a><a href="/courses">دوره‌ها</a><a href="/text-to-speech">تبدیل متن به گفتار</a>'
          + "".join(f'<a href="{u}">{t}</a>' for u, t in [
              ("/farsi-text-to-speech", "تبدیل متن به گفتار فارسی"),
              ("/english-text-to-speech", "تبدیل متن به گفتار انگلیسی"),
              ("/text-to-speech-api", "API تبدیل متن به گفتار")])
          + f'</div>هوشدان · تبدیل متن به گفتار با هوش مصنوعی · تماس: <a href="tel:{PHONE}" dir="ltr">{PHONE_FA}</a></div></footer>')

CTA = '<p><a class="btn dark" href="/text-to-speech#login">شروع رایگان با شماره موبایل</a></p>'

VOICES_TABLE = """<table><tr><th>نام</th><th>شناسه در API</th><th>جنسیت و لهجه</th></tr>
<tr><td>سارا</td><td><code>fa-1</code></td><td>زن · فارسی</td></tr>
<tr><td>آرمان</td><td><code>fa-2</code></td><td>مرد · فارسی</td></tr>
<tr><td>امیر</td><td><code>fa-3</code></td><td>مرد · فارسی، ملایم</td></tr>
<tr><td>هارت</td><td><code>kokoro-af_heart</code></td><td>زن · انگلیسی آمریکایی</td></tr>
<tr><td>بلا</td><td><code>kokoro-af_bella</code></td><td>زن · انگلیسی آمریکایی</td></tr>
<tr><td>نیکول</td><td><code>kokoro-af_nicole</code></td><td>زن · انگلیسی آمریکایی، آرام</td></tr>
<tr><td>مایکل</td><td><code>kokoro-am_michael</code></td><td>مرد · انگلیسی آمریکایی</td></tr>
<tr><td>آدام</td><td><code>kokoro-am_adam</code></td><td>مرد · انگلیسی آمریکایی، عمیق</td></tr>
<tr><td>اما</td><td><code>kokoro-bf_emma</code></td><td>زن · انگلیسی بریتانیایی</td></tr>
<tr><td>جورج</td><td><code>kokoro-bm_george</code></td><td>مرد · انگلیسی بریتانیایی</td></tr></table>"""

PAGES = {
    "farsi-text-to-speech": dict(
        title="تبدیل متن به گفتار فارسی آنلاین و رایگان | هوشدان",
        desc="متن فارسی را آنلاین به صدا تبدیل کنید. سه صدای فارسی، تنظیم سرعت و زیر و بمی، دانلود MP3 و ثبت‌نام رایگان فقط با شماره موبایل.",
        h1="تبدیل متن به گفتار فارسی",
        lead="متن فارسی خود را بنویسید و در چند ثانیه صدایش را بشنوید یا دانلود کنید؛ بدون نصب برنامه و بدون گوینده.",
        body=f"""
<h2>تبدیل متن فارسی به صدا چطور کار می‌کند؟</h2>
<p>زبان فارسی بدون واکه‌های کوتاه (َ ِ ُ) نوشته می‌شود؛ برای مثال «کتاب» و «کتابِ» یکسان نوشته می‌شوند. برای همین، پیش از ساخت صدا، یک مدل هوش مصنوعی تلفظ هر واژه را از روی جمله مشخص می‌کند (از جمله کسره‌ی اضافه، مثل «دانشگاهِ تهران») و بعد مدل صدا آن را می‌خواند. نتیجه برای متن‌های روزمره روان است.</p>
<h2>صداهای فارسی هوشدان</h2>
<table><tr><th>نام</th><th>شناسه در API</th><th>توضیح</th></tr>
<tr><td>سارا</td><td><code>fa-1</code></td><td>زن</td></tr><tr><td>آرمان</td><td><code>fa-2</code></td><td>مرد</td></tr><tr><td>امیر</td><td><code>fa-3</code></td><td>مرد، ملایم</td></tr></table>
<p>سرعت گفتار را از نیم‌برابر تا دو برابر تنظیم کنید، زیر و بمی را تغییر دهید و خروجی را به‌صورت MP3، OGG یا WAV بگیرید.</p>
<h2>نکته‌هایی برای تلفظ بهتر</h2>
<ul>
<li><b>جمله‌های کوتاه بنویسید.</b> مدل با جمله‌های کوتاه تا متوسط بهترین نتیجه را می‌دهد؛ جمله‌ی خیلی بلند را با نقطه به چند جمله تقسیم کنید.</li>
<li><b>نقطه‌گذاری را رعایت کنید.</b> نقطه و علامت سؤال به صدا مکث و آهنگ درست می‌دهند.</li>
<li><b>از نیم‌فاصله استفاده کنید.</b> «می‌خواهم» و «کتاب‌ها» را با نیم‌فاصله بنویسید تا درست خوانده شوند.</li>
<li><b>اعداد خودکار به حروف خوانده می‌شوند،</b> ولی اگر خواندن عددی درست نبود، آن را با حروف بنویسید.</li>
<li><b>نام‌های خاص و واژه‌های بیگانه را همان‌طور که تلفظ می‌شوند بنویسید.</b></li>
</ul>
<h2>محدودیت‌ها</h2>
<ul>
<li>صدای فارسی ممکن است نام‌های خاص یا واژه‌های نادر را اشتباه بخواند؛ برای متن‌های مهم، فایل را پیش از انتشار بشنوید.</li>
<li>مدل صداهای فارسی فقط برای <b>استفاده‌ی غیرتجاری</b> مجاز است.</li>
<li>در پلن رایگان هر درخواست تا ۳۰۰ کاراکتر و در هر دقیقه یک صدای جدید؛ ماهانه ۱۰٬۰۰۰ کاراکتر. برای بیشتر، با <a href="tel:{PHONE}" dir="ltr">{PHONE_FA}</a> تماس بگیرید.</li>
</ul>
{CTA}
<p>صداهای انگلیسی هم دارید؟ <a href="/english-text-to-speech">تبدیل متن به گفتار انگلیسی</a> · می‌خواهید در برنامه‌ی خود استفاده کنید؟ <a href="/text-to-speech-api">API هوشدان</a></p>"""),

    "english-text-to-speech": dict(
        title="تبدیل متن به گفتار انگلیسی (Text to Speech) رایگان | هوشدان",
        desc="متن انگلیسی را به صدای طبیعی تبدیل کنید. هفت صدای آمریکایی و بریتانیایی، زن و مرد، دانلود MP3 و ثبت‌نام رایگان با شماره موبایل.",
        h1="تبدیل متن به گفتار انگلیسی",
        lead="هفت صدای انگلیسی با لهجه‌ی آمریکایی و بریتانیایی؛ مناسب ویدیو، آموزش زبان، پادکست و محتوای بین‌المللی.",
        body=f"""
<h2>صداهای انگلیسی هوشدان</h2>
<table><tr><th>نام</th><th>شناسه در API</th><th>جنسیت و لهجه</th></tr>
<tr><td>هارت</td><td><code>kokoro-af_heart</code></td><td>زن · آمریکایی</td></tr>
<tr><td>بلا</td><td><code>kokoro-af_bella</code></td><td>زن · آمریکایی</td></tr>
<tr><td>نیکول</td><td><code>kokoro-af_nicole</code></td><td>زن · آمریکایی، آرام</td></tr>
<tr><td>مایکل</td><td><code>kokoro-am_michael</code></td><td>مرد · آمریکایی</td></tr>
<tr><td>آدام</td><td><code>kokoro-am_adam</code></td><td>مرد · آمریکایی، عمیق</td></tr>
<tr><td>اما</td><td><code>kokoro-bf_emma</code></td><td>زن · بریتانیایی</td></tr>
<tr><td>جورج</td><td><code>kokoro-bm_george</code></td><td>مرد · بریتانیایی</td></tr></table>
<h2>برای چه کارهایی مناسب است؟</h2>
<ul>
<li><b>ویدیو و شبکه‌های اجتماعی:</b> روایت یا گویندگی بدون ضبط صدا.</li>
<li><b>آموزش زبان:</b> شنیدن تلفظ جمله‌ها و متن‌ها با لهجه‌ی آمریکایی یا بریتانیایی، با سرعت دلخواه.</li>
<li><b>پادکست و محتوای صوتی:</b> تبدیل مقاله یا متن به فایل صوتی.</li>
<li><b>نرم‌افزار و ربات:</b> ساخت صدا در برنامه‌ی خودتان با <a href="/text-to-speech-api">API</a>.</li>
</ul>
<h2>نکته‌ها</h2>
<ul>
<li>متن را انگلیسی بنویسید؛ هوشدان زبان متن را تشخیص می‌دهد و صدای هم‌زبان را پیشنهاد می‌کند.</li>
<li>با علامت‌های نگارشی مکث و آهنگ جمله را کنترل کنید.</li>
<li>سرعت از ۰٫۵ تا ۲ برابر و زیر و بمی تا هشت نیم‌پرده بالا یا پایین قابل تنظیم است.</li>
<li>مدل صداهای انگلیسی با مجوز آزاد Apache 2.0 منتشر شده است؛ برای کار تجاری با <a href="tel:{PHONE}" dir="ltr">{PHONE_FA}</a> تماس بگیرید.</li>
</ul>
<p>پلن رایگان: ماهانه ۱۰٬۰۰۰ کاراکتر، هر درخواست تا ۳۰۰ کاراکتر، و یک صدای جدید در هر دقیقه.</p>
{CTA}
<p>متن فارسی دارید؟ <a href="/farsi-text-to-speech">تبدیل متن به گفتار فارسی</a></p>"""),

    "text-to-speech-api": dict(
        title="API تبدیل متن به گفتار فارسی و انگلیسی | هوشدان",
        desc="API ساده‌ی تبدیل متن به گفتار: یک درخواست HTTP، فایل MP3 دریافت کنید. نمونه‌ی کد curl، Python و JavaScript، کلید API رایگان و پلن ویژه.",
        h1="API تبدیل متن به گفتار",
        lead="با یک درخواست HTTP متن فارسی یا انگلیسی را به فایل صوتی تبدیل کنید و در برنامه، وب‌سایت یا ربات خود به کار ببرید.",
        body=f"""
<h2>شروع سریع</h2>
<ol>
<li><a href="/text-to-speech#login">با شماره موبایل ثبت‌نام کنید</a>.</li>
<li>در بخش «API» روی «ساخت کلید» بزنید و کلید را ذخیره کنید (فقط یک بار نمایش داده می‌شود).</li>
<li>کلید را در هدر <code>X-API-Key</code> بفرستید.</li>
</ol>
<pre class="code" dir="ltr">curl -X POST https://houshdan.ir/tts \\
  -H "X-API-Key: YOUR_API_KEY" -H "Content-Type: application/json" \\
  -d '{{"text":"سلام، به هوشدان خوش آمدید","voice":"fa-1","format":"mp3"}}' \\
  -o speech.mp3</pre>
<pre class="code" dir="ltr">import requests

r = requests.post("https://houshdan.ir/tts",
    headers={{"X-API-Key": "YOUR_API_KEY"}},
    json={{"text": "Hello from Houshdan", "voice": "kokoro-af_heart", "format": "mp3"}})
r.raise_for_status()
open("speech.mp3", "wb").write(r.content)</pre>
<pre class="code" dir="ltr">const r = await fetch("https://houshdan.ir/tts", {{
  method: "POST",
  headers: {{ "X-API-Key": "YOUR_API_KEY", "Content-Type": "application/json" }},
  body: JSON.stringify({{ text: "Hello from Houshdan", voice: "kokoro-af_heart", format: "mp3" }}),
}});
const audio = await r.blob();   // audio/mpeg</pre>
<h2>پارامترها</h2>
<table><tr><th>پارامتر</th><th>توضیح</th></tr>
<tr><td><code>text</code></td><td>متن (در پلن رایگان تا ۳۰۰ کاراکتر)</td></tr>
<tr><td><code>voice</code></td><td>شناسه‌ی صدا؛ فهرست در جدول پایین یا <code>GET /voices</code></td></tr>
<tr><td><code>speed</code></td><td>سرعت، از ۰٫۵ تا ۲ (پیش‌فرض ۱)</td></tr>
<tr><td><code>pitch</code></td><td>زیر و بمی، از ‎−۸ تا ۸ نیم‌پرده (پیش‌فرض ۰)</td></tr>
<tr><td><code>format</code></td><td><code>mp3</code>، <code>ogg</code> یا <code>wav</code></td></tr></table>
<h2>صداها</h2>
{VOICES_TABLE}
<h2>کدهای خطا</h2>
<table><tr><th>کد</th><th>معنی</th></tr>
<tr><td><code>401</code></td><td>کلید نادرست، حذف‌شده یا منقضی‌شده</td></tr>
<tr><td><code>403</code></td><td>کلید شما اجازه‌ی استفاده از این صدا را ندارد</td></tr>
<tr><td><code>413</code></td><td>متن از حد مجاز طولانی‌تر است</td></tr>
<tr><td><code>422</code></td><td>متن خالی یا پارامتر نامعتبر</td></tr>
<tr><td><code>429</code></td><td>تعداد درخواست در دقیقه یا سهمیه‌ی ماهانه تمام شده است؛ هدر <code>Retry-After</code> را ببینید</td></tr>
<tr><td><code>503</code></td><td>سرور شلوغ است؛ چند ثانیه بعد دوباره تلاش کنید</td></tr></table>
<h2>محدودیت‌ها و پلن ویژه</h2>
<p>کلید رایگان همان محدودیت‌های حساب رایگان را دارد: ماهانه ۱۰٬۰۰۰ کاراکتر، هر درخواست تا ۳۰۰ کاراکتر و یک صدای جدید در هر دقیقه. متن تکراری از حافظه‌ی نهان داده می‌شود و در این محدودیت حساب نمی‌شود. برای کلید ویژه با اعتبار یک‌ماهه یا یک‌ساله و محدودیت‌های بیشتر با <a href="tel:{PHONE}" dir="ltr">{PHONE_FA}</a> تماس بگیرید. صداهای فارسی فقط برای استفاده‌ی غیرتجاری‌اند.</p>
{CTA}
<p><a href="/farsi-text-to-speech">صداهای فارسی</a> · <a href="/english-text-to-speech">صداهای انگلیسی</a></p>"""),
}


try:                                                    # course pages live in courses.py
    from app import courses as _courses
except ImportError:                                     # when pages.py is imported as a top-level module
    import courses as _courses
PAGES.update(_courses.pages())


THEME = '<link rel="stylesheet" href="/assets/theme.css?v=2"><script src="/assets/theme.js?v=1" defer></script>'


def header(nav: str) -> str:
    return (f'<header class="top"><a class="logo" href="/"><i></i>هوشدان</a><nav class="pub" aria-label="منوی اصلی">{nav}</nav>'
            '<span class="fill"></span><a class="cell" href="/#contact">تماس</a><a class="cell go" href="/text-to-speech#login">ورود / ثبت‌نام</a></header>')


def render(slug: str, site: str) -> str:
    p = PAGES[slug]
    url = f"{site}/{slug}"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url, "url": url, "name": p["h1"], "description": p["desc"], "inLanguage": "fa",
         "isPartOf": {"@type": "WebSite", "url": site + "/", "name": "هوشدان"}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "هوشدان", "item": site + "/"},
            {"@type": "ListItem", "position": 2, "name": p["h1"], "item": url}]}]}
    parent = p.get("parent")
    here = "/" + (parent[0] if parent else slug)
    nav = "".join(f'<a href="{u}"{" class=on" if u == here else ""}>{t}</a>' for u, t in NAV)
    trail = f' › <a href="/{parent[0]}">{parent[1]}</a>' if parent else ""
    eyebrow = f'<div class="eyebrow" dir="auto">{p["eyebrow"]}</div>' if p.get("eyebrow") else ""
    return f"""<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{p['title']}</title><meta name="description" content="{p['desc']}">
<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large">
<link rel="canonical" href="{url}"><link rel="alternate" hreflang="fa" href="{url}">
<link rel="preload" href="/assets/fonts/Vazirmatn.woff2" as="font" type="font/woff2" crossorigin>
<meta name="theme-color" content="#0c0c0c">
<meta property="og:type" content="website"><meta property="og:site_name" content="هوشدان"><meta property="og:locale" content="fa_IR">
<meta property="og:url" content="{url}"><meta property="og:title" content="{p['title']}"><meta property="og:description" content="{p['desc']}">
<meta property="og:image" content="{site}/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{_CSS}{_EXTRA}</style>{THEME}</head><body class="mx">
{header(nav)}
<main>
<div class="band c-{p.get('color', 'orange')}"><div class="wrap">
<div class="crumbs"><a href="/">هوشدان</a>{trail} › {p['h1']}</div>
{eyebrow}
<h1>{p['h1']}</h1><p class="lead">{p['lead']}</p>
</div><div class="pixels" aria-hidden="true"></div></div>
<div class="wrap"><article class="page">
{p['body']}
</article></div>
</main>
{FOOTER}</body></html>"""
