"""Course pages (NLP, robotics, computer vision) for houshdan.ir: draft syllabi, schedule/price blocks (from courses.json)
and the registration form. Rendered through pages.render(), so they share the site's look, nav and SEO set-up."""
import json
from html import escape
from pathlib import Path

PHONE, PHONE_FA = "09104083669", "۰۹۱۰۴۰۸۳۶۶۹"
ADDRESS = "تهران، غرب تهران، خیابان سازمان آب، تقاطع حمید اسدی"
try:
    CONFIG = json.loads((Path(__file__).parent / "courses.json").read_text())
except (OSError, ValueError):
    CONFIG = {}

COURSES = {
    "nlp-course": dict(
        key="nlp", name="پردازش زبان طبیعی (NLP)",
        title="دوره‌ی پردازش زبان طبیعی (NLP) حضوری و آنلاین | هوشدان",
        desc="دوره‌ی پردازش زبان طبیعی (NLP) از مقدماتی تا پیشرفته: متن‌کاوی، مدل‌های زبانی، ترنسفورمر و RAG. کلاس حضوری در غرب تهران یا آنلاین.",
        lead="از پردازش متن و طبقه‌بندی تا ترنسفورمرها و مدل‌های زبانی بزرگ؛ با تمرین عملی روی متن فارسی و انگلیسی.",
        book=("Speech and Language Processing (Jurafsky & Martin)", "https://web.stanford.edu/~jurafsky/slp3/", "نسخه‌ی آنلاین رایگان"),
        beginner="آشنایی پایه با پایتون کافی است؛ از ریاضیات و یادگیری ماشین از ابتدا شروع می‌کنیم.",
        advanced="پایتون و مفاهیم پایه‌ی یادگیری ماشین؛ تمرکز روی شبکه‌های عصبی، ترنسفورمر، تنظیم دقیق و RAG.",
        sessions=[
            ("مقدمه‌ی NLP", "NLP چیست، کاربردها و چالش‌های زبان فارسی (نیم‌فاصله، نگارش‌های گوناگون، ابهام)."),
            ("پیش‌پردازش متن", "عبارت‌های باقاعده، توکن‌سازی، نرمال‌سازی متن فارسی و فاصله‌ی ویرایشی."),
            ("مدل‌های زبانی n-gram", "احتمال دنباله‌ی کلمات، هموارسازی و سنجش با perplexity."),
            ("طبقه‌بندی متن", "نایو بیز و تحلیل احساس؛ ارزیابی با دقت، بازیابی و F1."),
            ("رگرسیون لجستیک و ویژگی‌ها", "از ویژگی‌های دست‌ساز تا مدل‌های خطی روی متن."),
            ("بردار کلمات", "بازنمایی معنایی، word2vec و شباهت معنایی."),
            ("شبکه‌های عصبی", "پرسپترون، پس‌انتشار خطا و آموزش با PyTorch."),
            ("مدل‌های دنباله‌ای", "RNN و LSTM و محدودیت‌های آن‌ها."),
            ("ترنسفورمر و توجه", "مکانیزم توجه، ساختار ترنسفورمر و توکن‌ساز زیرکلمه."),
            ("مدل‌های زبانی بزرگ و BERT", "پیش‌آموزش، مدل‌های نقاب‌دار، تنظیم دقیق (fine-tuning)."),
            ("کاربردها", "برچسب‌گذاری موجودیت‌ها (NER)، پرسش و پاسخ، جست‌وجوی معنایی و RAG."),
            ("پروژه‌ی پایانی", "ساخت یک ابزار واقعی روی متن فارسی و ارائه‌ی آن."),
        ],
        tools="Python، Jupyter، scikit-learn، PyTorch و Hugging Face (مدل‌های کوچک روی CPU)، hazm برای فارسی."),
    "robotics-course": dict(
        key="robotics", name="رباتیک و خودمختاری ربات",
        title="دوره‌ی رباتیک و خودمختاری ربات حضوری و آنلاین | هوشدان",
        desc="دوره‌ی رباتیک: مدل‌سازی، برنامه‌ریزی حرکت، کنترل، تخمین حالت و مکان‌یابی. شبیه‌سازی و پروژه؛ کلاس حضوری در غرب تهران یا آنلاین.",
        lead="مسیر کامل یک ربات خودمختار: حس‌کردن، تصمیم‌گرفتن و عمل‌کردن؛ با شبیه‌سازی و پروژه‌ی عملی.",
        book=("Principles of Robot Autonomy", "https://news.stanford.edu/stories/2026/10/autonomous-robotics-education-curriculum-textbook", "کتاب درسی آنلاین رایگان؛ هم‌ردیف درس‌های Principles of Robot Autonomy"),
        beginner="مبانی ریاضی (جبر خطی و حساب) را مرور می‌کنیم؛ با پایتون شروع می‌کنیم و ربات را شبیه‌سازی می‌کنیم.",
        advanced="آشنایی با جبر خطی و احتمال؛ تمرکز روی برنامه‌ریزی حرکت، فیلتر کالمن و SLAM.",
        sessions=[
            ("مقدمه‌ی خودمختاری", "چرخه‌ی حس‌کردن - برنامه‌ریزی - عمل و معماری یک ربات خودمختار."),
            ("مدل‌سازی ربات", "سینماتیک ربات چرخ‌دار (یونی‌سایکل و دیفرانسیلی) و فضای حالت."),
            ("برنامه‌ریزی حرکت: جست‌وجو", "گراف، فضای پیکربندی، Dijkstra و A*."),
            ("برنامه‌ریزی حرکت: نمونه‌برداری", "PRM و RRT و بهینه‌سازی مسیر."),
            ("کنترل", "کنترل بازخوردی، PID و دنبال‌کردن مسیر."),
            ("احتمال و تخمین", "مرور احتمال، قانون بیز و فیلتر بیز."),
            ("فیلتر کالمن", "تخمین حالت با نویز و ادغام حس‌گرها."),
            ("مکان‌یابی", "فیلتر کالمن توسعه‌یافته و فیلتر ذره‌ای."),
            ("نقشه‌برداری و SLAM", "نقشه‌ی اشغال و مقدمه‌ای بر SLAM."),
            ("حس‌گرها و ادراک", "دوربین، LiDAR، IMU و مقدمه‌ی ادراک برای ربات."),
            ("ROS 2 و شبیه‌سازی", "اتصال اجزا، شبیه‌ساز و اجرای الگوریتم‌ها روی ربات مجازی."),
            ("پروژه‌ی پایانی", "یک ربات شبیه‌سازی‌شده که مسیر را برنامه‌ریزی کرده و در محیط حرکت می‌کند."),
        ],
        tools="Python، NumPy، ROS 2 و شبیه‌ساز (روی لپ‌تاپ معمولی)، امکان کار با ربات واقعی کوچک."),
    "computer-vision-course": dict(
        key="cv", name="بینایی ماشین (Computer Vision)",
        title="دوره‌ی بینایی ماشین (Computer Vision) حضوری و آنلاین | هوشدان",
        desc="دوره‌ی بینایی ماشین: پردازش تصویر، ویژگی‌ها، هندسه‌ی دوربین، شبکه‌های کانولوشنی و تشخیص اشیا. حضوری در غرب تهران یا آنلاین.",
        lead="از فیلتر و لبه‌یابی تا شبکه‌های عصبی و تشخیص اشیا؛ با OpenCV و پروژه‌ی عملی.",
        book=("Computer Vision: Algorithms and Applications (Szeliski)", "https://szeliski.org/Book/", "نسخه‌ی آنلاین رایگان؛ منبع پیشنهادی درس‌های دانشگاهی مثل CS131 استنفورد"),
        beginner="پایتون پایه کافی است؛ پردازش تصویر را از صفر و با مثال‌های ساده یاد می‌گیریم.",
        advanced="پایتون و یادگیری ماشین؛ تمرکز روی هندسه‌ی چندنما، شبکه‌های عمیق و تشخیص اشیا.",
        sessions=[
            ("مقدمه‌ی بینایی ماشین", "تصویر دیجیتال، کاربردها و ابزارها (OpenCV)."),
            ("شکل‌گیری تصویر", "مدل دوربین، رنگ و نمونه‌برداری."),
            ("پردازش تصویر", "فیلتر، کانولوشن و هموارسازی."),
            ("لبه و ویژگی", "لبه‌یابی، گوشه‌یابی و توصیف‌گرهای محلی."),
            ("تطبیق ویژگی‌ها", "تطبیق تصاویر، RANSAC و دوخت پانوراما."),
            ("هندسه‌ی دوربین", "کالیبراسیون، هموگرافی و مقدمه‌ی استریو."),
            ("قطعه‌بندی", "خوشه‌بندی، آستانه‌گذاری و قطعه‌بندی معنایی."),
            ("طبقه‌بندی تصویر", "از ویژگی‌های دست‌ساز تا شبکه‌ی کانولوشنی."),
            ("یادگیری عمیق برای تصویر", "آموزش CNN و یادگیری انتقالی روی CPU/لپ‌تاپ."),
            ("تشخیص اشیا", "مدل‌های خانواده‌ی YOLO و سنجش با mAP."),
            ("ترنسفورمر و مدل‌های مدرن", "مقدمه‌ای بر ترنسفورمر بینایی و OCR."),
            ("پروژه‌ی پایانی", "یک سیستم کاربردی، مثل شمارش اشیا یا خواندن متن از تصویر."),
        ],
        tools="Python، OpenCV، NumPy، PyTorch و مدل‌های سبک (روی CPU)، ONNX."),
}

try:
    from app import fintech
except ImportError:
    import fintech

# every course or certificate someone can pre-register for: key -> Farsi name
CHOICES = {**{c["key"]: c["name"] for c in COURSES.values()}, **{c["key"]: c["name"] for c in fintech.CERTS.values()},
           **{s["key"]: s["name"] for s in fintech.SUBCOURSES.values()}}

_STYLE = """<style>
.reg{border:1px solid var(--line);border-radius:16px;padding:18px;margin:14px 0 26px;display:grid;gap:10px;background:var(--bg)}
.reg label{display:grid;gap:4px;font-size:14px;color:var(--ink)}
.reg input,.reg select,.reg textarea{font:inherit;padding:10px 12px;border:1px solid var(--line2);border-radius:10px;background:var(--bg);color:var(--ink);min-width:0}
.reg .two{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.reg .hp{position:absolute;left:-9999px;height:0;overflow:hidden}
.reg .ok{color:#15803d}.reg .err{color:var(--danger,#b91c1c)}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:14px 0}
.facts div{border:1px solid var(--line);border-radius:12px;padding:12px 14px}.facts b{display:block;color:var(--ink);margin-bottom:2px}
@media (max-width:560px){.reg .two{grid-template-columns:1fr}}
</style>"""

_SCRIPT = """<script>
(function(){
  var f=document.getElementById('regForm'); if(!f) return;
  f.addEventListener('submit', async function(e){
    e.preventDefault();
    var st=document.getElementById('regStatus'), btn=f.querySelector('button');
    st.className=''; st.textContent='در حال ارسال…'; btn.disabled=true;
    var d={}; new FormData(f).forEach(function(v,k){d[k]=v});
    try{
      var r=await fetch('/courses/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});
      var j={}; try{j=await r.json()}catch(x){}
      if(r.ok){st.className='ok'; st.textContent='درخواست شما ثبت شد. به‌زودی با شما تماس می‌گیریم.'; f.reset();}
      else{st.className='err'; st.textContent=(typeof j.detail==='string'&&/[آ-ی]/.test(j.detail))?j.detail:'ثبت درخواست انجام نشد. لطفاً اطلاعات را بررسی کنید یا تماس بگیرید.';}
    }catch(x){st.className='err'; st.textContent='ارتباط با سرور برقرار نشد.';}
    btn.disabled=false;
  });
})();
</script>"""


def _options(selected: str = "") -> str:
    opts = CHOICES.items()
    return "".join(f'<option value="{k}"{" selected" if k == selected else ""}>{escape(n)}</option>' for k, n in opts)


def form(selected: str = "") -> str:
    return f"""<form class="reg" id="regForm" novalidate>
<label>نام و نام خانوادگی<input name="name" maxlength="80" required autocomplete="name"></label>
<label>شماره موبایل<input name="phone" inputmode="tel" dir="ltr" placeholder="09xxxxxxxxx" maxlength="20" required autocomplete="tel"></label>
<div class="two">
<label>دوره<select name="course">{_options(selected)}</select></label>
<label>سطح<select name="level"><option value="beginner">مقدماتی</option><option value="advanced">پیشرفته</option><option value="unsure">نمی‌دانم</option></select></label>
</div>
<label>نحوه‌ی برگزاری<select name="mode"><option value="any">فرقی ندارد</option><option value="inperson">حضوری (غرب تهران)</option><option value="online">مجازی (آنلاین)</option></select></label>
<label>توضیحات (اختیاری)<textarea name="note" rows="3" maxlength="500"></textarea></label>
<div class="hp" aria-hidden="true"><label>وب‌سایت<input name="website" tabindex="-1" autocomplete="off"></label></div>
<div><button class="btn dark" type="submit">ثبت درخواست</button> <span id="regStatus" role="status"></span></div>
</form>"""


def _facts(key: str) -> str:
    c = CONFIG.get(key, {}) or {}
    def cell(label, val):
        return f"<div><b>{label}</b>{escape(val) if val else 'برای اطلاع، تماس بگیرید'}</div>"
    return ('<div class="facts">' + cell("زمان‌بندی", c.get("schedule")) + cell("مدت دوره", c.get("duration"))
            + cell("شهریه", c.get("price")) + cell("شروع دوره", c.get("start")) + "</div>"
            f'<p>برای زمان‌بندی و شهریه: <a href="tel:{PHONE}" dir="ltr">{PHONE_FA}</a></p>')


def _course_body(slug: str, c: dict) -> str:
    sessions = "".join(f"<tr><td>{i}</td><td><b>{escape(t)}</b></td><td>{escape(d)}</td></tr>" for i, (t, d) in enumerate(c["sessions"], 1))
    bname, burl, bnote = c["book"]
    return f"""{_STYLE}
<h2>این دوره درباره‌ی چیست؟</h2>
<p>{escape(c['lead'])} دوره در دو سطح <b>مقدماتی</b> و <b>پیشرفته</b> برگزار می‌شود و ساختار آن بر پایه‌ی منبع زیر است.</p>
<h2>سطح‌ها</h2>
<ul><li><b>مقدماتی:</b> {escape(c['beginner'])}</li><li><b>پیشرفته:</b> {escape(c['advanced'])}</li></ul>
<h2>سرفصل‌ها (پیش‌نویس ۱۲ جلسه)</h2>
<p>سرفصل زیر پیش‌نویس است و ممکن است بر اساس سطح و نیاز کلاس تنظیم شود.</p>
<table><tr><th>جلسه</th><th>موضوع</th><th>توضیح</th></tr>{sessions}</table>
<h2>منبع اصلی</h2>
<p><a href="{burl}" rel="noopener" target="_blank" dir="ltr">{escape(bname)}</a> — {escape(bnote)}.</p>
<h2>ابزارها</h2>
<p dir="auto">{escape(c['tools'])}</p>
<h2>کجا و چگونه؟</h2>
<ul><li><b>حضوری:</b> {ADDRESS}</li><li><b>مجازی:</b> کلاس آنلاین؛ از هر شهر یا کشور می‌توانید شرکت کنید.</li></ul>
<h2>زمان‌بندی و شهریه</h2>
{_facts(c['key'])}
<h2>ثبت‌نام و پیش‌ثبت‌نام</h2>
<p>فرم زیر را پر کنید؛ با شما تماس می‌گیریم.</p>
{form(c['key'])}
<p><a href="/courses">همه‌ی دوره‌ها</a> · <a href="/text-to-speech">سرویس تبدیل متن به گفتار</a></p>
{_SCRIPT}"""


def _index_body() -> str:
    cards = "".join(
        f'<a class="card pad" href="/{slug}" style="text-decoration:none;display:block;border:1px solid var(--line);border-radius:14px;padding:16px;margin-bottom:10px">'
        f'<h3 style="margin:0 0 4px">{escape(c["name"])}</h3><p style="margin:0">{escape(c["lead"])}</p></a>' for slug, c in COURSES.items())
    return f"""{_STYLE}
<p>هوشدان دوره‌های آموزش هوش مصنوعی برگزار می‌کند. هر دوره در سطح <b>مقدماتی</b> و <b>پیشرفته</b> است و <b>حضوری</b> یا <b>مجازی (آنلاین)</b> برگزار می‌شود.</p>
{cards}
<h2>گواهی‌های هوش مصنوعی در فین‌تک</h2>
<p><a href="/{fintech.HUB}">معرفی و مقایسه‌ی گواهی‌های فین‌تک</a></p>
{fintech.cards()}
<h2>دوره‌های تخصص خدمات مالی</h2>
{fintech.sub_cards()}
<h2>کجا برگزار می‌شود؟</h2>
<ul><li><b>حضوری:</b> {ADDRESS}</li><li><b>مجازی:</b> کلاس آنلاین؛ از هر شهر یا کشور.</li></ul>
<h2>پیش‌ثبت‌نام</h2>
<p>فرم زیر را پر کنید؛ با شما تماس می‌گیریم. برای زمان‌بندی و شهریه هم می‌توانید تماس بگیرید: <a href="tel:{PHONE}" dir="ltr">{PHONE_FA}</a></p>
{form()}
{_SCRIPT}"""


def pages() -> dict:
    out = {"courses": dict(
        title="دوره‌های هوش مصنوعی: NLP، رباتیک و بینایی ماشین | هوشدان",
        desc="دوره‌های آموزش هوش مصنوعی هوشدان: پردازش زبان طبیعی، رباتیک و بینایی ماشین، در دو سطح مقدماتی و پیشرفته؛ حضوری در غرب تهران یا آنلاین.",
        h1="دوره‌های آموزش هوش مصنوعی", lead="پردازش زبان طبیعی، رباتیک و بینایی ماشین؛ حضوری در تهران یا آنلاین.",
        body=_index_body(), eyebrow="آموزش", color="amber")}
    for slug, c in COURSES.items():
        out[slug] = dict(title=c["title"], desc=c["desc"], h1=f"دوره‌ی {c['name']}", lead=c["lead"], body=_course_body(slug, c),
                         eyebrow="دوره‌ی آموزشی", color="amber", parent=("courses", "دوره‌ها"))
    out.update(fintech.pages(form, _facts, _SCRIPT, _STYLE))
    return out
