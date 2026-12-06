"""AI-in-fintech certificate programmes for houshdan.ir: a hub page plus one page per certificate.

The module order follows public syllabi (linked on each page as "further study"); all Farsi text is Houshdan's own.
The certificate is Houshdan's: the pages must keep saying that Houshdan is not affiliated with those publishers."""
from html import escape

HUB = "ai-fintech"

# A module is (title, [topics]). A part is (title or None, [modules]); only the specialisation has several parts.
CERTS = {
    "ai-fintech-risk-security": dict(
        key="fin-risk", color="orange", icon="shield",
        name="هوش مصنوعی در فین‌تک: کاربردها، ریسک و امنیت",
        en="AI in FinTech: Applications, Risk and Security",
        title="گواهی هوش مصنوعی در فین‌تک: کاربردها، ریسک و امنیت | هوشدان",
        desc="دوره‌ی هوش مصنوعی در فین‌تک: کشف تقلب، امتیازدهی اعتباری، معاملات الگوریتمی، امنیت سایبری، مقررات و اخلاق. با گواهی پایان دوره‌ی هوشدان.",
        lead="ببینید هوش مصنوعی کشف تقلب، اعتبارسنجی و بانکداری دیجیتال را چگونه تغییر داده است، و ریسک‌های آن را چطور باید مهار کرد.",
        level="مقدماتی", audience="کارکنان بانک و فین‌تک، دانشجویان و مدیران محصول؛ برنامه‌نویسی پیش‌نیاز نیست.",
        outcomes=["تحلیل کاربردهای هوش مصنوعی در کشف تقلب، اعتبارسنجی و معاملات الگوریتمی",
                  "ارزیابی چالش‌های امنیتی، مقرراتی و اخلاقی خدمات مالی هوشمند",
                  "سنجش ریسک و تصمیم‌گیری بهتر درباره‌ی نوآوری مالی"],
        skills=["کشف تقلب", "ریسک اعتباری", "امنیت سایبری", "مقررات مالی", "شخصی‌سازی", "کاهش ریسک"],
        parts=[(None, [
            ("مبانی هوش مصنوعی در فین‌تک", ["فین‌تک و بازیگران آن", "یادگیری ماشین به زبان ساده", "داده‌ی مالی: انواع، کیفیت و محدودیت‌ها"]),
            ("تحول فین‌تک و کاربردهای واقعی", ["بانکداری دیجیتال و خدمات شخصی‌سازی‌شده", "کشف تقلب در تراکنش‌ها", "امتیازدهی اعتباری", "مطالعه‌ی موردی شرکت‌های پیشرو"]),
            ("فناوری‌های هوش مصنوعی و ادغام در صنعت", ["پردازش زبان و دستیارهای گفت‌وگو", "معاملات الگوریتمی", "یکپارچه‌سازی مدل با سامانه‌های بانکی از راه API", "پایش مدل پس از استقرار"]),
            ("ریسک، امنیت و هوش مصنوعی مسئولانه", ["تهدیدهای سایبری و حمله به مدل‌ها", "سوگیری و عدالت در تصمیم‌های مالی", "چارچوب‌های مقرراتی و حریم خصوصی", "برنامه‌ی کاهش ریسک"]),
        ])],
        project="تحلیل ریسک یک محصول مالی مبتنی بر هوش مصنوعی و ارائه‌ی برنامه‌ی کنترل آن.",
        refs=[("AI in FinTech: Applications, Risk and Security (EDUCBA، Coursera)", "https://www.coursera.org/learn/ai-in-fintech-applications-risk-and-security")]),

    "ai-in-finance": dict(
        key="fin-ai", color="amber", icon="chart",
        name="هوش مصنوعی در امور مالی",
        en="Artificial Intelligence in Finance",
        title="گواهی هوش مصنوعی در امور مالی: مدل‌ها، NLP و هوش مولد | هوشدان",
        desc="دوره‌ی هوش مصنوعی در مالی: پیش‌بینی، ریسک اعتباری، معاملات، تحلیل اسناد مالی با NLP و مدل‌های زبانی، و حاکمیت هوش مصنوعی. با گواهی هوشدان.",
        lead="از مدل‌های پیش‌بینی و ریسک اعتباری تا تحلیل اسناد مالی با مدل‌های زبانی و ارزیابی مسئولانه‌ی هوش مولد.",
        level="متوسط", audience="تحلیلگران مالی، حسابداران، کارشناسان ریسک و توسعه‌دهندگان؛ آشنایی پایه با آمار کمک می‌کند.",
        outcomes=["انتخاب و ارزیابی مدل‌های یادگیری ماشین برای پیش‌بینی، اعتبار و معاملات",
                  "استخراج موجودیت، موضوع و احساس از اسناد مالی با NLP و مدل‌های زبانی",
                  "ارزیابی کاربردهای هوش مولد با نگاه حاکمیت، ریسک، حریم خصوصی و مقررات"],
        skills=["مدل‌سازی پیش‌بین", "سری زمانی", "یادگیری عمیق", "مدل‌های زبانی", "حاکمیت داده", "مغایرت‌گیری"],
        parts=[(None, [
            ("مبانی هوش مصنوعی در مالی", ["سیر تحول هوش مصنوعی در مالی", "داده‌ی بازار و آماده‌سازی داده", "دسته‌بندی، رگرسیون، خوشه‌بندی و سری زمانی", "مدل‌های عمیق و ریسک اعتباری"]),
            ("هوش مصنوعی مسئولانه و پشته‌ی فناوری مالی", ["عدالت، شفافیت و توضیح‌پذیری", "امنیت، حریم خصوصی و نظارت انسانی", "زیرساخت داده و استقرار مدل", "ملاحظات مقرراتی"]),
            ("ساخت کاربردهای هوشمند مالی", ["معاملات الگوریتمی و آزمون روی داده‌ی گذشته", "NLP برای گزارش‌ها و خبرهای مالی", "استخراج موجودیت و تحلیل احساس", "مدل‌های زبانی بزرگ"]),
            ("تحول و آینده‌ی مالی", ["پیش‌بینی، مغایرت‌گیری و پردازش اسناد", "کشف تقلب", "هوش مولد و عامل‌های خودکار", "فناوری‌های حافظ حریم خصوصی و مهارت‌های آینده"]),
        ])],
        project="ساخت و ارزیابی یک نمونه‌ی کاربردی، مثل مدل ریسک اعتباری یا تحلیلگر خبر مالی.",
        refs=[("Artificial Intelligence in Finance (The Skill Valley، Coursera)", "https://www.coursera.org/learn/artificial-intelligence-finance")]),

    "ai-financial-services": dict(
        key="fin-services", color="red", icon="layers",
        name="تخصص سه‌دوره‌ای: هوش مصنوعی در خدمات مالی",
        en="AI in Financial Services: Foundations through Future Trends",
        title="تخصص هوش مصنوعی در خدمات مالی (سه دوره): مالی باز و آینده | هوشدان",
        desc="مسیر سه‌دوره‌ای هوش مصنوعی در خدمات مالی: مبانی، بانکداری باز و مالی باز، داده‌ی باز، مالی نهفته و مالی هوشمند. سه پروژه و گواهی هوشدان.",
        lead="سه دوره‌ی پیوسته: از مبانی هوش مصنوعی تا بانکداری باز، APIها، مالی نهفته و طراحی خدمات مالی هوشمند و فراگیر.",
        level="مقدماتی تا متوسط", audience="متخصصان مالی، سیاست‌گذاران، کارآفرینان و فناوران؛ برنامه‌نویسی پیش‌نیاز نیست.",
        outcomes=["شناخت فناوری‌های اصلی هوش مصنوعی و اثر آن‌ها بر خدمات مالی",
                  "تحلیل پیامدهای راهبردی، اخلاقی و مقرراتی مالی باز و حق داده‌ی مشتری",
                  "ارزیابی نقش APIها، پلتفرم‌ها و سامانه‌های هوشمند در نوآوری و فراگیری مالی",
                  "طراحی محصول مالی مسئولانه و داده‌محور برای یک مسئله‌ی واقعی"],
        skills=["مالی باز", "حاکمیت داده", "API مالی", "مالی نهفته", "اخلاق داده", "طراحی محصول"],
        parts=[
            ("دوره‌ی ۱: مبانی هوش مصنوعی در خدمات مالی", [
                ("مبانی هوش مصنوعی", ["یادگیری ماشین، یادگیری عمیق و NLP", "توانایی‌ها و محدودیت‌ها"]),
                ("داده و روش‌های یادگیری", ["نقش داده در آموزش مدل", "یادگیری نظارت‌شده، بدون نظارت و تقویتی"]),
                ("کاربرد در خدمات مالی", ["کشف تقلب و اعتبارسنجی", "خدمت به مشتری و گفت‌وگوگرها", "معاملات و مدیریت دارایی"]),
                ("مرور و ارزیابی", ["ریسک و اخلاق", "پروژه: تحلیل حرفه‌ای یک کاربرد هوش مصنوعی"])]),
            ("دوره‌ی ۲: طراحی آینده‌ی مالی", [
                ("آشنایی با بانکداری باز و مالی باز", ["مفاهیم، تاریخچه و بازیگران"]),
                ("از بانکداری باز تا مالی باز", ["اقتصاد داده‌محور", "گسترش به بیمه، بازنشستگی و سرمایه‌گذاری"]),
                ("اهداف، اصول و سیاست‌گذاری", ["چارچوب‌های مقرراتی در جهان", "رضایت دیجیتال مشتری"]),
                ("لایه‌ی API", ["دسترسی امن و تعامل‌پذیری", "از داده تا اقدام"]),
                ("مالی باز در عمل", ["راهبردهای منطقه‌ای", "درس‌هایی برای بازارهای نوظهور"]),
                ("مرور و ارزیابی", ["پروژه: پیشنهاد سیاستی مالی باز"])]),
            ("دوره‌ی ۳: داده‌ی باز و مالی هوشمند", [
                ("تکامل داده‌ی باز در مالی", ["داده‌ی باز، مالی باز و داده‌ی هوشمند", "تجربه‌ی بریتانیا، هند، برزیل و استرالیا"]),
                ("زیست‌بوم‌های مالی هوشمندتر", ["خدمات بی‌درنگ و شخصی", "ترکیب منابع داده برای دسترسی به اعتبار"]),
                ("مالی نهفته و پلتفرمی‌شدن", ["مالیِ نامرئی درون محصولات دیگر", "واسطه‌زدایی و رقابت پلتفرم‌ها"]),
                ("تحول، طراحی و اثر واقعی", ["تصمیم‌های جعبه‌سیاه و شکاف‌های مقرراتی", "نابرابری داده و طراحی فراگیر"]),
                ("مرور و ارزیابی", ["پروژه: طرح مفهومی یک خدمت مالی نهفته و فراگیر"])]),
        ],
        project="سه پروژه‌ی کاربردی: تحلیل یک کاربرد هوش مصنوعی، پیشنهاد سیاستی مالی باز و طرح مفهومی یک خدمت مالی هوشمند.",
        refs=[("تخصص AI in Financial Services (Saïd Business School، Coursera)", "https://www.coursera.org/specializations/ai-financial-services-foundations-future-trends"),
              ("دوره‌ی AI Fundamentals in Financial Services", "https://www.coursera.org/learn/ai-financial-services")]),

    "fintech-shaping-finance": dict(
        key="fin-world", color="yellow", icon="globe",
        name="فین‌تک: شکل‌دهی به دنیای مالی",
        en="FinTech: Shaping the Financial World",
        title="دوره‌ی فین‌تک: شکل‌دهی به دنیای مالی (۱۲ جلسه) | هوشدان",
        desc="دوازده جلسه درباره‌ی فین‌تک: هوش مصنوعی، API باز، بلاک‌چین، پرداخت، اعتبار، بانک‌های چالشگر، بازار سرمایه و بیمه. با گواهی هوشدان.",
        lead="فناوری‌های تازه مدل کسب‌وکار مالی را عوض می‌کنند. در دوازده جلسه فناوری‌ها، بازیگران، مقررات و رقابت را بررسی می‌کنیم.",
        level="متوسط تا پیشرفته", audience="مدیران، دانشجویان مدیریت و مالی، بنیان‌گذاران و فناوران.",
        outcomes=["شناخت روندهای فناورانه‌ی اثرگذار بر خدمات مالی",
                  "تحلیل رقابت و همکاری استارتاپ‌ها، غول‌های فناوری و نهادهای مالی سنتی",
                  "ارزیابی فرصت‌ها در پرداخت، اعتبار، معاملات، بیمه و مدیریت ریسک"],
        skills=["راهبرد فین‌تک", "API باز", "بلاک‌چین", "پرداخت", "وام‌دهی", "بیمه"],
        parts=[(None, [
            ("مقدمه و روندهای کلیدی فناوری", ["نیروهای اقتصادی گسترش فین‌تک", "ساختار بازار"]),
            ("هوش مصنوعی، یادگیری ماشین و یادگیری عمیق", ["مفاهیم برای تصمیم‌گیران"]),
            ("هوش مصنوعی در مالی", ["کاربردها، مزیت رقابتی و ریسک"]),
            ("APIهای باز و کانال‌های بازاریابی", ["بانکداری باز و تجربه‌ی مشتری"]),
            ("بلاک‌چین و رمزارز", ["دفترکل توزیع‌شده، کاربردها و محدودیت‌ها"]),
            ("پرداخت‌ها", ["کارت، کیف پول و پرداخت لحظه‌ای"]),
            ("اعتبار و وام‌دهی", ["داده‌های جایگزین و وام‌دهی پلتفرمی"]),
            ("بانک‌های چالشگر", ["بانک تمام‌دیجیتال و مدل درآمد"]),
            ("معاملات و بازار سرمایه", ["خودکارسازی و مشاور رباتیک"]),
            ("بیمه و فناوری بیمه", ["قیمت‌گذاری و خسارت هوشمند"]),
            ("بحران‌ها و تاب‌آوری مالی", ["مطالعه‌ی موردی: همه‌گیری کرونا"]),
            ("جمع‌بندی", ["ارائه‌ی پژوهش گروهی"]),
        ])],
        project="پژوهش گروهی (۴۰٪)، تحلیل کسب‌وکار فردی (۳۰٪) و مشارکت در کلاس (۳۰٪).",
        refs=[("MIT OpenCourseWare 15.S08: FinTech: Shaping the Financial World، بهار ۲۰۲۰", "https://ocw.mit.edu/courses/15-s08-fintech-shaping-the-financial-world-spring-2020/pages/intro-and-key-trends/")]),
}

SPEC = "ai-financial-services"
# The courses inside the specialisation; the modules are the matching part of CERTS[SPEC].
SUBCOURSES = {
    "ai-fs-fundamentals": dict(
        key="fin-s1", part=0, name="مبانی هوش مصنوعی در خدمات مالی", en="AI Fundamentals in Financial Services",
        lead="فناوری‌های اصلی هوش مصنوعی، داده و روش‌های یادگیری، و کاربرد آن‌ها در بانک و بیمه.",
        outcomes=["شناخت یادگیری ماشین، یادگیری عمیق، NLP، بینایی ماشین، رباتیک و سامانه‌های خبره",
                  "شناخت انواع داده، ویژگی‌های کلان‌داده و روش‌های اصلی یادگیری ماشین",
                  "تحلیل کاربردها در کشف تقلب، اعتبارسنجی، خدمت به مشتری و معاملات الگوریتمی",
                  "دیدن چالش‌های استقرار این فناوری‌ها در نهادهای مالی"],
        project="تحلیل مکتوب و حرفه‌ای یک کاربرد هوش مصنوعی در خدمات مالی.",
        url="https://www.coursera.org/learn/ai-financial-services"),
    "ai-fs-future-of-finance": dict(
        key="fin-s2", part=1, name="طراحی آینده‌ی مالی: از بانکداری باز تا مالی باز", en="Designing the Future of Finance",
        lead="زیرساخت دسترسی به داده، APIها و مدل‌های پلتفرمی که طراحی خدمات مالی را دگرگون می‌کنند.",
        outcomes=["توضیح تحول زیرساخت مالی از نهادهای سنتی تا زیست‌بوم‌های باز و پلتفرمی",
                  "شناخت اصول، اهداف و چارچوب‌های مقرراتی بانکداری باز و مالی باز",
                  "ارزیابی نقش دسترسی به داده و تعامل‌پذیری در کاربردهای هوش مصنوعی",
                  "تحلیل نمونه‌های واقعی اجرای مالی باز در کشورهای مختلف",
                  "شناخت فرصت‌ها و چالش‌های مالی نهفته، واسطه‌زدایی و رقابت پلتفرم‌ها"],
        project="تدوین یک پیشنهاد سیاستی برای مالی باز.",
        url="https://www.coursera.org/learn/designing-the-future-of-finance"),
    "ai-fs-open-data": dict(
        key="fin-s3", part=2, name="داده‌ی باز و مالی هوشمند", en="Open Data and Intelligent Finance",
        lead="مالی داده‌محور و هوشمند و طراحی سامانه‌هایی که کارآمد، اخلاقی و فراگیر باشند.",
        outcomes=["توضیح اصول داده‌ی باز، مالی باز و داده‌ی هوشمند",
                  "تحلیل اجزای فنی، حقوقی و اخلاقی زیست‌بوم مالی داده‌محور",
                  "ارزیابی نقش هوش مصنوعی و ترکیب داده‌ها در شخصی‌سازی، اعتبار و ارائه‌ی خدمت",
                  "بررسی ابتکارهای داده‌ی هوشمند در بریتانیا، هند، برزیل و استرالیا",
                  "شناخت ریسک‌های رضایت، حریم خصوصی، نابرابری داده و حاکمیت",
                  "طراحی راهبرد مسئولانه و فراگیر اشتراک داده"],
        project="طرح مفهومی یک خدمت مالی نهفته، هوشمند و فراگیر.",
        url="https://www.coursera.org/learn/open-data-and-intelligent-finance"),
}


def sub_cards() -> str:
    cards = []
    for i, (slug, s) in enumerate(SUBCOURSES.items(), 1):
        n = len(CERTS[SPEC]["parts"][s["part"]][1])
        cards.append(f'<a class="cert-card c-red" href="/{slug}"><span class="body"><span class="meta">دوره‌ی {fa(i)} از ۳ · {fa(n)} ماژول</span>'
                     f'<strong>{escape(s["name"])}</strong><small dir="ltr">{escape(s["en"])}</small><small>{escape(s["lead"])}</small>'
                     '<span class="go">مشاهده‌ی دوره</span></span></a>')
    return f'<div class="certs">{"".join(cards)}</div>'


def _sub_page(i: int, s: dict, form: str, facts: str) -> str:
    modules = CERTS[SPEC]["parts"][s["part"]][1]
    return f"""<p class="actions"><a class="btn dark" href="#register">پیش‌ثبت‌نام</a><a class="btn" href="/{SPEC}">هر سه دوره‌ی تخصص</a></p>
<p>دوره‌ی {fa(i)} از سه دوره‌ی <a href="/{SPEC}">تخصص هوش مصنوعی در خدمات مالی</a>.</p>
<h2>چه چیزی یاد می‌گیرید؟</h2><ul class="ticks">{"".join(f"<li>{escape(o)}</li>" for o in s["outcomes"])}</ul>
<h2>سرفصل‌ها</h2>{_syllabus(dict(parts=[(None, modules)]))}
<h2>پروژه</h2><p>{escape(s["project"])}</p>
<h2>گواهی</h2><p>پس از شرکت در کلاس‌ها و قبولی در پروژه، گواهی پایان دوره‌ی هوشدان دریافت می‌کنید. این گواهی مدرک دانشگاهی نیست.</p>
<h2>زمان‌بندی و شهریه</h2>{facts}
<h2 id="register">پیش‌ثبت‌نام</h2><p>فرم زیر را پر کنید؛ با شما تماس می‌گیریم.</p>{form}
<h2>منبع مطالعه‌ی بیشتر</h2><ul><li><a href="{s["url"]}" rel="noopener nofollow" target="_blank" dir="ltr">{escape(s["en"])} (Saïd Business School, Coursera)</a></li></ul>
<p class="disclaimer">{DISCLAIMER}</p>"""


DISCLAIMER = ("این دوره و گواهی آن متعلق به هوشدان است. هوشدان وابسته به Coursera، EDUCBA، The Skill Valley، دانشگاه آکسفورد یا MIT نیست "
              "و گواهی یا مدرک آن‌ها را صادر نمی‌کند. منابع زیر برای مطالعه‌ی بیشتر معرفی شده‌اند و ترتیب سرفصل‌ها با الهام از آن‌ها تنظیم شده است.")

_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(n) -> str:
    return str(n).translate(_FA)


def _count(c: dict) -> str:
    modules = sum(len(m) for _, m in c["parts"])
    if len(c["parts"]) > 1:
        return f"{fa(len(c['parts']))} دوره · {fa(modules)} ماژول"
    return f"{fa(modules)} ماژول" if modules < 12 else f"{fa(modules)} جلسه"


def cards() -> str:
    return '<div class="certs">' + "".join(
        f'<a class="cert-card c-{c["color"]}" href="/{slug}"><span class="art" aria-hidden="true"><i class="spr spr-{c["icon"]}"></i></span>'
        f'<span class="body"><span class="meta">{_count(c)} · {c["level"]}</span><strong>{escape(c["name"])}</strong>'
        f'<small dir="ltr">{escape(c["en"])}</small><span class="go">مشاهده‌ی سرفصل</span></span></a>'
        for slug, c in CERTS.items()) + "</div>"


def certificate_sample(title: str) -> str:
    return f"""<figure class="diploma" aria-label="نمونه‌ی گواهی پایان دوره">
<span class="stamp">نمونه</span><span class="brand">هوشدان</span><span class="small">گواهی پایان دوره</span>
<span class="who">نام و نام خانوادگی شما</span><span class="small">دوره‌ی زیر را با ارائه‌ی پروژه‌ی پایانی گذرانده است:</span>
<span class="course">{escape(title)}</span><span class="foot"><span>تاریخ صدور</span><span>امضای مدرس</span></span></figure>"""


def _syllabus(c: dict) -> str:
    out = []
    for part, modules in c["parts"]:
        if part:
            out.append(f"<h3>{part}</h3>")
        rows = "".join(
            f'<details class="mod"{" open" if i == 1 else ""}><summary><span class="num">{fa(i)}</span>{escape(t)}</summary>'
            f'<ul>{"".join(f"<li>{escape(x)}</li>" for x in topics)}</ul></details>'
            for i, (t, topics) in enumerate(modules, 1))
        out.append(f'<div class="mods">{rows}</div>')
    return "".join(out)


def _page(slug: str, c: dict, form: str, facts: str) -> str:
    refs = "".join(f'<li><a href="{u}" rel="noopener nofollow" target="_blank">{escape(n)}</a></li>' for n, u in c["refs"])
    return f"""<p class="actions"><a class="btn dark" href="#register">پیش‌ثبت‌نام</a><a class="btn" href="/{HUB}">همه‌ی گواهی‌های فین‌تک</a></p>
<div class="facts"><div><b>ساختار</b>{_count(c)}</div><div><b>سطح</b>{c['level']}</div><div><b>برگزاری</b>حضوری در تهران یا آنلاین</div><div><b>گواهی</b>پایان دوره‌ی هوشدان</div></div>
<h2>چه چیزی یاد می‌گیرید؟</h2>
<ul class="ticks">{"".join(f"<li>{escape(o)}</li>" for o in c["outcomes"])}</ul>
<p class="tags">{"".join(f"<span>{escape(s)}</span>" for s in c["skills"])}</p>
<h2>مناسب چه کسانی است؟</h2><p>{escape(c['audience'])}</p>
{"<h2>سه دوره‌ی این تخصص</h2>" + sub_cards() if slug == SPEC else ""}
<h2>سرفصل‌ها</h2>{_syllabus(c)}
<h2>پروژه و ارزیابی</h2><p>{escape(c['project'])}</p>
<h2>گواهی</h2><p>پس از شرکت در کلاس‌ها و قبولی در پروژه‌ی پایانی، گواهی پایان دوره‌ی هوشدان دریافت می‌کنید. این گواهی مدرک دانشگاهی نیست.</p>
{certificate_sample(c['name'])}
<h2>زمان‌بندی و شهریه</h2>{facts}
<h2 id="register">پیش‌ثبت‌نام</h2><p>فرم زیر را پر کنید؛ با شما تماس می‌گیریم.</p>{form}
<h2>منابع مطالعه‌ی بیشتر</h2><ul>{refs}</ul><p class="disclaimer">{DISCLAIMER}</p>"""


def pages(form, facts, script: str, style: str) -> dict:
    """form(key) and facts(key) come from courses.py so every course shares one registration flow."""
    out = {HUB: dict(
        title="گواهی هوش مصنوعی در فین‌تک | چهار دوره‌ی تخصصی هوشدان",
        desc="گواهی‌های هوش مصنوعی در فین‌تک هوشدان: ریسک و امنیت، هوش مصنوعی در مالی، تخصص سه‌دوره‌ای خدمات مالی و فین‌تک. حضوری یا آنلاین.",
        h1="گواهی‌های هوش مصنوعی در فین‌تک", eyebrow="فین‌تک + هوش مصنوعی", color="orange",
        lead="چهار برنامه‌ی آموزشی برای کسانی که می‌خواهند هوش مصنوعی را در بانک، پرداخت، اعتبار، سرمایه‌گذاری و بیمه به کار ببرند.",
        body=f"""{style}<p class="actions"><a class="btn dark" href="#register">پیش‌ثبت‌نام</a></p>
<h2>برنامه‌ها</h2>{cards()}
<h2>دوره‌های تخصص خدمات مالی</h2>{sub_cards()}
<h2>از کدام شروع کنم؟</h2>
<table><tr><th>اگر…</th><th>پیشنهاد</th></tr>
<tr><td>تازه‌کارید و دغدغه‌ی ریسک و امنیت دارید</td><td><a href="/ai-fintech-risk-security">کاربردها، ریسک و امنیت</a></td></tr>
<tr><td>با داده و تحلیل مالی کار می‌کنید</td><td><a href="/ai-in-finance">هوش مصنوعی در امور مالی</a></td></tr>
<tr><td>مسیر کامل تا مالی باز می‌خواهید</td><td><a href="/ai-financial-services">تخصص سه‌دوره‌ای</a></td></tr>
<tr><td>نگاه راهبردی به کل صنعت می‌خواهید</td><td><a href="/fintech-shaping-finance">شکل‌دهی به دنیای مالی</a></td></tr></table>
<h2 id="register">پیش‌ثبت‌نام</h2><p>دوره را انتخاب کنید؛ برای زمان‌بندی و شهریه با شما تماس می‌گیریم.</p>{form("fin-risk")}
<p class="disclaimer">{DISCLAIMER}</p>{script}""")}
    for slug, c in CERTS.items():
        out[slug] = dict(title=c["title"], desc=c["desc"], h1=c["name"], lead=c["lead"], eyebrow=c["en"], color=c["color"],
                         parent=(HUB, "گواهی‌های فین‌تک"), body=style + _page(slug, c, form(c["key"]), facts(c["key"])) + script)
    for i, (slug, s) in enumerate(SUBCOURSES.items(), 1):
        out[slug] = dict(title=f"دوره‌ی {s['name']} | هوشدان", desc=f"{s['lead']} دوره‌ی {fa(i)} از تخصص سه‌دوره‌ای هوش مصنوعی در خدمات مالی هوشدان.",
                         h1=s["name"], lead=s["lead"], eyebrow=s["en"], color="red", parent=(SPEC, "تخصص خدمات مالی"),
                         body=style + _sub_page(i, s, form(s["key"]), facts(s["key"])) + script)
    return out
