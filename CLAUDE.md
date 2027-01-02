# 남기태.com

GitHub Pages 로 배포되는 정적 사이트입니다(`main` 에 push 하면 1~2분 뒤 반영, 도메인은 `CNAME`).

- 홈은 `index.html` 한 파일입니다. `<!--BLOG:START-->` 와 `<!--BLOG:END-->` 사이는 빌드가 다시 쓰므로 손으로 고치지 않습니다.
- 마케팅 블로그: 글 원본은 `tools/posts/`, 만들어진 페이지는 `blog/`. 글을 쓰거나 고칠 때는 `tools/BLOG_RULES.md` 를 먼저 끝까지 읽고 따릅니다. `blog/` 아래 HTML 과 `sitemap.xml`, `rss.xml` 은 `python3 tools/build.py` 가 만들므로 직접 고치지 않습니다(`blog/blog.css`, `blog/img/` 는 직접 관리).
- `2027/` 은 새해 인사 페이지로 블로그와 무관합니다.
