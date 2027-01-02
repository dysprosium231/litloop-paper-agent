"""Chinese literature source identifiers, normalization, and OA page helpers.

Zero extra third-party dependencies, fully offline-testable, and safe to call
standalone before wiring into ``litloop.sources``.

Covers:
* Identifier parsing and normalization for CNKI, Wanfang, CQVIP, and Chinese
  journal DOIs (reusing ``litloop.identifiers.normalize_doi`` / ``canonical_doi``);
* Query language detection (``is_chinese_paper_query``);
* Chinese title and author normalization (reusing ``litloop.terms.text.ascii_dashes``);
* Pure URL builders for NCPSSD and major Chinese platforms;
* HTML metadata and OA PDF link extraction (``citation_pdf_url``, ``og:url``,
  common Chinese journal ``/pdf/`` and ``downloadArticleFile.do`` routes);
* Lightweight, session-injectable HTTP probes with defensive block/login
  detection (never bypasses logins, captchas, or anti-bot gates).
"""

from __future__ import annotations

import html
import re
import unicodedata
import urllib.parse
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Literal

import requests

from ..identifiers import canonical_doi, normalize_doi
from ..log import get_logger
from ..network import USER_AGENT, is_cloudflare_challenge
from ..terms.text import ascii_dashes

log = get_logger()

__all__ = [
    "CHINESE_DOI_PREFIXES",
    "CNKI_DETAIL_URL",
    "CQVIP_DETAIL_URL",
    "NCPSSD_BASE_URL",
    "NCPSSD_DETAIL_URL",
    "NCPSSD_SEARCH_URL",
    "WANFANG_PERIODICAL_URL",
    "ChineseIdentifier",
    "ChinesePageMetadata",
    "ProbeResult",
    "build_chinese_article_url",
    "build_ncpssd_detail_url",
    "build_ncpssd_search_url",
    "detect_access_block",
    "extract_chinese_page_metadata",
    "extract_pdf_urls_from_html",
    "is_chinese_doi",
    "is_chinese_paper_query",
    "normalize_chinese_authors",
    "normalize_chinese_doi",
    "normalize_chinese_title",
    "parse_chinese_identifier",
    "probe_chinese_oa_page",
    "probe_ncpssd_article",
    "probe_ncpssd_search",
]

# Well-known (non-exhaustive) DOI prefixes widely used by Chinese academic
# journals, universities, and societies (e.g. Wanfang 10.3969/j.issn.*,
# CNKI-affiliated prefixes such as 10.13225/*, Science China 10.1360/*,
# Science Press / CAS journals 10.3724/sp.j.*, Chinese Laser Press 10.3788/*).
CHINESE_DOI_PREFIXES: tuple[str, ...] = (
    "10.3969/j.issn.",
    "10.3724/sp.j.",
    "10.3788/",
    "10.3970/",
    "10.7501/",
    "10.7517/",
    "10.7666/",
    "10.11724/",
    "10.11867/",
    "10.11883/",
    "10.11975/",
    "10.12000/",
    "10.12066/",
    "10.13225/",
    "10.13264/",
    "10.13275/",
    "10.13334/",
    "10.13335/",
    "10.13347/",
    "10.13399/",
    "10.13465/",
    "10.13478/",
    "10.13544/",
    "10.13582/",
    "10.1360/",
    "10.13722/",
    "10.13745/",
    "10.13808/",
    "10.13840/",
    "10.13904/",
    "10.13924/",
    "10.13949/",
    "10.14045/",
    "10.14114/",
    "10.14135/",
    "10.14188/",
    "10.16091/",
    "10.16107/",
    "10.16203/",
    "10.16420/",
    "10.16509/",
    "10.19327/",
    "10.19675/",
    "10.19701/",
    "10.19814/",
    "10.19874/",
    "10.20070/",
)

NCPSSD_BASE_URL = "https://www.ncpssd.org"
NCPSSD_SEARCH_URL = f"{NCPSSD_BASE_URL}/Literature/articlelist"
NCPSSD_DETAIL_URL = f"{NCPSSD_BASE_URL}/Literature/articleinfo"
CNKI_DETAIL_URL = "https://kns.cnki.net/kcms2/article/abstract"
WANFANG_PERIODICAL_URL = "https://d.wanfangdata.com.cn/periodical/{item_id}"
CQVIP_DETAIL_URL = "https://www.cqvip.com/doc/journal/{item_id}"

_DEFAULT_PROBE_TIMEOUT = 8.0
_ZERO_WIDTH_RE = re.compile("[\u00a0\u200b\u200c\u200d\ufeff]")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_DOI_FULL_RE = re.compile(r"^10\.\d{4,9}/[^\s\"'<>]+$")
_DOI_FIND_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>]+)")
_DOI_TRAILING_SUFFIX_RE = re.compile(r"(?i)(\.pdf|/pdf|/full|/abstract|/epdf)$")
_FORMATTING_TAG_RE = re.compile(r"</?(?:em|strong|b|i|u|sub|sup|span|font|br|p)(?:\s[^>]*)?>", re.I)

_PLATFORM_HINT_RE = re.compile(
    r"(?i)(?:\b(?:cnki\.net|cnki\.com\.cn|wanfangdata\.com(?:\.cn)?|cqvip\.com(?:\.cn)?|"
    r"ncpssd\.org|chinaxiv\.org)\b|(?:^|\s)(?:cnki|wanfang|cqvip|wf|vip):)"
)

# CNKI parsing patterns
_CNKI_PREFIX_RE = re.compile(
    r"(?i)^cnki:(?:(?P<dbcode>[A-Za-z][A-Za-z0-9]{1,7}):)?(?P<filename>[A-Za-z0-9._-]{3,80})$"
)
_CNKI_KV_FILENAME_RE = re.compile(r"(?i)(?:^|[?&\s])filename=([A-Za-z0-9._-]{3,80})")
_CNKI_KV_DBCODE_RE = re.compile(r"(?i)(?:^|[?&\s])dbcode=([A-Za-z][A-Za-z0-9]{1,7})")
_CNKI_KV_DBNAME_RE = re.compile(r"(?i)(?:^|[?&\s])dbname=([A-Za-z0-9_-]{2,40})")
_CNKI_HTML_DETAIL_RE = re.compile(
    r"(?i)/kcms/detail/(?:(?P<dbcode>[A-Za-z]{2,8})\.)?(?P<filename>[A-Za-z0-9._-]{4,80})\.html?$"
)
_CNKI_ID_VALID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,79}$")

# Wanfang parsing patterns
_WANFANG_PREFIX_RE = re.compile(
    r"(?i)^(?:wanfang|wf):(?P<id>[A-Za-z0-9._-]{3,80})$"
)
_WANFANG_PATH_RE = re.compile(
    r"(?i)/(?:periodical|thesis|conference|patent|standard|nstr|paper)/"
    r"(?:detail(?:\.do|\.html?)?/?)?(?P<id>[A-Za-z0-9._-]{3,80})(?:\.html?)?/?$"
)
_WANFANG_ID_VALID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,79}$")

# CQVIP parsing patterns
_CQVIP_PREFIX_RE = re.compile(
    r"(?i)^(?:cqvip|vip):(?P<id>[A-Za-z0-9_-]{4,40})$"
)
_CQVIP_PATH_RE = re.compile(
    r"(?i)/(?:doc/(?:journal|thesis|conference|patent)|qk/[^/]+/\d+)/(?P<id>[A-Za-z0-9_-]{4,40})(?:\.html?)?/?$"
)
_CQVIP_ID_VALID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,39}$")

# Title & author cleanup patterns
_WRAPPING_PAIRS: tuple[tuple[str, str], ...] = (
    ("\u300a", "\u300b"),  # 《》
    ("\u201c", "\u201d"),  # “”
    ("\u2018", "\u2019"),  # ‘’
    ('"', '"'),
)
_AUTHOR_SPLIT_RE = re.compile(r"[,，;；、/|]+")
_AUTHOR_MARKER_RE = re.compile(r"(?:\s*[（(][^）)]*(?:通讯|通信|作者|corresponding)[^）)]*[）)]|\s*[*†‡#]+|\s*\d+(?:[,，]\d+)*)\s*$", re.I)
_AUTHOR_TRAILING_ET_AL_RE = re.compile(r"(?:\s*(?:等|et\s+al\.?))$", re.I)

# PDF extraction & filtering
_PDF_META_NAMES: frozenset[str] = frozenset({
    "citation_pdf_url",
    "citation_pdf",
    "bepress_citation_pdf_url",
    "eprints.document_url",
    "wkhealth_pdf_url",
})
_DISALLOWED_EXTENSIONS: frozenset[str] = frozenset({
    ".html", ".htm", ".xhtml", ".shtml",
    ".js", ".mjs", ".css", ".map",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".bmp", ".tif", ".tiff",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp",
    ".xml", ".json", ".txt", ".csv", ".tsv", ".rtf",
    ".mp4", ".mp3", ".avi", ".mov", ".wav", ".flv",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
})
_CHINESE_OA_PDF_PATH_RE = re.compile(
    r"(?i)(?:/pdf/|/article/pdf/|/cn/pdf/|/en/pdf/|/fileup/|/attach/pdf|"
    r"/down(?:load)?pdf|/viewpdf|/showpdf|/getpdf|/createpdf|"
    r"downloadarticlefile\.do|download_pdf)"
)
_ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})

# Defensive login / captcha detection (never bypassed)
_BLOCK_URL_HINTS: tuple[str, ...] = (
    "/login",
    "/signin",
    "/captcha",
    "/verify",
    "/waf",
    "pass.cnki.net",
    "login.cnki.net",
    "account.wanfangdata.com.cn",
    "passport.cqvip.com",
)
_CAPTCHA_TEXT_HINTS: tuple[str, ...] = (
    "人机验证",
    "安全验证",
    "请输入验证码",
    "拖动滑块",
    "滑动验证",
    "访问受限",
    "访问过于频繁",
)
_LOGIN_TEXT_HINTS: tuple[str, ...] = (
    "请先登录",
    "登录后查看",
    "登录后下载",
    "账号登录",
    "登录知网",
    "用户登录",
)

IdentifierKind = Literal["cnki", "wanfang", "cqvip", "doi"]


@dataclass(frozen=True)
class ChineseIdentifier:
    """Normalized identifier parsed from a Chinese literature URL, ID, or DOI."""

    kind: IdentifierKind
    identifier: str
    raw: str
    dbcode: str = ""
    dbname: str = ""
    url: str = ""
    source: str = ""
    is_chinese_doi: bool = False


@dataclass(frozen=True)
class ChinesePageMetadata:
    """Structured metadata and PDF candidate URLs extracted from an HTML page."""

    url: str = ""
    title: str = ""
    authors: tuple[str, ...] = ()
    doi: str = ""
    og_url: str = ""
    pdf_urls: tuple[str, ...] = ()
    journal: str = ""


@dataclass(frozen=True)
class ProbeResult:
    """Result of a lightweight HTTP probe against a Chinese OA page or endpoint."""

    url: str
    ok: bool
    status_code: int = 0
    final_url: str = ""
    pdf_urls: tuple[str, ...] = ()
    metadata: ChinesePageMetadata | None = None
    error: str = ""
    blocked: bool = False


def _clean_input(text: Any) -> str:
    if text is None:
        return ""
    raw = ascii_dashes(str(text))
    raw = _ZERO_WIDTH_RE.sub(" ", raw)
    return raw.strip().strip("<>\u201c\u201d\"'")


def _safe_urlparse(value: str) -> urllib.parse.ParseResult | None:
    try:
        parsed = urllib.parse.urlparse(value)
    except ValueError:
        return None
    if not parsed.scheme and not parsed.netloc:
        return None
    return parsed


def _get_query_param(query: str, *names: str) -> str:
    params = urllib.parse.parse_qs(query, keep_blank_values=False)
    lowered = {k.lower(): v for k, v in params.items()}
    for name in names:
        vals = lowered.get(name.lower())
        if vals and vals[0].strip():
            return urllib.parse.unquote(vals[0]).strip()
    return ""


def _host_matches(host: str, suffixes: tuple[str, ...]) -> bool:
    h = host.lower().rstrip(".")
    return any(h == suffix or h.endswith("." + suffix) for suffix in suffixes)


def _ensure_http_url(url: str) -> str:
    parsed = _safe_urlparse(url.strip())
    if not parsed or parsed.scheme.lower() not in _ALLOWED_SCHEMES or not parsed.netloc:
        return ""
    return url.strip()


def normalize_chinese_doi(value: str) -> str:
    """Normalize a DOI string using ``litloop.identifiers.normalize_doi``.

    Handles ``doi:`` prefixes, ``doi.org`` URLs, URL-encoding, Unicode dashes,
    trailing punctuation, and common PDF suffixes. Returns ``""`` if invalid.
    """
    raw = _clean_input(value)
    if not raw:
        return ""
    # Try direct normalization first, then embedded DOI search.
    candidate = normalize_doi(raw)
    if not _DOI_FULL_RE.match(candidate):
        unquoted = urllib.parse.unquote(raw)
        match = _DOI_FIND_RE.search(unquoted)
        if not match:
            return ""
        candidate = normalize_doi(match.group(1))
    candidate = candidate.rstrip(".,;:)]}>")
    candidate = _DOI_TRAILING_SUFFIX_RE.sub("", candidate)
    if not _DOI_FULL_RE.match(candidate):
        return ""
    return candidate


def is_chinese_doi(value: str) -> bool:
    """Return True if *value* normalizes to a known Chinese academic DOI prefix."""
    norm = normalize_chinese_doi(value)
    if not norm:
        return False
    canon = canonical_doi(norm)
    return any(canon.startswith(prefix) for prefix in CHINESE_DOI_PREFIXES)


def _parse_cnki(raw: str) -> ChineseIdentifier | None:
    prefix_match = _CNKI_PREFIX_RE.match(raw)
    if prefix_match:
        filename = prefix_match.group("filename").strip()
        dbcode = (prefix_match.group("dbcode") or "").upper()
        ident = ChineseIdentifier(
            kind="cnki",
            identifier=filename,
            raw=raw,
            dbcode=dbcode,
            source="cnki",
        )
        return ChineseIdentifier(
            kind="cnki",
            identifier=filename,
            raw=raw,
            dbcode=dbcode,
            url=build_chinese_article_url(ident),
            source="cnki",
        )

    parsed = _safe_urlparse(raw)
    if parsed and parsed.scheme.lower() in _ALLOWED_SCHEMES and _host_matches(
        parsed.hostname or "", ("cnki.net", "cnki.com.cn")
    ):
        filename = _get_query_param(parsed.query, "filename", "FileName")
        dbcode = _get_query_param(parsed.query, "dbcode", "DbCode").upper()
        dbname = _get_query_param(parsed.query, "dbname", "DbName").upper()

        if not filename:
            path_match = _CNKI_HTML_DETAIL_RE.search(urllib.parse.unquote(parsed.path))
            if path_match:
                filename = path_match.group("filename").strip()
                if not dbcode and path_match.group("dbcode"):
                    dbcode = path_match.group("dbcode").upper()

        if filename and _CNKI_ID_VALID_RE.match(filename):
            ident = ChineseIdentifier(
                kind="cnki",
                identifier=filename,
                raw=raw,
                dbcode=dbcode,
                dbname=dbname,
                source="cnki",
            )
            return ChineseIdentifier(
                kind="cnki",
                identifier=filename,
                raw=raw,
                dbcode=dbcode,
                dbname=dbname,
                url=build_chinese_article_url(ident),
                source="cnki",
            )
        return None

    # Bare query-string style: "dbcode=CJFD&filename=ZGXJ202301001"
    fn_match = _CNKI_KV_FILENAME_RE.search(raw)
    if fn_match and "://" not in raw:
        filename = urllib.parse.unquote(fn_match.group(1)).strip()
        if _CNKI_ID_VALID_RE.match(filename):
            db_match = _CNKI_KV_DBCODE_RE.search(raw)
            dn_match = _CNKI_KV_DBNAME_RE.search(raw)
            dbcode = db_match.group(1).upper() if db_match else ""
            dbname = dn_match.group(1).upper() if dn_match else ""
            ident = ChineseIdentifier(
                kind="cnki",
                identifier=filename,
                raw=raw,
                dbcode=dbcode,
                dbname=dbname,
                source="cnki",
            )
            return ChineseIdentifier(
                kind="cnki",
                identifier=filename,
                raw=raw,
                dbcode=dbcode,
                dbname=dbname,
                url=build_chinese_article_url(ident),
                source="cnki",
            )
    return None


def _parse_wanfang(raw: str) -> ChineseIdentifier | None:
    prefix_match = _WANFANG_PREFIX_RE.match(raw)
    if prefix_match:
        item_id = prefix_match.group("id").strip()
        ident = ChineseIdentifier(kind="wanfang", identifier=item_id, raw=raw, source="wanfang")
        return ChineseIdentifier(
            kind="wanfang",
            identifier=item_id,
            raw=raw,
            url=build_chinese_article_url(ident),
            source="wanfang",
        )

    parsed = _safe_urlparse(raw)
    if parsed and parsed.scheme.lower() in _ALLOWED_SCHEMES and _host_matches(
        parsed.hostname or "", ("wanfangdata.com.cn", "wanfangdata.com")
    ):
        item_id = _get_query_param(parsed.query, "id", "ChDivId")
        if not item_id:
            path_match = _WANFANG_PATH_RE.search(urllib.parse.unquote(parsed.path))
            if path_match:
                item_id = path_match.group("id").strip()
        if item_id:
            item_id = re.sub(r"(?i)\.html?$", "", item_id.strip("/"))
        if item_id and _WANFANG_ID_VALID_RE.match(item_id):
            ident = ChineseIdentifier(
                kind="wanfang",
                identifier=item_id,
                raw=raw,
                source="wanfang",
            )
            return ChineseIdentifier(
                kind="wanfang",
                identifier=item_id,
                raw=raw,
                url=build_chinese_article_url(ident),
                source="wanfang",
            )
    return None


def _parse_cqvip(raw: str) -> ChineseIdentifier | None:
    prefix_match = _CQVIP_PREFIX_RE.match(raw)
    if prefix_match:
        item_id = prefix_match.group("id").strip()
        ident = ChineseIdentifier(kind="cqvip", identifier=item_id, raw=raw, source="cqvip")
        return ChineseIdentifier(
            kind="cqvip",
            identifier=item_id,
            raw=raw,
            url=build_chinese_article_url(ident),
            source="cqvip",
        )

    parsed = _safe_urlparse(raw)
    if parsed and parsed.scheme.lower() in _ALLOWED_SCHEMES and _host_matches(
        parsed.hostname or "", ("cqvip.com", "cqvip.com.cn")
    ):
        item_id = _get_query_param(parsed.query, "id", "articleid", "lngid")
        if not item_id:
            path_match = _CQVIP_PATH_RE.search(urllib.parse.unquote(parsed.path))
            if path_match:
                item_id = path_match.group("id").strip()
        if item_id and _CQVIP_ID_VALID_RE.match(item_id):
            ident = ChineseIdentifier(
                kind="cqvip",
                identifier=item_id,
                raw=raw,
                source="cqvip",
            )
            return ChineseIdentifier(
                kind="cqvip",
                identifier=item_id,
                raw=raw,
                url=build_chinese_article_url(ident),
                source="cqvip",
            )
    return None


def parse_chinese_identifier(text: str) -> ChineseIdentifier | None:
    """Parse a CNKI, Wanfang, CQVIP, or DOI reference into a structured identifier.

    Returns ``None`` if *text* does not contain a recognized identifier.
    """
    raw = _clean_input(text)
    if not raw:
        return None

    for parser in (_parse_cnki, _parse_wanfang, _parse_cqvip):
        ident = parser(raw)
        if ident is not None:
            return ident

    doi = normalize_chinese_doi(raw)
    if doi:
        cn_doi = is_chinese_doi(doi)
        canon = canonical_doi(doi)
        return ChineseIdentifier(
            kind="doi",
            identifier=doi,
            raw=raw,
            url=f"https://doi.org/{urllib.parse.quote(canon, safe='/')}",
            source="chinese_doi" if cn_doi else "doi",
            is_chinese_doi=cn_doi,
        )
    return None


def is_chinese_paper_query(text: str) -> bool:
    """Return True if *text* looks like a Chinese paper title, query, or identifier."""
    raw = _clean_input(text)
    if not raw:
        return False
    if _CJK_RE.search(raw):
        return True
    if _PLATFORM_HINT_RE.search(raw):
        return True
    ident = parse_chinese_identifier(raw)
    if ident is not None:
        if ident.kind in {"cnki", "wanfang", "cqvip"}:
            return True
        if ident.kind == "doi" and ident.is_chinese_doi:
            return True
    return False


def normalize_chinese_title(title: str) -> str:
    """Normalize a Chinese (or mixed Chinese/English) paper title.

    Reuses ``litloop.terms.text.ascii_dashes`` for Unicode dash normalization,
    applies NFKC width normalization, strips inline HTML formatting tags and
    wrapping book-title/quote marks, collapses spurious spaces between CJK
    characters from PDF copy-paste, and trims trailing sentence punctuation.
    """
    if not title:
        return ""
    s = html.unescape(str(title))
    s = _FORMATTING_TAG_RE.sub("", s)
    s = _ZERO_WIDTH_RE.sub(" ", s)
    s = unicodedata.normalize("NFKC", s)
    s = ascii_dashes(s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.rstrip("。.;；,，:：").strip()

    # Strip matching wrapping 《》 or quotation marks repeatedly.
    changed = True
    while changed and len(s) >= 2:
        changed = False
        for left, right in _WRAPPING_PAIRS:
            if s.startswith(left) and s.endswith(right):
                inner = s[len(left) : len(s) - len(right)].strip()
                if inner:
                    s = inner
                    changed = True
                    break

    # Collapse spaces between adjacent CJK characters (e.g. "人 工 智 能" -> "人工智能").
    s = re.sub(r"(?<=[\u3400-\u4dbf\u4e00-\u9fff])\s+(?=[\u3400-\u4dbf\u4e00-\u9fff])", "", s)
    # Trim spaces immediately next to full-width or ASCII-normalized CJK punctuation.
    s = re.sub(r"\s*([，。；：、（）【】《》])\s*", r"\1", s)
    s = s.rstrip("。.;；,，:：")
    return s.strip()


def normalize_chinese_authors(authors: str | Sequence[str]) -> list[str]:
    """Split, clean, and deduplicate Chinese/mixed author names in order."""
    if not authors:
        return []
    if isinstance(authors, str):
        raw_items = _AUTHOR_SPLIT_RE.split(authors)
    else:
        raw_items = []
        for entry in authors:
            raw_items.extend(_AUTHOR_SPLIT_RE.split(str(entry or "")))

    result: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        name = html.unescape(item)
        name = _FORMATTING_TAG_RE.sub("", name)
        name = _ZERO_WIDTH_RE.sub(" ", name)
        name = unicodedata.normalize("NFKC", name)
        name = re.sub(r"\s+", " ", name).strip()
        name = _AUTHOR_TRAILING_ET_AL_RE.sub("", name).strip()
        name = _AUTHOR_MARKER_RE.sub("", name).strip()
        # Collapse spaces inside short pure-CJK names (e.g. "张 三" -> "张三").
        if re.fullmatch(r"[\u3400-\u4dbf\u4e00-\u9fff](?:\s+[\u3400-\u4dbf\u4e00-\u9fff]){1,3}", name):
            name = re.sub(r"\s+", "", name)
        if not name or name.lower() in {"等", "et al", "et al."}:
            continue
        key = name.lower()
        if key not in seen:
            seen.add(key)
            result.append(name)
    return result


def build_ncpssd_search_url(query: str, *, field: str = "title", page: int = 1) -> str:
    """Build a search URL for NCPSSD (National Center for Philosophy and Social Sciences Documentation)."""
    q = _clean_input(query)
    if not q:
        return ""
    safe_page = max(1, int(page))
    safe_field = _clean_input(field) or "title"
    params = {
        "search": q,
        "searchname": safe_field,
        "page": str(safe_page),
    }
    return f"{NCPSSD_SEARCH_URL}?{urllib.parse.urlencode(params)}"


def build_ncpssd_detail_url(article_id: str) -> str:
    """Build an article detail URL for NCPSSD from its article identifier."""
    aid = _clean_input(article_id)
    if not aid:
        return ""
    return f"{NCPSSD_DETAIL_URL}?{urllib.parse.urlencode({'id': aid})}"


def build_chinese_article_url(ident: ChineseIdentifier) -> str:
    """Construct a canonical landing page URL for a parsed Chinese identifier."""
    if ident.kind == "cnki":
        params: dict[str, str] = {"filename": ident.identifier}
        if ident.dbcode:
            params["dbcode"] = ident.dbcode.upper()
        if ident.dbname:
            params["dbname"] = ident.dbname.upper()
        return f"{CNKI_DETAIL_URL}?{urllib.parse.urlencode(params)}"
    if ident.kind == "wanfang":
        return WANFANG_PERIODICAL_URL.format(item_id=urllib.parse.quote(ident.identifier, safe="._-"))
    if ident.kind == "cqvip":
        return CQVIP_DETAIL_URL.format(item_id=urllib.parse.quote(ident.identifier, safe="_-"))
    if ident.kind == "doi":
        canon = canonical_doi(ident.identifier)
        return f"https://doi.org/{urllib.parse.quote(canon, safe='/')}" if canon else ""
    return ""


def _path_extension(url_path: str) -> str:
    last_segment = url_path.rsplit("/", 1)[-1]
    if "." not in last_segment:
        return ""
    return "." + last_segment.rsplit(".", 1)[-1].lower()


def _resolve_and_clean_url(raw_url: str, base_url: str) -> str:
    candidate = html.unescape(raw_url or "").strip()
    if not candidate:
        return ""
    lower = candidate.lower()
    if lower.startswith(("javascript:", "mailto:", "data:", "blob:", "tel:", "ftp:", "#")):
        return ""
    resolved = urllib.parse.urljoin(base_url, candidate) if base_url else candidate
    parsed = _safe_urlparse(resolved)
    if not parsed or parsed.scheme.lower() not in _ALLOWED_SCHEMES or not parsed.netloc:
        return ""
    # Strip fragment so identical links differing only by #page=1 deduplicate.
    return urllib.parse.urlunparse(parsed._replace(fragment=""))


def _is_valid_pdf_candidate(url: str, *, from_meta: bool = False) -> bool:
    parsed = _safe_urlparse(url)
    if not parsed or parsed.scheme.lower() not in _ALLOWED_SCHEMES or not parsed.netloc:
        return False
    path = urllib.parse.unquote(parsed.path or "")
    ext = _path_extension(path)
    if ext in _DISALLOWED_EXTENSIONS:
        return False

    query_params = {
        k.lower(): [v.lower() for v in vals]
        for k, vals in urllib.parse.parse_qs(parsed.query).items()
    }
    attach_types = query_params.get("attachtype", [])
    if attach_types and "pdf" not in attach_types:
        return False

    if from_meta:
        return True
    if ext == ".pdf":
        return True
    if _CHINESE_OA_PDF_PATH_RE.search(path) or _CHINESE_OA_PDF_PATH_RE.search(parsed.query):
        return True
    if "pdf" in attach_types:
        return True
    return False


class _ChinesePageParser(HTMLParser):
    """Minimal stdlib HTML parser for academic meta tags, title, and PDF links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta_pdf_urls: list[str] = []
        self.direct_pdf_links: list[str] = []
        self.route_pdf_links: list[str] = []
        self.og_url: str = ""
        self.titles: list[str] = []
        self.authors: list[str] = []
        self.dois: list[str] = []
        self.journal: str = ""
        self._in_title = False
        self._title_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map: dict[str, str] = {}
        for k, v in attrs:
            if k and v is not None:
                attr_map.setdefault(k.lower(), v.strip())

        if t == "title":
            self._in_title = True
            self._title_parts = []
            return

        if t == "meta":
            name = (attr_map.get("name") or attr_map.get("property") or "").lower()
            content = attr_map.get("content", "").strip()
            if not content:
                return
            if name in _PDF_META_NAMES:
                self.meta_pdf_urls.append(content)
            elif name == "og:url" and not self.og_url:
                self.og_url = content
            elif name in {"citation_title", "og:title", "dc.title"}:
                self.titles.append(content)
            elif name in {"citation_author", "dc.creator"}:
                self.authors.append(content)
            elif name in {"citation_doi", "dc.identifier", "dc.identifier.doi"}:
                self.dois.append(content)
            elif name == "dc.identifier.uri" and content.lower().endswith(".pdf"):
                self.meta_pdf_urls.append(content)
            elif name in {"citation_journal_title", "og:site_name"} and not self.journal:
                self.journal = content
            return

        if t == "a":
            href = attr_map.get("href", "")
            if href:
                self._classify_link(href)
            return

        if t in {"iframe", "embed"}:
            src = attr_map.get("src", "")
            if src:
                self._classify_link(src)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title" and self._in_title:
            self._in_title = False
            joined = "".join(self._title_parts).strip()
            if joined:
                self.titles.append(joined)
            self._title_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)

    def _classify_link(self, raw_href: str) -> None:
        parsed = urllib.parse.urlparse(raw_href)
        ext = _path_extension(urllib.parse.unquote(parsed.path or ""))
        if ext == ".pdf":
            self.direct_pdf_links.append(raw_href)
        elif _CHINESE_OA_PDF_PATH_RE.search(raw_href) or "attachtype=pdf" in raw_href.lower():
            self.route_pdf_links.append(raw_href)


def extract_chinese_page_metadata(html_text: str, base_url: str = "") -> ChinesePageMetadata:
    """Extract academic metadata and deduplicated PDF candidate URLs from HTML."""
    if not html_text:
        return ChinesePageMetadata(url=base_url)

    parser = _ChinesePageParser()
    try:
        parser.feed(html_text)
        parser.close()
    except Exception as exc:
        log.debug("Chinese HTML metadata parse error for %s: %s", base_url, exc)

    resolved_og_url = _resolve_and_clean_url(parser.og_url, base_url) if parser.og_url else ""
    effective_base = base_url or resolved_og_url

    pdf_urls: list[str] = []
    seen_pdfs: set[str] = set()

    def _add_pdf(raw_candidate: str, *, from_meta: bool) -> None:
        resolved = _resolve_and_clean_url(raw_candidate, effective_base)
        if not resolved or resolved in seen_pdfs:
            return
        if _is_valid_pdf_candidate(resolved, from_meta=from_meta):
            seen_pdfs.add(resolved)
            pdf_urls.append(resolved)

    for item in parser.meta_pdf_urls:
        _add_pdf(item, from_meta=True)
    for item in parser.direct_pdf_links:
        _add_pdf(item, from_meta=False)
    for item in parser.route_pdf_links:
        _add_pdf(item, from_meta=False)

    title = normalize_chinese_title(parser.titles[0]) if parser.titles else ""
    authors = tuple(normalize_chinese_authors(parser.authors))
    doi = ""
    for raw_doi in parser.dois:
        norm = normalize_chinese_doi(raw_doi)
        if norm:
            doi = norm
            break

    return ChinesePageMetadata(
        url=base_url or resolved_og_url,
        title=title,
        authors=authors,
        doi=doi,
        og_url=resolved_og_url,
        pdf_urls=tuple(pdf_urls),
        journal=normalize_chinese_title(parser.journal) if parser.journal else "",
    )


def extract_pdf_urls_from_html(html_text: str, base_url: str = "") -> list[str]:
    """Return deduplicated, validated PDF candidate URLs extracted from *html_text*."""
    return list(extract_chinese_page_metadata(html_text, base_url=base_url).pdf_urls)


def detect_access_block(html_text: str, final_url: str = "", status_code: int = 0) -> str:
    """Detect HTTP denials, login redirects, or captcha/anti-bot pages.

    Returns a short reason string when blocked, or ``""`` otherwise.
    This helper never attempts to bypass access controls.
    """
    if status_code in {401, 403, 429}:
        return f"http_{status_code}"

    lower_url = (final_url or "").lower()
    if any(hint in lower_url for hint in _BLOCK_URL_HINTS):
        if "captcha" in lower_url or "verify" in lower_url or "waf" in lower_url:
            return "captcha"
        return "login_required"

    if not html_text:
        return ""

    title_match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    page_title = html.unescape(title_match.group(1)).strip() if title_match else ""
    if page_title and is_cloudflare_challenge(page_title):
        return "cloudflare_challenge"

    sample = html_text[:4000]
    if any(sig in sample for sig in _CAPTCHA_TEXT_HINTS):
        return "captcha"
    if len(html_text) < 15000 and any(sig in sample for sig in _LOGIN_TEXT_HINTS):
        return "login_required"
    return ""


def _clamp_timeout(timeout: float) -> float:
    try:
        val = float(timeout)
    except (TypeError, ValueError):
        return _DEFAULT_PROBE_TIMEOUT
    return val if val > 0 else _DEFAULT_PROBE_TIMEOUT


def probe_chinese_oa_page(
    url: str,
    *,
    session: requests.Session | None = None,
    timeout: float = _DEFAULT_PROBE_TIMEOUT,
    headers: dict[str, str] | None = None,
) -> ProbeResult:
    """Perform a lightweight GET probe on a Chinese OA journal or repository page.

    An existing ``requests.Session`` may be injected for offline testing or
    connection reuse. When omitted, a temporary session is created with
    ``trust_env = False`` and closed before returning.
    """
    safe_url = _ensure_http_url(url)
    if not safe_url:
        return ProbeResult(url=str(url or ""), ok=False, error="invalid_url")

    own_session = session is None
    client = session if session is not None else requests.Session()
    if own_session:
        client.trust_env = False

    req_headers: dict[str, str] = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    if headers:
        req_headers.update(headers)

    try:
        resp = client.get(
            safe_url,
            timeout=_clamp_timeout(timeout),
            allow_redirects=True,
            headers=req_headers,
            verify=True,
        )
    except requests.Timeout:
        return ProbeResult(url=safe_url, ok=False, error="timeout")
    except requests.RequestException as exc:
        return ProbeResult(url=safe_url, ok=False, error=f"request_error: {exc}")
    except Exception as exc:
        return ProbeResult(url=safe_url, ok=False, error=f"error: {exc}")
    finally:
        if own_session:
            close_fn = getattr(client, "close", None)
            if callable(close_fn):
                close_fn()

    status_code = int(getattr(resp, "status_code", 0) or 0)
    final_url = str(getattr(resp, "url", "") or safe_url)
    resp_headers = getattr(resp, "headers", None) or {}
    content_type = str(resp_headers.get("Content-Type", "") or "").lower()
    content = getattr(resp, "content", b"") or b""

    if status_code in {401, 403, 429}:
        return ProbeResult(
            url=safe_url,
            ok=False,
            status_code=status_code,
            final_url=final_url,
            error=f"http_{status_code}",
            blocked=True,
        )
    if status_code >= 400:
        return ProbeResult(
            url=safe_url,
            ok=False,
            status_code=status_code,
            final_url=final_url,
            error=f"http_{status_code}",
        )

    if "application/pdf" in content_type or (
        content.startswith(b"%PDF-") and _is_valid_pdf_candidate(final_url, from_meta=True)
    ):
        return ProbeResult(
            url=safe_url,
            ok=True,
            status_code=status_code,
            final_url=final_url,
            pdf_urls=(final_url,),
        )

    text = getattr(resp, "text", "") or ""
    block_reason = detect_access_block(text, final_url=final_url, status_code=status_code)
    if block_reason:
        return ProbeResult(
            url=safe_url,
            ok=False,
            status_code=status_code,
            final_url=final_url,
            error=block_reason,
            blocked=True,
        )

    meta = extract_chinese_page_metadata(text, base_url=final_url)
    return ProbeResult(
        url=safe_url,
        ok=True,
        status_code=status_code,
        final_url=final_url,
        pdf_urls=meta.pdf_urls,
        metadata=meta,
    )


def probe_ncpssd_article(
    article_id_or_url: str,
    *,
    session: requests.Session | None = None,
    timeout: float = _DEFAULT_PROBE_TIMEOUT,
) -> ProbeResult:
    """Probe an NCPSSD article detail page given its ID or full URL."""
    raw = _clean_input(article_id_or_url)
    if not raw:
        return ProbeResult(url="", ok=False, error="empty_article_id")

    parsed = _safe_urlparse(raw)
    if parsed and parsed.scheme.lower() in _ALLOWED_SCHEMES:
        target_url = raw
    else:
        target_url = build_ncpssd_detail_url(raw)
    return probe_chinese_oa_page(target_url, session=session, timeout=timeout)


def probe_ncpssd_search(
    query: str,
    *,
    session: requests.Session | None = None,
    timeout: float = _DEFAULT_PROBE_TIMEOUT,
    field: str = "title",
    page: int = 1,
) -> ProbeResult:
    """Probe an NCPSSD search listing page for a query string."""
    url = build_ncpssd_search_url(query, field=field, page=page)
    if not url:
        return ProbeResult(url="", ok=False, error="empty_query")
    return probe_chinese_oa_page(url, session=session, timeout=timeout)
