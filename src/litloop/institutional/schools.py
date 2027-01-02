"""School database for multi-university WebVPN support."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from ..log import get_logger

log = get_logger()

_DEFAULT_KEY = b"wrdvpnisthebest!"

_DATA_DIR = Path(__file__).parent.parent / "data"
_DATA_FILE = _DATA_DIR / "webvpn.json"


_schools_cache: list["SchoolEntry"] | None = None
_schools_cache_key: tuple[str, int | None, int | None] | None = None


@dataclass
class SchoolEntry:
    name: str
    province: str
    host: str
    key: bytes
    iv: bytes
    school_type: str = "webvpn"  # "webvpn", "easyconnect", "atrust", or "ezproxy"
    gateway: str = ""  # EasyConnect/aTrust gateway domain


def _user_schools_file() -> Path:
    """Resolve user-supplied schools.json inside the LitLoop data directory."""
    env_dir = os.environ.get("LITLOOP_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir) / "schools.json"
    from ..config import DATA_DIR

    return Path(DATA_DIR) / "schools.json"


def _file_cache_key(path: Path) -> tuple[str, int | None, int | None]:
    try:
        st = path.stat()
        return (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        return (str(path), None, None)


def _load_db() -> dict:
    if _DATA_FILE.exists():
        return json.loads(_DATA_FILE.read_text(encoding="utf-8"))

    return {}


def _load_user_db(path: Path | None = None) -> dict:
    target = path if path is not None else _user_schools_file()
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        log.warning("Failed to load user schools file %s: %s", target, exc)
        return {}
    if not isinstance(data, dict):
        log.warning("User schools file %s must contain a JSON object; skipping", target)
        return {}
    return data


def _iter_db_entries(db: dict) -> list[SchoolEntry]:
    result: list[SchoolEntry] = []
    for key, val in db.items():
        if not isinstance(val, dict):
            continue
        # Support flat format {"学校名": {"host": "...", "province": "..."}}
        if isinstance(val.get("host"), str):
            province = str(val.get("province") or "自定义")
            entry = _parse_entry(str(key), province, val)
            if entry:
                result.append(entry)
            continue
        # Standard province-grouped format matching webvpn.json
        for name, info in val.items():
            if not isinstance(info, dict):
                continue
            entry = _parse_entry(str(name), str(key), info)
            if entry:
                result.append(entry)
    return result


def clear_schools_cache() -> None:
    """Reset the in-memory school cache."""
    global _schools_cache, _schools_cache_key
    _schools_cache = None
    _schools_cache_key = None


def _parse_entry(name: str, province: str, info: dict) -> SchoolEntry | None:
    host = info.get("host", "").strip()
    if not host:
        return None
    if not host.startswith("http"):
        host = f"https://{host}"

    key_str = info.get("crypto_key", "")
    iv_str = info.get("crypto_iv", "")

    key = key_str.encode("utf-8") if key_str else _DEFAULT_KEY
    iv = iv_str.encode("utf-8") if iv_str else key

    school_type = info.get("type", "webvpn")
    gateway = info.get("gateway", "")

    return SchoolEntry(
        name=name, province=province, host=host,
        key=key, iv=iv, school_type=school_type, gateway=gateway,
    )


def list_schools() -> list[SchoolEntry]:
    global _schools_cache, _schools_cache_key
    user_file = _user_schools_file()
    cache_key = _file_cache_key(user_file)
    if _schools_cache is not None and _schools_cache_key == cache_key:
        return _schools_cache

    by_name: dict[str, SchoolEntry] = {}
    for entry in _iter_db_entries(_load_db()):
        by_name[entry.name] = entry
    for entry in _iter_db_entries(_load_user_db(user_file)):
        by_name[entry.name] = entry

    _schools_cache = list(by_name.values())
    _schools_cache_key = cache_key
    return _schools_cache


_SCHOOL_ALIASES: dict[str, tuple[str, ...]] = {
    "北京航空航天大学": ("北航", "buaa"),
    "北京大学": ("北大", "pku"),
    "清华大学": ("清华", "thu"),
    "上海交通大学": ("上交", "上交大", "sjtu"),
    "中国科学技术大学": ("中科大", "科大", "ustc"),
    "浙江大学": ("浙大", "zju"),
    "哈尔滨工业大学": ("哈工大", "hit"),
    "哈尔滨工业大学（深圳）": ("哈工大", "哈工大深圳", "hitsz"),
    "西安交通大学": ("西交", "西交大", "xjtu"),
    "华中科技大学": ("华科", "华中大", "hust"),
    "北京理工大学": ("北理", "北理工", "bit"),
    "北京邮电大学": ("北邮", "bupt"),
    "北京师范大学": ("北师", "北师大", "bnu"),
    "复旦大学": ("复旦", "fdu"),
    "南京大学": ("南大", "nju"),
    "武汉大学": ("武大", "whu"),
    "中山大学": ("中大", "sysu"),
    "同济大学": ("同济",),
    "天津大学": ("天大", "tju"),
    "南开大学": ("南开", "nku"),
    "四川大学": ("川大", "scu"),
    "山东大学": ("山大", "sdu"),
    "厦门大学": ("厦大", "xmu"),
    "东南大学": ("东大", "seu"),
    "大连理工大学": ("大工", "dlut"),
    "华南理工大学": ("华工", "scut"),
    "电子科技大学": ("成电", "uestc"),
    "西北工业大学": ("西工大", "nwpu"),
    "中南大学": ("中南", "csu"),
    "吉林大学": ("吉大", "jlu"),
    "重庆大学": ("重大", "cqu"),
    "兰州大学": ("兰大", "lzu"),
    "东北大学": ("东北大", "neu"),
    "湖南大学": ("湖大", "hnu"),
    "中国人民大学": ("人大", "ruc"),
    "中国农业大学": ("农大", "中农", "cau"),
    "国防科技大学": ("国防科大", "nudt"),
    "华东师范大学": ("华师大", "ecnu"),
    "中国科学院大学": ("国科大", "ucas"),
    "北京科技大学": ("北科", "ustb"),
    "北京交通大学": ("北交", "bjtu"),
    "北京化工大学": ("北化", "buct"),
    "西安电子科技大学": ("西电", "xidian"),
    "南京航空航天大学": ("南航", "nuaa"),
    "南京理工大学": ("南理", "njust"),
    "哈尔滨工程大学": ("哈工程", "hrbeu"),
    "苏州大学": ("苏大", "suda"),
    "郑州大学": ("郑大", "zzu"),
    "华北电力大学": ("华电", "ncepu"),
    "北京中医药大学": ("北中医", "bucm"),
    "上海外国语大学": ("上外", "sisu"),
}


def _is_subsequence(needle: str, haystack: str) -> bool:
    it = iter(haystack)
    return all(ch in it for ch in needle)


def _match_rank(query_lower: str, entry: SchoolEntry) -> int | None:
    name_l = entry.name.lower()
    aliases = [a.lower() for a in _SCHOOL_ALIASES.get(entry.name, ())]
    if query_lower == name_l or query_lower in aliases:
        return 0
    if query_lower in name_l or any(query_lower in a for a in aliases):
        return 1
    if query_lower in entry.host.lower():
        return 2
    if query_lower in entry.province.lower():
        return 3
    if len(query_lower) >= 2 and _is_subsequence(query_lower, name_l):
        return 4
    return None


def search_schools(query: str) -> list[SchoolEntry]:
    query_lower = query.strip().lower()
    if not query_lower:
        return list_schools()
    scored: list[tuple[int, int, str, SchoolEntry]] = []
    for entry in list_schools():
        rank = _match_rank(query_lower, entry)
        if rank is not None:
            scored.append((rank, len(entry.name), entry.name, entry))
    scored.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item[3] for item in scored]


def get_school(name: str) -> SchoolEntry:
    schools = list_schools()

    for s in schools:
        if s.name == name:
            return s

    matches = [s for s in schools if name in s.name]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        matches.sort(key=lambda s: len(s.name))
        return matches[0]

    for s in schools:
        if s.name in name:
            return s

    q = name.strip().lower()
    if q:
        for s in schools:
            if q in [a.lower() for a in _SCHOOL_ALIASES.get(s.name, ())]:
                return s
        ranked = search_schools(name)
        if ranked:
            return ranked[0]

    raise ValueError(f"School not found: '{name}'. Use instsci_schools to list.")
