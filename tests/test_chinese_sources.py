"""Offline unit tests for litloop.sources.chinese."""

from __future__ import annotations

import urllib.parse
from types import SimpleNamespace

import pytest
import requests

from litloop.sources import chinese
from litloop.sources.chinese import (
    ChineseIdentifier,
    build_chinese_article_url,
    build_ncpssd_detail_url,
    build_ncpssd_search_url,
    detect_access_block,
    extract_chinese_page_metadata,
    extract_pdf_urls_from_html,
    is_chinese_doi,
    is_chinese_paper_query,
    normalize_chinese_authors,
    normalize_chinese_doi,
    normalize_chinese_title,
    parse_chinese_identifier,
    probe_chinese_oa_page,
    probe_ncpssd_article,
    probe_ncpssd_search,
)


class _FakeSession:
    """Minimal requests.Session stand-in for offline probe tests."""

    def __init__(self, response=None, exc: Exception | None = None) -> None:
        self.response = response
        self.exc = exc
        self.calls: list[dict] = []
        self.closed = False

    def get(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        if self.exc is not None:
            raise self.exc
        return self.response

    def close(self) -> None:
        self.closed = True


def _make_response(
    *,
    status_code: int = 200,
    url: str = "https://www.ncpssd.org/Literature/articleinfo?id=123",
    text: str = "",
    content: bytes | None = None,
    content_type: str = "text/html; charset=utf-8",
):
    raw_bytes = content if content is not None else text.encode("utf-8")
    return SimpleNamespace(
        status_code=status_code,
        url=url,
        text=text,
        content=raw_bytes,
        headers={"Content-Type": content_type},
    )


class TestChineseDoi:
    @pytest.mark.parametrize(
        "raw,expected,is_cn",
        [
            ("10.3969/j.issn.1000-1234.2024.01.001", "10.3969/j.issn.1000-1234.2024.01.001", True),
            ("https://doi.org/10.3969/j.issn.1000-1234.2024.01.001", "10.3969/j.issn.1000-1234.2024.01.001", True),
            ("doi: 10.13225/j.cnki.jccs.2023.0456.", "10.13225/j.cnki.jccs.2023.0456", True),
            ("https://dx.doi.org/10.3724%2FSP.J.1006.2024.00012/pdf", "10.3724/SP.J.1006.2024.00012", True),
            ("10.1360/N072023\u20130012", "10.1360/N072023-0012", True),
            ("10.1038/s41586-023-06647-8", "10.1038/s41586-023-06647-8", False),
            ("not-a-doi", "", False),
            ("", "", False),
        ],
    )
    def test_normalize_and_classify_doi(self, raw: str, expected: str, is_cn: bool):
        assert normalize_chinese_doi(raw) == expected
        assert is_chinese_doi(raw) is is_cn

    def test_parse_chinese_identifier_doi(self):
        ident = parse_chinese_identifier("https://doi.org/10.3969/j.issn.1001-2345.2024.02.008")
        assert ident is not None
        assert ident.kind == "doi"
        assert ident.identifier == "10.3969/j.issn.1001-2345.2024.02.008"
        assert ident.is_chinese_doi is True
        assert ident.source == "chinese_doi"
        assert ident.url.startswith("https://doi.org/10.3969/")

        intl = parse_chinese_identifier("10.1038/s41586-023-06647-8")
        assert intl is not None
        assert intl.kind == "doi"
        assert intl.is_chinese_doi is False
        assert intl.source == "doi"


class TestPlatformIdentifiers:
    def test_cnki_query_url(self):
        url = (
            "https://kns.cnki.net/kcms2/article/abstract?"
            "dbcode=cjfd&dbname=cjfdlast2024&filename=JSJX202405003"
        )
        ident = parse_chinese_identifier(url)
        assert ident is not None
        assert ident.kind == "cnki"
        assert ident.identifier == "JSJX202405003"
        assert ident.dbcode == "CJFD"
        assert ident.dbname == "CJFDLAST2024"
        assert "filename=JSJX202405003" in ident.url
        assert "dbcode=CJFD" in ident.url

    def test_cnki_legacy_detail_and_html_path(self):
        legacy = "https://kns.cnki.net/kcms/detail/detail.aspx?dbcode=CDMD&filename=10248123.nh"
        ident = parse_chinese_identifier(legacy)
        assert ident is not None
        assert ident.kind == "cnki"
        assert ident.identifier == "10248123.nh"
        assert ident.dbcode == "CDMD"

        html_url = "https://kns.cnki.net/kcms/detail/CJFD.ZGXJ202301001.html"
        ident2 = parse_chinese_identifier(html_url)
        assert ident2 is not None
        assert ident2.kind == "cnki"
        assert ident2.identifier == "ZGXJ202301001"
        assert ident2.dbcode == "CJFD"

    def test_cnki_prefix_and_kv(self):
        ident = parse_chinese_identifier("cnki:CJFD:ZGXJ202301001")
        assert ident is not None
        assert ident.kind == "cnki"
        assert ident.dbcode == "CJFD"
        assert ident.identifier == "ZGXJ202301001"

        kv = parse_chinese_identifier("dbcode=CMFD&filename=10234567.nh")
        assert kv is not None
        assert kv.kind == "cnki"
        assert kv.dbcode == "CMFD"
        assert kv.identifier == "10234567.nh"

    def test_wanfang_urls_and_prefix(self):
        u1 = "https://d.wanfangdata.com.cn/periodical/zgkx-e202301001"
        ident = parse_chinese_identifier(u1)
        assert ident is not None
        assert ident.kind == "wanfang"
        assert ident.identifier == "zgkx-e202301001"
        assert ident.url == "https://d.wanfangdata.com.cn/periodical/zgkx-e202301001"

        u2 = "https://www.wanfangdata.com.cn/details/detail.do?_type=perio&id=zgkx-e202301001"
        ident2 = parse_chinese_identifier(u2)
        assert ident2 is not None
        assert ident2.kind == "wanfang"
        assert ident2.identifier == "zgkx-e202301001"

        u3 = "https://d.wanfangdata.com.cn/thesis/Y1234567"
        ident3 = parse_chinese_identifier(u3)
        assert ident3 is not None
        assert ident3.kind == "wanfang"
        assert ident3.identifier == "Y1234567"

        u4 = "wf:Periodical_zgkx-e202301001"
        ident4 = parse_chinese_identifier(u4)
        assert ident4 is not None
        assert ident4.kind == "wanfang"
        assert ident4.identifier == "Periodical_zgkx-e202301001"

    def test_cqvip_urls_and_prefix(self):
        u1 = "https://www.cqvip.com/doc/journal/987654321"
        ident = parse_chinese_identifier(u1)
        assert ident is not None
        assert ident.kind == "cqvip"
        assert ident.identifier == "987654321"
        assert ident.url == "https://www.cqvip.com/doc/journal/987654321"

        u2 = "https://qikan.cqvip.com/Qikan/Article/Detail?id=7109876543"
        ident2 = parse_chinese_identifier(u2)
        assert ident2 is not None
        assert ident2.kind == "cqvip"
        assert ident2.identifier == "7109876543"

        u3 = "https://www.cqvip.com/QK/90123X/202301/7109876543.html"
        ident3 = parse_chinese_identifier(u3)
        assert ident3 is not None
        assert ident3.kind == "cqvip"
        assert ident3.identifier == "7109876543"

        ident4 = parse_chinese_identifier("cqvip:7109876543")
        assert ident4 is not None
        assert ident4.kind == "cqvip"
        assert ident4.identifier == "7109876543"

    def test_unrecognized_and_malformed_inputs(self):
        for bad in ("", "   ", "hello world", "https://example.com/article/123", "https://kns.cnki.net/kcms2/article/abstract"):
            assert parse_chinese_identifier(bad) is None


class TestQueryAndNormalization:
    @pytest.mark.parametrize(
        "query,expected",
        [
            ("基于深度学习的陶瓷材料性能预测", True),
            ("SiC 陶瓷烧结工艺研究", True),
            ("10.3969/j.issn.1000-1234.2024.01.001", True),
            ("https://kns.cnki.net/kcms2/article/abstract?filename=JSJX202405003", True),
            ("https://d.wanfangdata.com.cn/periodical/zgkx-e202301001", True),
            ("https://www.cqvip.com/doc/journal/987654321", True),
            ("ncpssd.org article", True),
            ("wanfang:zgkx-e202301001", True),
            ("polymer derived ceramics review", False),
            ("10.1038/s41586-023-06647-8", False),
            ("arXiv:2401.01234", False),
            ("", False),
        ],
    )
    def test_is_chinese_paper_query(self, query: str, expected: bool):
        assert is_chinese_paper_query(query) is expected

    def test_normalize_chinese_title(self):
        raw = "  《人 工 智 能\u2014在材料 科学中的应用》：综述。  "
        assert normalize_chinese_title(raw) == "《人工智能-在材料科学中的应用》:综述"

        wrapped = "《<b>陶瓷</b>基复合材料\u3000研究进展》。"
        assert normalize_chinese_title(wrapped) == "陶瓷基复合材料研究进展"

        mixed = "SiC/SiC 复 合 材 料\u2013力学性能研究;"
        assert normalize_chinese_title(mixed) == "SiC/SiC 复合材料-力学性能研究"

        assert normalize_chinese_title("") == ""

    def test_normalize_chinese_authors(self):
        raw = "张 三1,2，李四*、王五（通讯作者）; 张三; 赵六 等"
        assert normalize_chinese_authors(raw) == ["张三", "李四", "王五", "赵六"]

        seq = ["陈 明1", "Wei Zhang", "wei zhang", "刘洋#"]
        assert normalize_chinese_authors(seq) == ["陈明", "Wei Zhang", "刘洋"]

        assert normalize_chinese_authors("") == []


class TestUrlBuildersAndHtmlExtraction:
    def test_ncpssd_url_builders(self):
        search_url = build_ncpssd_search_url("数字经济", field="title", page=2)
        parsed = urllib.parse.urlparse(search_url)
        assert parsed.scheme == "https"
        assert parsed.netloc == "www.ncpssd.org"
        qs = urllib.parse.parse_qs(parsed.query)
        assert qs["search"] == ["数字经济"]
        assert qs["searchname"] == ["title"]
        assert qs["page"] == ["2"]

        assert build_ncpssd_search_url("   ") == ""
        assert build_ncpssd_detail_url("ABC-123") == "https://www.ncpssd.org/Literature/articleinfo?id=ABC-123"
        assert build_ncpssd_detail_url("") == ""

        ident = ChineseIdentifier(kind="cnki", identifier="JSJX202405003", raw="", dbcode="CJFD")
        assert "filename=JSJX202405003" in build_chinese_article_url(ident)

    def test_html_metadata_and_pdf_extraction(self):
        html_doc = """
        <!doctype html>
        <html>
        <head>
          <meta name="citation_title" content="《基 于 物理信息的神经网络研究》" />
          <meta name="citation_author" content="张三1" />
          <meta name="citation_author" content="李四*" />
          <meta name="citation_doi" content="10.3969/j.issn.1000-1234.2024.01.001" />
          <meta name="citation_journal_title" content="科学通报" />
          <meta property="og:url" content="/article/2024/1234" />
          <meta name="citation_pdf_url" content="/article/2024/1234.pdf#page=1" />
          <meta name="citation_pdf_url" content="https://journal.example.cn/bad/help.html" />
        </head>
        <body>
          <a href="/article/2024/1234.pdf">下载PDF</a>
          <a href="/article/2024/1234.pdf?download=1">备用PDF</a>
          <a href="/CN/PDF/10.3969/j.issn.1000-1234.2024.01.001">Magtech PDF</a>
          <a href="/CN/article/downloadArticleFile.do?attachType=PDF&amp;id=999">附件PDF</a>
          <a href="/CN/article/downloadArticleFile.do?attachType=HTML&amp;id=999">HTML版</a>
          <a href="/pdf/manual.docx">错误DOCX</a>
          <a href="/pdf/cover.png">错误PNG</a>
          <a href="/pdf/styles.css">错误CSS</a>
          <a href="/pdf/bundle.zip">错误ZIP</a>
          <a href="javascript:void(0)">JS链接</a>
          <iframe src="../viewer/paper.pdf"></iframe>
        </body>
        </html>
        """
        base = "https://journal.example.cn/sub/page.html"
        meta = extract_chinese_page_metadata(html_doc, base_url=base)

        assert meta.title == "基于物理信息的神经网络研究"
        assert meta.authors == ("张三", "李四")
        assert meta.doi == "10.3969/j.issn.1000-1234.2024.01.001"
        assert meta.journal == "科学通报"
        assert meta.og_url == "https://journal.example.cn/article/2024/1234"

        expected = [
            "https://journal.example.cn/article/2024/1234.pdf",
            "https://journal.example.cn/article/2024/1234.pdf?download=1",
            "https://journal.example.cn/viewer/paper.pdf",
            "https://journal.example.cn/CN/PDF/10.3969/j.issn.1000-1234.2024.01.001",
            "https://journal.example.cn/CN/article/downloadArticleFile.do?attachType=PDF&id=999",
        ]
        assert list(meta.pdf_urls) == expected
        assert extract_pdf_urls_from_html(html_doc, base_url=base) == expected

    def test_relative_links_without_base_use_og_url(self):
        html_doc = """
        <meta property="og:url" content="https://oa.example.cn/journal/article/10" />
        <meta name="citation_pdf_url" content="10.pdf" />
        <a href="//cdn.example.cn/oa/10.pdf">CDN PDF</a>
        """
        urls = extract_pdf_urls_from_html(html_doc)
        assert urls == [
            "https://oa.example.cn/journal/article/10.pdf",
            "https://cdn.example.cn/oa/10.pdf",
        ]


class TestBlockDetectionAndProbes:
    def test_detect_access_block(self):
        assert detect_access_block("", status_code=403) == "http_403"
        assert detect_access_block("", final_url="https://login.cnki.net/auth") == "login_required"
        assert detect_access_block("", final_url="https://example.cn/captcha?id=1") == "captcha"
        assert detect_access_block("<title>Just a moment...</title>") == "cloudflare_challenge"
        assert detect_access_block("<html><body>请完成人机验证</body></html>") == "captcha"
        assert detect_access_block("<html><body>请先登录后查看全文</body></html>") == "login_required"
        assert detect_access_block("<html><title>正常论文页面</title><body>摘要</body></html>") == ""

    def test_probe_chinese_oa_page_html_success(self):
        resp = _make_response(
            url="https://www.ncpssd.org/Literature/articleinfo?id=99",
            text='<meta name="citation_title" content="测试论文"><meta name="citation_pdf_url" content="/down/99.pdf">',
        )
        session = _FakeSession(response=resp)
        res = probe_ncpssd_article("99", session=session, timeout=5.0)

        assert res.ok is True
        assert res.status_code == 200
        assert res.pdf_urls == ("https://www.ncpssd.org/down/99.pdf",)
        assert res.metadata is not None
        assert res.metadata.title == "测试论文"
        assert session.calls[0]["verify"] is True
        assert session.calls[0]["timeout"] == 5.0
        assert session.closed is False

    def test_probe_chinese_oa_page_direct_pdf(self):
        resp = _make_response(
            url="https://oa.example.cn/files/paper.pdf",
            content=b"%PDF-1.7\n...",
            content_type="application/pdf",
        )
        session = _FakeSession(response=resp)
        res = probe_chinese_oa_page("https://oa.example.cn/files/paper.pdf", session=session)
        assert res.ok is True
        assert res.pdf_urls == ("https://oa.example.cn/files/paper.pdf",)

    def test_probe_timeout_and_block_graceful_fallback(self):
        timeout_session = _FakeSession(exc=requests.Timeout("read timed out"))
        res_to = probe_ncpssd_search("人工智能", session=timeout_session, timeout=2.0)
        assert res_to.ok is False
        assert res_to.error == "timeout"

        req_err_session = _FakeSession(exc=requests.ConnectionError("dns failed"))
        res_err = probe_chinese_oa_page("https://oa.example.cn/paper", session=req_err_session)
        assert res_err.ok is False
        assert res_err.error.startswith("request_error:")

        blocked_resp = _make_response(
            status_code=200,
            url="https://oa.example.cn/paper",
            text="<html><body>请输入验证码后继续访问</body></html>",
        )
        res_blk = probe_chinese_oa_page("https://oa.example.cn/paper", session=_FakeSession(blocked_resp))
        assert res_blk.ok is False
        assert res_blk.blocked is True
        assert res_blk.error == "captcha"

        http_403 = _make_response(status_code=403, url="https://oa.example.cn/paper")
        res_403 = probe_chinese_oa_page("https://oa.example.cn/paper", session=_FakeSession(http_403))
        assert res_403.ok is False
        assert res_403.blocked is True
        assert res_403.error == "http_403"

        assert probe_chinese_oa_page("ftp://bad.example.cn/a.pdf").error == "invalid_url"
        assert probe_ncpssd_article("").error == "empty_article_id"
        assert probe_ncpssd_search("  ").error == "empty_query"

    def test_probe_creates_trust_env_false_session_and_closes(self, monkeypatch):
        resp = _make_response(
            url="https://oa.example.cn/article/1",
            text='<meta name="citation_pdf_url" content="/article/1.pdf">',
        )
        created: list[_FakeSession] = []

        def _factory():
            sess = _FakeSession(response=resp)
            sess.trust_env = True
            created.append(sess)
            return sess

        monkeypatch.setattr(chinese.requests, "Session", _factory)
        res = probe_chinese_oa_page("https://oa.example.cn/article/1")
        assert res.ok is True
        assert len(created) == 1
        assert created[0].trust_env is False
        assert created[0].closed is True
        assert created[0].calls[0]["verify"] is True

    def test_public_exports_present(self):
        for name in chinese.__all__:
            assert hasattr(chinese, name)
