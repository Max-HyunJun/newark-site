#!/usr/bin/env python3
"""newarklabs.io 앱 소개·글 페이지를 만든다. 표준 라이브러리만 쓴다.

    python3 site-build/build.py fill <krv.tsv.gz> <bundle.json>   말씀 본문·영어 문장 뜻을 앱 원본에서 채운다
    python3 site-build/build.py build                             content/*.json → HTML, sitemap.xml, robots.txt, llms.txt
    python3 site-build/build.py check [<krv.tsv.gz> <bundle.json>]  페이지 검사. 원본을 주면 글자까지 대조한다

글을 더할 때는 content/<앱>-<이름>.json만 만들고 fill → build → check 순서로 돌린다. 만들어진 HTML은 손으로 고치지 않는다.
첫 화면(/index.html)은 손으로 쓴 파일이고, 글 목록 부분(<!-- articles:앱 -->)만 채운다.
"""
import glob
import gzip
import html
import json
import os
import re
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = "https://newarklabs.io"
APPLE_PT = ""  # App Store Connect 제공자 토큰(숫자). 공개 링크에 들어가는 값이라 비밀이 아니다
KRV = "성경전서 개역한글판 © 대한성서공회 1961"
BOOKS = ("창세기 출애굽기 레위기 민수기 신명기 여호수아 사사기 룻기 사무엘상 사무엘하 열왕기상 열왕기하 역대상 역대하 에스라 "
         "느헤미야 에스더 욥기 시편 잠언 전도서 아가 이사야 예레미야 예레미야애가 에스겔 다니엘 호세아 요엘 아모스 오바댜 요나 미가 "
         "나훔 하박국 스바냐 학개 스가랴 말라기 마태복음 마가복음 누가복음 요한복음 사도행전 로마서 고린도전서 고린도후서 갈라디아서 "
         "에베소서 빌립보서 골로새서 데살로니가전서 데살로니가후서 디모데전서 디모데후서 디도서 빌레몬서 히브리서 야고보서 "
         "베드로전서 베드로후서 요한일서 요한이서 요한삼서 유다서 요한계시록").split()
# 공개 문구 금지어(회사 규칙). 앱별로 다르다.
BANNED = {
    "all": r"\b(ever|forever|grind|grinding|real[- ]time)\b|no ads\b|광고가 없|광고 없음|100%",
    "holy": r"평생|할인|이벤트|무료|개역한글(?!판 © 대한성서공회 1961)",
    "haru": r"다운로드|원어민 검수|키즈|아이랑|우리 아이 영어|for kids|엄마표|하루 한 줄(?!씩)|미국인|캐나다인",
    "becom": r"lifetime|\$\d|free trial|no feed",
}
T = {
    "ko": {"home": "뉴아크", "get": "앱 받기", "feat": "이런 기능이 있어요", "faq": "자주 묻는 질문", "more": "함께 읽어 보세요", "upd": "고친 날짜", "ios": "App Store에서 받기", "android": "Google Play에서 받기", "tm": "Apple과 Apple 로고는 미국과 다른 국가 및 지역에 등록된 Apple Inc.의 상표이며, App Store는 Apple Inc.의 서비스 표시입니다. Google Play 및 Google Play 로고는 Google LLC의 상표입니다."},
    "en": {"home": "New Ark", "get": "Get the app", "feat": "What you can do", "faq": "FAQ", "more": "Read next", "upd": "Updated", "ios": "Get it on the App Store", "android": "Get it on Google Play", "tm": "Apple and the Apple logo are trademarks of Apple Inc., registered in the U.S. and other countries. App Store is a service mark of Apple Inc. Google Play and the Google Play logo are trademarks of Google LLC."},
}
ORG = {"@type": "Organization", "@id": SITE + "/#org", "name": "New Ark", "alternateName": "뉴아크", "url": SITE + "/", "email": "support@newarklabs.io"}
e = html.escape


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def apps():
    return load(os.path.join(HERE, "content", "apps.json"))


def article_paths():
    return sorted(p for p in glob.glob(os.path.join(HERE, "content", "*.json")) if not p.endswith("apps.json"))


def articles():
    return sorted((load(p) for p in article_paths()), key=lambda a: (a["app"], a["published"], a["slug"]))


def write(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


# ---------- 원본 ----------
def sources(krv, bundle):
    with gzip.open(krv, "rt", encoding="utf-8") as f:
        verses = dict(line.rstrip("\n").split("\t", 1) for line in f if "\t" in line)
    lines = {i["english"]: i for i in load(bundle)["items"] if i.get("status") == "published"}
    return verses, lines


def verse_text(ref, verses):
    m = re.match(r"^(\S+) (\d+):(\d+)(?:-(\d+))?$", ref)
    a = int(m[3])
    return " ".join(verses[f"{BOOKS.index(m[1]) + 1}{int(m[2]):03d}{v:03d}"] for v in range(a, int(m[4] or a) + 1))


def source_values(item, verses, lines):
    if "ref" in item:
        return {"text": verse_text(item["ref"], verses)}
    src = lines.get(item["en"])
    if not src:
        raise SystemExit(f"앱의 무료 표현 목록에 없는 문장: {item['en']}")
    return {"ko": src["korean"]}


def fill(krv, bundle):
    verses, lines = sources(krv, bundle)
    for p in article_paths():
        a = load(p)
        for it in a["items"]:
            it.update(source_values(it, verses, lines))
        with open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(a, ensure_ascii=False, indent=2) + "\n")
        print("채움", os.path.basename(p), len(a["items"]))


# ---------- 화면 ----------
CSS = """*{box-sizing:border-box}
:root{--bg:#fdf9f5;--fg:#17130f;--mu:#665f57;--cd:#fff;--ln:#e8e0d5}
@media(prefers-color-scheme:dark){:root{--bg:#0f0d0b;--fg:#f7f2ec;--mu:#aca497;--cd:#1a1714;--ln:#302b25}}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.75 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic","Segoe UI",Helvetica,Arial,sans-serif;word-break:keep-all;overflow-wrap:break-word}
main,nav,footer{max-width:720px;margin:0 auto;padding-inline:20px}
nav{display:flex;gap:8px;flex-wrap:wrap;padding-block:20px;font-size:.95rem;color:var(--mu)}
a{color:var(--ac);text-underline-offset:3px}
nav a{color:inherit;text-decoration:none}nav a:hover{text-decoration:underline}
.top{display:flex;gap:18px;align-items:center;margin:28px 0 20px}
.top img{width:80px;height:80px;border-radius:18px;flex:none}
.top p{margin:4px 0 0;color:var(--mu);text-wrap:balance}
h1{font-size:clamp(1.7rem,5.4vw,2.3rem);line-height:1.3;margin:0;text-wrap:balance}
article>h1{margin:28px 0 16px}
h2{font-size:1.35rem;line-height:1.4;margin:52px 0 16px;text-wrap:balance}
h3{font-size:1.08rem;margin:0 0 4px}
.answer{font-size:1.08rem;margin:0 0 24px}
.intro{margin:32px 0 0}
.get{--h:clamp(40px,calc((100vw - 52px)/7.61),48px);display:flex;flex-wrap:wrap;gap:4px;margin:0 0 8px calc(var(--h)*-.25 - 2px)}
.get a{display:flex;padding:calc(var(--h)*.25);border:2px solid transparent;border-radius:16px}
.get img{display:block;height:var(--h);width:auto}
.get .gp-ko{height:calc(var(--h)*250/192);margin:calc(var(--h)*-29/192) 0}
.get .gp-en{height:calc(var(--h)*250/168);margin:calc(var(--h)*-41/168)}
.get.picked{margin-left:0}
.get.picked a{border-color:var(--ln)}
.get.picked .mine{border-color:var(--ac)}
.shots{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:32px 0 0}
.shots img{width:100%;height:auto;display:block;border-radius:14px;border:1px solid var(--ln)}
.feat{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:22px 28px}
.feat p,.faq p{margin:0;color:var(--mu)}
.item{padding:26px 0;border-top:1px solid var(--ln)}
.item p{margin:0}
.when{color:var(--mu);font-size:.95rem}
blockquote{margin:12px 0;font:1.22rem/1.8 "AppleMyungjo","Nanum Myeongjo","Noto Serif KR",serif}
.en{font-size:1.3rem;font-weight:600;line-height:1.45;margin:6px 0 0!important}
.ko{color:var(--ac);margin:2px 0 12px!important}
.faq>div{padding:16px 0;border-top:1px solid var(--ln)}
.list{padding:0;margin:0;list-style:none}
.list li{padding:12px 0;border-top:1px solid var(--ln)}
.app{display:flex;gap:16px;align-items:center;background:var(--cd);border:1px solid var(--ln);border-radius:18px;padding:20px;margin:48px 0 0}
.app>img{width:64px;height:64px;border-radius:15px;flex:none}
.app p{margin:0 0 10px}
.src,footer{font-size:.9rem;color:var(--mu)}
footer{margin-top:64px;padding-block:20px 40px;border-top:1px solid var(--ln)}
footer a{color:inherit;margin-right:14px}
@media(max-width:480px){.app{flex-direction:column;align-items:flex-start}
.top{margin-top:8px}
.shots{display:flex;overflow-x:auto;scroll-snap-type:x proximity;margin:24px -20px 0;padding:0 20px;scroll-padding:0 20px}
.shots img{flex:0 0 58%;width:58%;scroll-snap-align:start}}
"""


def play(url, campaign, source="newarklabs", medium="web"):
    """Play Console에서 사이트 유입을 볼 수 있게 표시를 붙인다."""
    return url + "&referrer=" + quote(f"utm_source={source}&utm_medium={medium}&utm_campaign={campaign}", safe="")


def appstore(url, campaign):
    """App Store Connect 캠페인 링크. 제공자 토큰(pt)은 ASC에서 캠페인 링크를 처음 만들 때 나온다. 비어 있으면 일반 링크로 둔다."""
    return f"{url}?pt={APPLE_PT}&ct={campaign}&mt=8" if APPLE_PT else url


# 방문한 휴대폰에 맞는 배지를 테두리로 표시한다. 자동 이동은 하지 않는다.
# 인스타그램에서 왔으면 스토어 주소를 data-ig로 바꿔 설치를 따로 센다. 스크립트가 꺼져 있어도 두 버튼은 그대로 쓸 수 있다.
PICK_JS = """(function(){
var u=navigator.userAgent,os=/android/i.test(u)?"android":/iphone|ipad|ipod/i.test(u)||/macintosh/i.test(u)&&navigator.maxTouchPoints>1?"ios":"";
var ig=/instagram/i.test(u)||/^https?:\\/\\/([a-z0-9-]+\\.)*instagram\\.com(\\/|$)/i.test(document.referrer)||/[?&]utm_source=instagram(&|$)/i.test(location.search);
document.querySelectorAll(".get").forEach(function(g){
var m=os&&g.querySelector('[data-os="'+os+'"]');
if(m){g.classList.add("picked");m.classList.add("mine")}
if(ig)g.querySelectorAll("[data-ig]").forEach(function(a){a.href=a.getAttribute("data-ig")})
})})()"""


# 공식 배지. 각 스토어에서 받은 원본이며 자르거나 색을 바꾸지 않는다. App Store를 먼저 두고,
# 배지 높이의 1/4은 비워 둔다(Apple 가이드). 그래서 테두리도 그 바깥에 그린다.
# 받은 곳: toolbox.marketingtools.apple.com(SVG), play.google.com/intl/<언어>/badges(PNG, 둘레에 투명 여백이 있음)
BADGE = {"ios": ("app-store_{}.svg", {"ko": (130, 40), "en": (120, 40)}), "android": ("google-play_{}.png", {"ko": (646, 250), "en": (646, 250)})}


def badge(os_, lang):
    name, size = BADGE[os_]
    cls = f' class="gp-{lang}"' if os_ == "android" else ""
    return f'<img{cls} src="/assets/badges/{name.format(lang)}" alt="{T[lang][os_]}" width="{size[lang][0]}" height="{size[lang][1]}">'


def buttons(app, key, campaign):
    links = [("ios", appstore(app["ios"], f"web-{campaign}"), appstore(app["ios"], f"instagram-{key}")),
             ("android", play(app["android"], campaign), play(app["android"], key, "instagram", "social"))]
    return '<div class="get">' + "".join(
        f'<a data-os="{os_}" href="{e(web)}"' + (f' data-ig="{e(ig)}"' if ig != web else "") + f">{badge(os_, app['lang'])}</a>" for os_, web, ig in links) + "</div>"


def faq_html(items):
    return '<div class="faq">' + "".join(f"<div><h3>{e(q)}</h3><p>{e(a)}</p></div>" for q, a in items) + "</div>"


def faq_ld(items):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}


def app_ld(app, key):
    return {"@type": "MobileApplication", "@id": f"{SITE}/{key}/#app", "name": app["name"], "url": f"{SITE}/{key}/", "description": app["description"],
            "applicationCategory": app["category"], "operatingSystem": "iOS, Android", "inLanguage": app["lang"],
            "image": f"{SITE}/assets/{key}-icon.png", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW" if app["lang"] == "ko" else "USD"},
            "sameAs": [app["ios"], app["android"]], "publisher": {"@id": SITE + "/#org"}}


def crumbs(*pairs):
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(pairs)]}


def page(app, key, path, title, desc, body, graph, kind):
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")
    legal = "".join(f'<a href="{u}">{e(n)}</a>' for n, u in app["legal"])
    crumb = f'<a href="/">{T[app["lang"]]["home"]}</a>' + (f'<span aria-hidden="true">/</span><a href="/{key}/">{e(app["name"])}</a>' if path != f"/{key}/" else "")
    return f"""<!doctype html>
<html lang="{app['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}{path}">
<link rel="icon" href="/assets/{key}-icon.png">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="New Ark">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}/assets/{key}-icon.png">
<link rel="stylesheet" href="/assets/site.css">
<style>:root{{--ac:{app['accent']};--on:#fff}}@media(prefers-color-scheme:dark){{:root{{--ac:{app['accent_dark']};--on:#17130f}}}}</style>
<script type="application/ld+json">{ld}</script>
</head>
<body>
<nav>{crumb}</nav>
<main>
{body}
</main>
<footer>{legal}<a href="mailto:support@newarklabs.io">support@newarklabs.io</a><p>© 2026 New Ark<br>{T[app["lang"]]["tm"]}</p></footer>
<script>{PICK_JS}</script>
</body>
</html>
"""


def app_page(key, app, arts):
    t, path = T[app["lang"]], f"/{key}/"
    b = [f'<div class="top"><img src="/assets/{key}-icon.png" alt="{e(app["name"])}" width="80" height="80"><div><h1>{e(app["name"])}</h1><p>{e(app["tagline"])}</p></div></div>', buttons(app, key, key)]
    if app["shots"]:
        b.append('<div class="shots">' + "".join(f'<img src="/assets/{f}" alt="{e(alt)}" width="{image_size(f)[0]}" height="{image_size(f)[1]}">' for f, alt in app["shots"]) + "</div>")
    b.append(f'<p class="answer intro">{e(app["answer"])}</p>')
    b.append(f'<h2>{t["feat"]}</h2><div class="feat">' + "".join(f"<div><h3>{e(n)}</h3><p>{e(d)}</p></div>" for n, d in app["features"]) + "</div>")
    links = [(a["title"], f"/{key}/{a['slug']}/") for a in arts] + [tuple(x) for x in app.get("links", [])]
    if links:
        b.append(f'<h2>{e(app["articles_title"])}</h2><ul class="list">' + "".join(f'<li><a href="{u}">{e(n)}</a></li>' for n, u in links) + "</ul>")
    b.append(f'<h2>{t["faq"]}</h2>' + faq_html(app["faq"]))
    return page(app, key, path, app["title"], app["description"], "\n".join(b), [ORG, app_ld(app, key), faq_ld(app["faq"]), crumbs(("New Ark", "/"), (app["name"], path))], "website")


def item_html(it):
    if "ref" in it:
        return f'<section class="item"><p class="when">{e(it["when"])}</p><h2 style="margin:0">{e(it["ref"])}</h2><blockquote>{e(it["text"])}</blockquote><p>{e(it["note"])}</p></section>'
    return f'<section class="item"><p class="en" lang="en">{e(it["en"])}</p><p class="ko">{e(it["ko"])}</p><p>{e(it["note"])}</p></section>'


def article_page(a, app, siblings):
    key, t, path = a["app"], T[app["lang"]], f"/{a['app']}/{a['slug']}/"
    b = [f'<article><h1>{e(a["title"])}</h1>', f'<p class="answer">{e(a["answer"])}</p>']
    b += [item_html(it) for it in a["items"]]
    if any("ref" in it for it in a["items"]):
        b.append(f'<p class="src">성경 본문: {KRV}</p>')
    b.append(f'<h2>{e(a["howto_title"])}</h2><ol>' + "".join(f"<li>{e(s)}</li>" for s in a["howto"]) + "</ol>")
    b.append(f'<h2>{t["faq"]}</h2>' + faq_html(a["faq"]))
    b.append(f'<p class="src">{t["upd"]} <time datetime="{a["updated"]}">{a["updated"]}</time> · {t["home"]}</p></article>')
    b.append(f'<aside class="app"><img src="/assets/{key}-icon.png" alt="" width="64" height="64"><div><p><a href="/{key}/"><strong>{e(app["name"])}</strong></a><br>{e(app["tagline"])}</p>{buttons(app, key, a["slug"])}</div></aside>')
    if siblings:
        b.append(f'<h2>{t["more"]}</h2><ul class="list">' + "".join(f'<li><a href="/{key}/{s["slug"]}/">{e(s["title"])}</a></li>' for s in siblings) + "</ul>")
    ld = {"@type": "Article", "headline": a["title"], "description": a["description"], "datePublished": a["published"], "dateModified": a["updated"], "inLanguage": app["lang"],
          "mainEntityOfPage": SITE + path, "image": f"{SITE}/assets/{key}-icon.png", "author": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"}, "about": {"@id": f"{SITE}/{key}/#app"}}
    return page(app, key, path, f"{a['title']} | {app['name']}", a["description"], "\n".join(b), [ORG, ld, app_ld(app, key), faq_ld(a["faq"]), crumbs(("New Ark", "/"), (app["name"], f"/{key}/"), (a["title"], path))], "article")


def image_size(name):
    """webp(VP8/VP8L/VP8X) 크기. 화면이 밀리지 않게 width·height를 적는다."""
    d = open(os.path.join(ROOT, "assets", name), "rb").read(30)
    if d[12:16] == b"VP8 ":
        return int.from_bytes(d[26:28], "little") & 0x3FFF, int.from_bytes(d[28:30], "little") & 0x3FFF
    if d[12:16] == b"VP8X":
        return int.from_bytes(d[24:27], "little") + 1, int.from_bytes(d[27:30], "little") + 1
    n = int.from_bytes(d[21:25], "little")
    return (n & 0x3FFF) + 1, (n >> 14 & 0x3FFF) + 1


def build():
    A, arts = apps(), articles()
    write("assets/site.css", CSS)
    urls = [("/", max(a["updated"] for a in arts))]
    for key, app in A.items():
        mine = [a for a in arts if a["app"] == key]
        write(f"{key}/index.html", app_page(key, app, mine))
        urls.append((f"/{key}/", max([a["updated"] for a in mine], default=urls[0][1])))
        for a in mine:
            write(f"{key}/{a['slug']}/index.html", article_page(a, app, [s for s in mine if s is not a]))
            urls.append((f"/{key}/{a['slug']}/", a["updated"]))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    L = ["# New Ark (뉴아크)", "", "> New Ark is a software company in Seoul that makes simple mobile apps: 일용할말씀 (Bible verse app, Korean), 하루한줄 (daily English phrases for parents, Korean) and becom (habit tracker, English).", ""]
    for key, app in A.items():
        L += [f"## {app['name']}", app["answer"], "", f"- [{app['name']}]({SITE}/{key}/): {app['description']}", f"- [App Store]({app['ios']})", f"- [Google Play]({app['android']})"]
        L += [f"- [{a['title']}]({SITE}/{key}/{a['slug']}/): {a['description']}" for a in arts if a["app"] == key] + [""]
    write("llms.txt", "\n".join(L))
    home = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    for key in A:
        links = "".join(f'<a href="/{key}/{a["slug"]}/">{e(a["title"])}</a>' for a in arts if a["app"] == key)
        home = re.sub(rf"(<!-- articles:{key} -->).*?(<!-- /articles -->)", lambda m: m[1] + links + m[2], home, flags=re.S)
    write("index.html", home)
    print("만든 주소", len(urls))


# ---------- 검사 ----------
def check(krv=None, bundle=None):
    bad, A, arts = [], apps(), articles()
    if krv:
        verses, lines = sources(krv, bundle)
        for a in arts:
            for it in a["items"]:
                for k, v in source_values(it, verses, lines).items():
                    if it.get(k) != v:
                        bad.append(f"원본과 다름 {a['slug']}: {it.get('ref') or it['en']}")
    for name, d in [(k, v) for k, v in A.items()] + [(a["app"], a) for a in arts]:
        text = json.dumps(d, ensure_ascii=False)
        for rule in (BANNED["all"], BANNED[name]):
            for m in re.finditer(rule, text, re.I):
                bad.append(f"금지 문구 {name}/{d.get('slug', '소개')}: {m[0]}")
    pages = [os.path.join(ROOT, "index.html")] + [p for k in A for p in glob.glob(os.path.join(ROOT, k, "**", "index.html"), recursive=True)]
    locs = set(re.findall(r"<loc>([^<]+)", open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()))
    titles = set()
    for p in pages:
        s, rel = open(p, encoding="utf-8").read(), os.path.relpath(p, ROOT)
        canon = re.findall(r'rel="canonical" href="([^"]+)"', s)
        want = SITE + "/" + os.path.dirname(rel) + ("/" if os.path.dirname(rel) else "")
        if canon != [want] or want not in locs:
            bad.append(f"{rel}: canonical·sitemap 불일치 {canon}")
        title = re.search(r"<title>(.*?)</title>", s)[1]
        if title in titles:
            bad.append(f"{rel}: 제목 중복")
        titles.add(title)
        if len(re.findall(r"<h1", s)) != 1:
            bad.append(f"{rel}: h1이 하나가 아님")
        for j in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
            json.loads(j)
        for g in re.findall(r'<div class="get">(.*?)</div>', s):
            if re.findall(r'data-os="(\w+)"', g) != ["ios", "android"] or "utm_source%3Dinstagram" not in g or len(re.findall(r"<img", g)) != 2:
                bad.append(f"{rel}: 공식 배지 두 개 또는 인스타 표시가 빠짐")
        for u in re.findall(r'(?:href|src)="(/[^"]*)"', s):
            f = os.path.join(ROOT, u.lstrip("/"))
            if not os.path.isfile(os.path.join(f, "index.html") if u.endswith("/") else f):
                bad.append(f"{rel}: 없는 파일 {u}")
    if len(locs) != len(pages):
        bad.append(f"sitemap {len(locs)}개, 페이지 {len(pages)}개")
    print("\n".join(bad) or f"통과: 페이지 {len(pages)}개, 글 {len(arts)}개" + (", 원본 대조함" if krv else ", 원본 대조 안 함"))
    return 1 if bad else 0


if __name__ == "__main__":
    cmd, rest = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    if cmd == "fill" and len(rest) == 2:
        fill(*rest)
    elif cmd == "build":
        build()
    elif cmd == "check" and len(rest) in (0, 2):
        sys.exit(check(*rest))
    else:
        sys.exit(__doc__)
