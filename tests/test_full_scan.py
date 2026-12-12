from types import SimpleNamespace
from urllib.parse import urlparse, parse_qs

from crawlers import contestkorea, wevity


class FakeClient:
    blocked = False

    def __init__(self, pages):
        self.pages = pages

    def get(self, url):
        page = self.pages(url)
        if page is None:
            return None
        return SimpleNamespace(text=page, apparent_encoding="utf-8", encoding=None)


def test_contestkorea_scans_beyond_old_page_and_detail_limits(monkeypatch):
    total = 14

    def html_for(url):
        page = int(parse_qs(urlparse(url).query)["page"][0])
        start = (page - 1) * 13
        ids = range(start + 1, min(start + 14, total + 1))
        cards = "".join(
            f'<li><div class="title"><a href="/sub/view.php?str_no={item}">'
            f'<span class="category">문학·문예</span><span class="txt">contest {item}</span>'
            f'</a></div><ul class="host"><li class="icon_1"><strong>주최</strong> . Host</li>'
            f'<li class="icon_2"><strong>대상</strong> . 누구나</li></ul><div class="d-day"><span class="condition">접수중</span></div></li>'
            for item in ids
        )
        return f'<form id="frm"><ul>{cards}</ul><a href="?page=2">2</a></form>'

    report = {}
    rows = contestkorea.crawl(client=FakeClient(html_for), max_pages=None,
                              max_details=None, report=report)

    assert len(rows) == total
    assert report["pages"] == 4
    assert report["found"] == total


def test_wevity_follows_every_pagination_link(monkeypatch):
    def html_for(url):
        query = parse_qs(urlparse(url).query)
        if query.get("mode") == ["future"]:
            return ""
        page = int((query.get("gp") or ["1"])[0])
        links = [f'<li><div class="tit"><a href="?c=find&s=1&gbn=view&ix={page}">contest {page}</a></div></li>']
        if page < 7:
            links.append(f'<a href="?c=find&s=1&mode=ing&gp={page + 1}">next</a>')
        return "".join(links)

    monkeypatch.setattr(wevity, "_parse_detail", lambda client, url: {"title": url})
    report = {}
    rows = wevity.crawl(client=FakeClient(html_for), max_pages=None,
                        max_details=None, report=report)

    assert len(rows) == 7
    assert report["pages"] == 8  # seven active pages plus the future list
    assert report["found"] == 7
