#!/usr/bin/env python3
"""남기태.com 마케팅 블로그 빌드.

tools/posts/NNNN-slug.html (맨 위 주석에 JSON 메타, 그 아래 본문 HTML)을 읽어
  blog/{slug}/index.html, blog/index.html, 홈(index.html)의 최신 글 목록,
  sitemap.xml, rss.xml, llms.txt 를 다시 만듭니다.

  python3 tools/build.py          검사 후 빌드 (검사에 걸리면 아무것도 쓰지 않고 끝남)
  python3 tools/build.py --next   다음 글 번호 · 유형 · 오늘 날짜 · 오늘 발행 여부만 출력
"""
import html, json, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "tools" / "posts"
SITE = "https://xn--ok0bv0cx82c.com"
KST = timezone(timedelta(hours=9))
LABEL = {"insight": "마케팅 인사이트", "biz": "사업 이야기"}
BIZ_SLOTS = (3, 6, 9)  # 열 편 가운데 3·6·9번째가 사업 이야기 → 정보 7 : 사업 3
STRICT_FROM = 11  # 이 번호부터 유형 순서를 강제


def expected_cat(n):
    return "biz" if n % 10 in BIZ_SLOTS else "insight"


def esc(s):
    return html.escape(str(s), quote=True)


def text_of(body):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<svg.*?</svg>", " ", body, flags=re.S))).strip()


def load():
    posts, errors = [], []
    for f in sorted(POSTS.glob("*.html")):
        raw = f.read_text(encoding="utf-8")
        m = re.match(r"\s*<!--\s*(\{.*?\})\s*-->\s*(.*)\Z", raw, re.S)
        if not m:
            errors.append(f"{f.name}: 맨 위에 <!-- {{JSON}} --> 메타가 없습니다")
            continue
        try:
            meta = json.loads(m.group(1))
        except json.JSONDecodeError as e:
            errors.append(f"{f.name}: 메타 JSON 오류 ({e})")
            continue
        num = re.match(r"(\d{4})-(.+)\.html$", f.name)
        if not num:
            errors.append(f"{f.name}: 파일 이름은 NNNN-slug.html 형식이어야 합니다")
            continue
        meta["n"], meta["body"], meta["file"] = int(num.group(1)), m.group(2).strip(), f.name
        if meta.get("slug") != num.group(2):
            errors.append(f"{f.name}: 메타의 slug 가 파일 이름과 다릅니다")
        posts.append(meta)
    return posts, errors


def check(posts):
    errors, seen = [], set()
    for i, p in enumerate(posts, 1):
        name, body = p["file"], p["body"]
        e = lambda msg: errors.append(f"{name}: {msg}")
        if p["n"] != i:
            e(f"번호가 이어지지 않습니다 (이 파일은 {i:04d} 이어야 함)")
        for k in ("slug", "date", "cat", "title", "sum"):
            if not p.get(k):
                e(f"메타에 {k} 가 없습니다")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p.get("slug", "")):
            e("slug 는 영문 소문자 · 숫자 · 하이픈만 씁니다")
        if p.get("slug") in seen:
            e("slug 가 다른 글과 겹칩니다")
        seen.add(p.get("slug"))
        try:
            datetime.strptime(p.get("date", ""), "%Y-%m-%d")
        except ValueError:
            e("date 는 YYYY-MM-DD 형식이어야 합니다")
        if p.get("cat") not in LABEL:
            e("cat 은 insight 또는 biz 입니다")
        elif p["n"] >= STRICT_FROM and p["cat"] != expected_cat(p["n"]):
            e(f"{p['n']}번째 글은 {expected_cat(p['n'])}({LABEL[expected_cat(p['n'])]}) 차례입니다 (정보 7 : 사업 3)")
        if i > 1 and p.get("date", "") < posts[i - 2].get("date", ""):
            e("date 가 앞 글보다 이릅니다")
        # 표나 그림은 필수
        tables, figs = body.count("<table"), re.findall(r"<figure\b.*?</figure>", body, re.S)
        if tables + len(figs) == 0:
            e("표(<table>)나 그림(<figure class=\"fig\">)이 하나도 없습니다. 하나 이상 꼭 넣습니다")
        if body.count('<div class="tbl">') < tables:
            e('표는 <div class="tbl"> 로 감싸야 합니다')
        if tables and body.count("<caption>") < tables:
            e("표마다 <caption> 제목을 넣습니다")
        if body.count("<figure") != len(figs):
            e("<figure> 가 닫히지 않았습니다")
        for fg in figs:
            if "<svg" not in fg and "<img" not in fg:
                e("<figure> 안에 <svg> 나 <img> 가 없습니다")
            if "<figcaption>" not in fg:
                e("<figure> 마다 <figcaption> 설명을 넣습니다")
            if "<svg" in fg and ('role="img"' not in fg or "aria-label=" not in fg):
                e('<svg> 에 role="img" 와 aria-label 을 넣습니다')
        for im in re.findall(r"<img\b[^>]*>", body):
            src = re.search(r'src="([^"]+)"', im)
            if not re.search(r'alt="[^"]+"', im):
                e("<img> 에 alt 설명이 없습니다")
            if not src or not src.group(1).startswith("/blog/img/"):
                e("<img> 는 /blog/img/ 아래 파일만 씁니다")
            elif not (ROOT / src.group(1).lstrip("/")).is_file():
                e(f"이미지 파일이 없습니다: {src.group(1)}")
        for bad in ("<script", "<h1", "<style", "<iframe"):
            if bad in body:
                e(f"본문에 {bad}> 는 쓰지 않습니다")
        if p.get("cat") == "biz":
            if 'class="cta-box"' not in body:
                e('사업 이야기에는 안내 페이지로 가는 <div class="cta-box"> 가 있어야 합니다')
            if 'class="dis"' not in body:
                e('사업 이야기에는 <p class="dis"> 고지 문구가 있어야 합니다')
        if p["n"] >= STRICT_FROM and len(text_of(body)) < 900:
            e("본문이 너무 짧습니다 (글자 수 900자 이상)")
    return errors


def minutes(p):
    return max(2, round(len(text_of(p["body"])) / 450))


def dot(d):
    return d.replace("-", ".")


HEAD = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
{extra}<link rel="canonical" href="{url}">
<meta property="og:type" content="{ogtype}">
<meta property="og:site_name" content="남기태.com">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site}/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#070b09">
<link rel="icon" type="image/png" sizes="192x192" href="/favicon-192.png">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon-48.png">
<link rel="apple-touch-icon" href="/favicon-192.png">
<link rel="alternate" type="application/rss+xml" title="남기태 마케팅 블로그" href="/rss.xml">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/cormorant-garamond@5.0.20/500.css">
<link rel="stylesheet" href="/blog/blog.css">
{ld}</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
<header class="nav">
  <div class="wrap">
    <a class="logo" href="/">NAM KI TAE <small>남기태</small></a>
    <nav class="menu" aria-label="주 메뉴">
      <a class="opt" href="/#expertise">전문분야</a>
      <a class="opt" href="/#business">사업</a>
      <a href="/blog/"{cur}>마케팅 블로그</a>
      <a class="cta" href="/#contact">협업 문의 ↗</a>
    </nav>
  </div>
</header>
<main id="main">
"""

FOOT = """</main>
<footer>
  <div class="wrap">
    <div class="top">
      <a class="logo" href="/">NAM KI TAE</a>
      <nav aria-label="하단 메뉴"><a href="/">홈</a><a href="/#business">사업</a><a href="/#book">저서</a><a href="/blog/">마케팅 블로그</a><a href="/rss.xml">RSS</a></nav>
    </div>
    <p>© 남기태 · 개인 공식 홈페이지. 이 블로그의 사업 안내는 정보 제공을 위한 것이며 수익을 보장하지 않습니다. 각 사업의 비용과 조건은 연결된 안내 페이지의 최신 내용을 기준으로 합니다.</p>
  </div>
</footer>
{script}</body>
</html>
"""


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>\n"


def post_page(p, prev, nxt):
    url = f"{SITE}/blog/{p['slug']}/"
    kw = ", ".join(p.get("keywords") or [])
    extra = (f'<meta name="keywords" content="{esc(kw)}">\n' if kw else "") + \
        f'<meta property="article:published_time" content="{p["date"]}T09:00:00+09:00">\n'
    data = ld({"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
               "description": p["sum"], "datePublished": p["date"] + "T09:00:00+09:00", "inLanguage": "ko",
               "mainEntityOfPage": url, "image": SITE + "/og.jpg", "articleSection": LABEL[p["cat"]],
               "author": {"@type": "Person", "name": "남기태", "url": SITE + "/"},
               "publisher": {"@type": "Person", "name": "남기태", "url": SITE + "/"}}) + \
        ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "남기태", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "마케팅 블로그", "item": SITE + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": p["title"], "item": url}]})
    out = HEAD.format(title=esc(p["title"]) + " | 남기태", desc=esc(p["sum"]), url=url, site=SITE,
                      ogtype="article", extra=extra, ld=data, cur="")
    np_ = (f'<a href="/blog/{prev["slug"]}/"><small>← 이전 글</small>{esc(prev["title"])}</a>' if prev else "<span></span>") + \
          (f'<a class="nx" href="/blog/{nxt["slug"]}/"><small>다음 글 →</small>{esc(nxt["title"])}</a>' if nxt else "")
    out += f"""<article class="narrow">
  <p class="crumb"><a href="/">남기태</a> › <a href="/blog/">마케팅 블로그</a></p>
  <p class="cat{' b' if p['cat'] == 'biz' else ''}">{LABEL[p['cat']]}</p>
  <h1>{esc(p['title'])}</h1>
  <p class="sum">{esc(p['sum'])}</p>
  <p class="meta"><time datetime="{p['date']}">{dot(p['date'])}</time> · 남기태 · 읽는 시간 약 {minutes(p)}분</p>
  <div class="body">
{p['body']}
  </div>
  <div class="ask">
    <p>고객 유입, 랜딩페이지, 모집 마케팅을 함께 고민할 일이 있다면 문의 종류를 골라 내용을 남겨 주세요.</p>
    <a href="/#contact">협업 이야기 나누기 ↗</a>
  </div>
  <div class="nextprev">{np_}</div>
</article>
"""
    return out + FOOT.format(script="")


def card(p, tag="h2"):
    return (f'<a class="post" href="/blog/{p["slug"]}/" data-cat="{p["cat"]}"><span class="no">{p["n"]:02d}</span><span>'
            f'<span class="cat{" b" if p["cat"] == "biz" else ""}">{LABEL[p["cat"]]}</span><{tag}>{esc(p["title"])}</{tag}>'
            f'<p>{esc(p["sum"])}</p><span class="rd">{dot(p["date"])} · 읽는 시간 약 {minutes(p)}분 →</span></span></a>')


def list_page(posts):
    url = SITE + "/blog/"
    desc = "남기태의 마케팅 블로그. 퍼널, 랜딩페이지, 마케팅 글쓰기, 모집 마케팅을 표와 그림으로 정리합니다."
    cnt = {k: sum(p["cat"] == k for p in posts) for k in LABEL}
    data = ld({"@context": "https://schema.org", "@type": "Blog", "name": "남기태 마케팅 블로그", "url": url,
               "inLanguage": "ko", "author": {"@type": "Person", "name": "남기태", "url": SITE + "/"}})
    out = HEAD.format(title="마케팅 블로그 | 남기태", desc=esc(desc), url=url, site=SITE, ogtype="website",
                      extra="", ld=data, cur=' aria-current="page"')
    out += f"""<div class="wrap">
  <div class="listhead">
    <p class="eyebrow">Marketing Blog</p>
    <h1>마케팅 블로그</h1>
    <p class="lead">현장에서 쓰는 퍼널, 랜딩페이지, 글쓰기 이야기를 표와 그림으로 정리합니다. 열 편 가운데 일곱 편은 마케팅 지식, 세 편은 함께하는 사업 이야기입니다.</p>
    <div class="chips" role="group" aria-label="글 분류">
      <button class="chip" aria-pressed="true" data-f="all">전체<i>{len(posts)}</i></button>
      <button class="chip" aria-pressed="false" data-f="insight">마케팅 인사이트<i>{cnt['insight']}</i></button>
      <button class="chip" aria-pressed="false" data-f="biz">사업 이야기<i>{cnt['biz']}</i></button>
    </div>
  </div>
  <div class="posts">
{chr(10).join(card(p) for p in reversed(posts))}
  </div>
</div>
"""
    js = """<script>
document.querySelectorAll('.chip').forEach(function(c){c.addEventListener('click',function(){
  var f=c.dataset.f;
  document.querySelectorAll('.chip').forEach(function(x){x.setAttribute('aria-pressed',x===c)});
  document.querySelectorAll('.post').forEach(function(p){p.hidden=f!=='all'&&p.dataset.cat!==f});
})});
</script>
"""
    return out + FOOT.format(script=js)


def between(src, start, end, new, what):
    a, b = src.find(start), src.find(end)
    if a < 0 or b < 0 or b < a:
        sys.exit(f"빌드 중단: {what} 에서 {start} … {end} 표시를 찾지 못했습니다")
    return src[:a + len(start)] + new + src[b:]


def main():
    posts, errors = load()
    errors += check(posts) if not errors else []
    today = datetime.now(KST).date().isoformat()
    n = len(posts) + 1
    if "--next" in sys.argv:
        print(f"오늘(한국): {today}")
        print(f"오늘 날짜 글: {'있음 → 오늘은 더 발행하지 않습니다' if any(p.get('date') == today for p in posts) else '없음'}")
        print(f"다음 글 번호: {n:04d}")
        print(f"다음 글 유형: {expected_cat(n)} ({LABEL[expected_cat(n)]})")
        biz = [p for p in posts if p.get("cat") == "biz"]
        print(f"지금까지: 전체 {len(posts)}편 · 마케팅 인사이트 {len(posts) - len(biz)}편 · 사업 이야기 {len(biz)}편")
        if errors:
            print("검사 오류:\n- " + "\n- ".join(errors))
        return
    if errors:
        sys.exit("검사에 걸려 빌드하지 않았습니다:\n- " + "\n- ".join(errors))

    for i, p in enumerate(posts):
        d = ROOT / "blog" / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(post_page(p, posts[i - 1] if i else None, posts[i + 1] if i + 1 < len(posts) else None), encoding="utf-8")
    (ROOT / "blog" / "index.html").write_text(list_page(posts), encoding="utf-8")

    # 홈: 최신 6편
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    cards = "\n      <div class=\"posts\" id=\"posts\">\n" + "\n".join("        " + card(p, "h3") for p in list(reversed(posts))[:6]) + "\n      </div>\n      "
    (ROOT / "index.html").write_text(between(home, "<!--BLOG:START-->", "<!--BLOG:END-->", cards, "index.html"), encoding="utf-8")

    last = posts[-1]["date"]
    urls = [(SITE + "/", last, "daily", "1.0"), (SITE + "/blog/", last, "daily", "0.9"), (SITE + "/2027/", "2026-12-31", "yearly", "0.5")]
    urls += [(f"{SITE}/blog/{p['slug']}/", p["date"], "monthly", "0.7") for p in reversed(posts)]
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{u}</loc><lastmod>{m}</lastmod><changefreq>{c}</changefreq><priority>{pr}</priority></url>\n" for u, m, c, pr in urls) + "</urlset>\n", encoding="utf-8")

    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{SITE}/blog/{p['slug']}/</link><guid>{SITE}/blog/{p['slug']}/</guid>"
        f"<category>{LABEL[p['cat']]}</category><pubDate>{format_datetime(datetime.strptime(p['date'], '%Y-%m-%d').replace(hour=9, tzinfo=KST))}</pubDate>"
        f"<description>{esc(p['sum'])}</description></item>\n" for p in list(reversed(posts))[:30])
    (ROOT / "rss.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>\n<title>남기태 마케팅 블로그</title>\n'
        f"<link>{SITE}/blog/</link>\n<description>퍼널, 랜딩페이지, 마케팅 글쓰기, 모집 마케팅 이야기</description>\n<language>ko</language>\n{items}</channel></rss>\n", encoding="utf-8")

    llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
    sec = "## 마케팅 블로그\n" + f"- 전체 글 목록: {SITE}/blog/\n" + "".join(
        f"- {p['title']} ({p['date']}): {SITE}/blog/{p['slug']}/\n" for p in list(reversed(posts))[:30]) + "\n"
    llms = re.sub(r"## 마케팅 블로그\n.*?\n(?=## )", "", llms, flags=re.S)
    (ROOT / "llms.txt").write_text(llms.replace("## 문의", sec + "## 문의", 1), encoding="utf-8")

    biz = sum(p["cat"] == "biz" for p in posts)
    print(f"빌드 완료: {len(posts)}편 (마케팅 인사이트 {len(posts) - biz} · 사업 이야기 {biz}), 최신 글 /blog/{posts[-1]['slug']}/")


if __name__ == "__main__":
    main()
