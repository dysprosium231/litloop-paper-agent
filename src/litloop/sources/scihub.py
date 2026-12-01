"""Sci-Hub source with domain rotation, CAPTCHA detection, and Tor support."""

from __future__ import annotations

import atexit
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests

from ..config import DEFAULT_SCIHUB_DOMAINS
from . import scihub_domains as domain_db
from .scihub_domains import (
    load_stats,
    record_result,
    update_probe,
    set_probe_timestamp,
    get_probe_timestamp,
    get_wall_state,
    set_wall_state,
)
from ..log import get_logger
from . import scihub_speed
from ..network import fetch, proxy_dict, select_proxy_for_url, _is_cloudflare_block, USER_AGENT
from ..download.pdf import extract_pdf_url_from_html, is_pdf_file, success, _response_looks_pdf

log = get_logger()

# Track domains that require browser bypass (in-memory, per session)
_browser_domains: set[str] = set()

def _mark_browser_required(domain: str, config: dict[str, Any]) -> None:
    """Mark a domain as requiring browser bypass for future ranking."""
    _browser_domains.add(domain)

def _is_browser_domain(domain: str) -> bool:
    """Check if domain requires browser bypass."""
    return domain in _browser_domains


# ---------------------------------------------------------------------------
# Persistent browser-worker pool
# ---------------------------------------------------------------------------
# Every browser-backed Sci-Hub attempt (browser-first download, tab racing,
# Cloudflare/ALTCHA bypass) runs on THIS pool instead of ad-hoc per-paper
# executors. Its threads live for the whole process, so each worker's
# thread-local browser (browser_engine._get_shared_browser) is created once
# and reused for every paper: no per-paper window flashing, no per-paper
# startup cost, and Cloudflare clearance cookies survive between attempts.
# Workers are closed by _shutdown_scihub_pool (registered below) — never per
# paper. browser_engine's atexit reaper is the last-resort backstop.

_RACE_POOL: ThreadPoolExecutor | None = None
_RACE_POOL_LOCK = threading.Lock()


_HTTP_POOL: ThreadPoolExecutor | None = None


def _submit(pool: ThreadPoolExecutor, fn: Any, *args: Any, **kwargs: Any) -> Any:
    """Submit to the long-lived Sci-Hub pool.

    The task knows which paper it works for (``carry_owner``: a waived paper's
    task must not launch a browser), but the browser it opens is the worker's
    own and serves later papers too, so it is registered as SHARED: skipping or
    finishing one paper does not kill it under the next (DeepSeek review
    2026-10-19); cancelling the job does."""
    from ..browser.backend import carry_owner, shared

    owned = carry_owner(fn)

    def run(*a: Any, **k: Any) -> Any:
        with shared():
            return owned(*a, **k)
    return pool.submit(run, *args, **kwargs)


def _lane_that_cleans_up(fn: Any, doi: str, domain: str, src_output: Path,
                         config: dict[str, Any], use_tor: bool,
                         fail_notes: list[str] | None, race_over: threading.Event) -> Any:
    """One mirror lane of the Sci-Hub race.

    The race returns as soon as a mirror delivers, and the other lanes keep
    running in the background; the cleanup at that moment cannot see a file a
    loser is still writing, so "<doi>_Sci-Hub_scihub_<mirror>.pdf" stayed in
    the folder (2026-11-03). Each lane drops its own copy once the race is
    over. A winner has already renamed its file to the download path, so
    nothing left on the lane's own path is read by anyone.
    """
    try:
        return fn(doi, domain, src_output, config, use_tor, fail_notes)
    finally:
        if race_over.is_set() and src_output.exists():
            try:
                src_output.unlink(missing_ok=True)
            except OSError:
                pass


def _race_pool(config: dict[str, Any]) -> ThreadPoolExecutor:
    """Workers for the mirror race. With browsers, few (scihub_browser_workers:
    each may hold a window). Over HTTP only, plenty (scihub_http_workers):
    4 papers x 3 mirrors queued behind 3 workers, and losers still holding them,
    made a short list's first round take minutes (2026-10-17)."""
    global _RACE_POOL, _HTTP_POOL
    if not config.get("scihub_use_browser", True):
        with _RACE_POOL_LOCK:
            if _HTTP_POOL is None:
                workers = max(1, int(config.get("scihub_http_workers", 12) or 12))
                _HTTP_POOL = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="scihub-http")
            return _HTTP_POOL
    with _RACE_POOL_LOCK:
        if _RACE_POOL is None:
            workers = max(1, int(config.get("scihub_browser_workers", 3) or 3))
            _RACE_POOL = ThreadPoolExecutor(
                max_workers=workers, thread_name_prefix="scihub-browser"
            )
        return _RACE_POOL


def _close_my_browser() -> None:
    """Runs INSIDE a pool worker: closes that worker's own thread-local browser."""
    try:
        from ..browser.engine import shutdown_shared_browser
        shutdown_shared_browser()
    except Exception:
        pass


def _shutdown_scihub_pool() -> None:
    """Gracefully close every pool worker's browser, then the pool. Idempotent."""
    global _RACE_POOL
    with _RACE_POOL_LOCK:
        pool, _RACE_POOL = _RACE_POOL, None
    if pool is None:
        return
    try:
        # Idle workers each pick up one shutdown task and close their own
        # browser in their own thread (Playwright sync objects are
        # thread-affine). shutdown(wait=False) so a worker stuck in an
        # interactive Cloudflare wait can't hang process exit; anything
        # missed here is tree-killed by the process-exit reaper in
        # browser_engine (issue #57).
        for _ in range(pool._max_workers):  # type: ignore[attr-defined]
            pool.submit(_close_my_browser)
        pool.shutdown(wait=False)
    except Exception:
        pass


atexit.register(_shutdown_scihub_pool)

# ---------------------------------------------------------------------------
# Verification-wall pacing (ALTCHA gates, e.g. sci-hub.ru)
# ---------------------------------------------------------------------------
# Empirically (2026-08-30 live tests): the gate escalates with request
# VELOCITY, not per session — solving works once, then rapid repeat
# verifications earn a standing "你是机器人吗" wall on every request. So the
# winning strategy is pacing (space verifications out) plus exponential
# cooldown when a wall persists after a solve, instead of hammering.

_WALL_MIN_SPACING_SEC = 25.0     # min gap between verification solves
_WALL_COOLDOWN_BASE_SEC = 90.0   # first persistent-wall cooldown
_WALL_COOLDOWN_CAP_SEC = 900.0   # never cool down longer than this
_MIRROR_STRUCTURAL_COOLDOWN_SEC = 7200.0  # structurally broken mirror: skip 2h

# Serialize INTERACTIVE Turnstile solving across pool workers. Each pool
# worker owns a browser, so without this lock N workers hitting a gate open N
# "please click the captcha" windows at once. Queued workers re-check after
# the first solve; the clearance cookie is shared per domain, so they usually
# pass without a new human challenge.
_TURNSTILE_INTERACTIVE_LOCK = threading.Lock()


def _wall_guard(domain: str, config: dict[str, Any]) -> bool:
    """True while a domain is cooling down after persistent walls — skip it.

    State lives in domain_db (wall_state table): persistent across processes
    and sessions. Do NOT reintroduce in-memory health dicts — that split
    caused three generations of mirror-health rework.
    """
    st = domain_db.get_wall_state(domain, config)
    return time.time() < st["cooldown_until"]


def _wall_pace(domain: str, config: dict[str, Any]) -> None:
    """Sleep so consecutive verification solves stay spaced out."""
    st = domain_db.get_wall_state(domain, config)
    wait = _WALL_MIN_SPACING_SEC - (time.time() - st["last_solve"])
    if wait > 0:
        time.sleep(min(wait, _WALL_MIN_SPACING_SEC))


def _note_wall(domain: str, config: dict[str, Any]) -> None:
    """A wall persisted after a solve attempt — escalate the cooldown."""
    st = domain_db.get_wall_state(domain, config)
    walls = int(st["walls"]) + 1
    cooldown = min(_WALL_COOLDOWN_BASE_SEC * (3 ** (walls - 1)), _WALL_COOLDOWN_CAP_SEC)
    until = time.time() + cooldown
    domain_db.set_wall_state(domain, config, last_solve=time.time(), walls=walls, cooldown_until=until)
    log.info(f"   Sci-Hub: {domain} verification wall persists — cooling down {cooldown:.0f}s")


def _note_wall_success(domain: str, config: dict[str, Any]) -> None:
    """A solve cleared the wall — reset escalations, record the solve time."""
    domain_db.set_wall_state(domain, config, last_solve=time.time(), walls=0, cooldown_until=0.0)


def _note_structural(domain: str, config: dict[str, Any]) -> None:
    """Structurally broken response (homepage shell / interactive gate).

    Unlike transient walls, re-paying the timeout every paper is pure loss:
    skip the mirror for hours. It retries automatically once the cooldown
    lapses, so a mirror that comes back to life is picked up again.
    """
    until = time.time() + _MIRROR_STRUCTURAL_COOLDOWN_SEC
    domain_db.set_wall_state(domain, config, last_solve=time.time(), walls=1, cooldown_until=until)
    log.info(f"   Sci-Hub: {domain} structurally broken — skipping for "
             f"{_MIRROR_STRUCTURAL_COOLDOWN_SEC / 3600:.0f}h")


def _classify_mirror_page(html: str) -> str:
    """Classify a mirror response: turnstile | homepage | other.

    ALTCHA walls are intentionally NOT classified here — the dedicated ALTCHA
    solver handles them.
    """
    low = (html or "").lower()
    if "challenges.cloudflare.com/turnstile" in low or "verification - sci-hub" in low:
        return "turnstile"
    if "search proxy to download" in low:
        return "homepage"
    return "other"


def _racing_browser_headless(config: dict[str, Any]) -> bool:
    """Mirror the headless computation used to launch the racing browser."""
    return bool(config.get("scihub_browser_headless", config.get("browser_headless", False)))


_PROBE_TTL_HOURS = 4
_SCIHUB_PROBE_WORKERS = 8


def _probe_single_domain(domain: str, proxy: str | None, timeout: tuple[int, int]) -> tuple[str, bool, float]:
    proxies = proxy_dict(proxy)
    t0 = time.time()
    try:
        s = requests.Session()
        s.trust_env = False
        resp = s.get(domain, timeout=timeout, proxies=proxies, allow_redirects=True,
                     headers={"User-Agent": USER_AGENT})
        # Accept 200/302/301 as reachable (302/301 = redirect, still means domain is alive)
        # 403/503 = reachable but blocked (Cloudflare) — still mark reachable for browser bypass
        reachable = resp.status_code in (200, 301, 302, 403, 503)
        ok = resp.status_code == 200 and ("sci-hub" in resp.text[:5000].lower() or "scihub" in resp.text[:5000].lower())
        # 403/503 with Cloudflare signature = reachable via browser
        if resp.status_code in (403, 503) and _is_cloudflare_block(resp):
            _mark_browser_required(domain, None)
            reachable = True
        latency = (time.time() - t0) * 1000
        return (domain, ok if ok else reachable, latency)
    except requests.exceptions.Timeout:
        # Timeout doesn't mean unreachable - just slow
        latency = (time.time() - t0) * 1000
        return (domain, True, latency)
    except Exception as e:
        log.debug(f"Sci-Hub probe {domain}: {type(e).__name__}")
        return (domain, False, 99999.0)


_PROBE_RUNNING = threading.Lock()


def _probe_in_background(config: dict[str, Any]) -> None:
    """_probe_scihub_domains off the paper's path; one at a time (papers of a
    round start together and would otherwise all probe)."""
    if not _PROBE_RUNNING.acquire(blocking=False):
        return

    def run() -> None:
        try:
            _probe_scihub_domains(config)
        except Exception as exc:
            log.info(f"   Sci-Hub: background probe failed: {type(exc).__name__}: {exc}")
        finally:
            _PROBE_RUNNING.release()
    threading.Thread(target=run, name="scihub-probe", daemon=True).start()


def _probe_scihub_domains(config: dict[str, Any]) -> None:
    last_probe = get_probe_timestamp(config)
    now = time.time()
    if now - last_probe < _PROBE_TTL_HOURS * 3600:
        return

    proxy = select_proxy_for_url("https://sci-hub.mksa.top", config)
    domains = config.get("scihub_domains") or DEFAULT_SCIHUB_DOMAINS
    timeout = (5, 10)

    pool = ThreadPoolExecutor(max_workers=_SCIHUB_PROBE_WORKERS)
    futures = {pool.submit(_probe_single_domain, d, proxy, timeout): d for d in domains}
    pending = set(futures)
    try:
        for future in as_completed(futures, timeout=15):
            pending.discard(future)
            domain, ok, latency = future.result()
            update_probe(domain, ok, round(latency, 1), config)
    except TimeoutError:
        # A mirror that hangs past the probe window is unreachable for now.
        # Raising here used to abort the whole Sci-Hub source on every call
        # (the probe timestamp was never set, so the next call re-probed).
        for future in pending:
            update_probe(futures[future], False, 15.0, config)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    set_probe_timestamp(config)


def _is_browser_available(config: dict[str, Any]) -> bool:
    """Check if CloakBrowser is available. Returns False in asyncio context.

    scihub_use_browser=false turns every browser path of the grey sources off:
    ALTCHA mirrors are handled over plain HTTP (sources/altcha.py), and
    Turnstile-only mirrors are skipped instead of opening windows.
    """
    if not config.get("scihub_use_browser", True):
        return False
    # A running asyncio loop normally means "user asyncio code — the Playwright
    # sync API cannot serve it". Exception: our persistent pool workers, where
    # the loop was created by the sync API itself (browser_engine tracks it).
    try:
        import asyncio
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None:
        from ..browser.engine import is_playwright_owned_loop
        if not is_playwright_owned_loop(loop):
            return False
    try:
        from ..browser.engine import is_available
        return is_available(config)
    except Exception:
        return False


def _solve_altcha_and_reload(
    solve_result: dict[str, Any],
    landing_url: str,
    doi: str,
    output_path: Path,
    config: dict[str, Any],
) -> dict[str, Any] | None:
    """Solve ALTCHA anti-bot verification on a Sci-Hub page, then reload and extract PDF.

    ALTCHA is a proof-of-work CAPTCHA used by sci-hub.ru. The page shows a checkbox
    labelled "不是" (No/Not a robot). After clicking, a proof-of-work computation runs,
    then the page shows "您是人类！" (You are human!). Once verified, we reload the page
    to get the actual paper content.
    """
    import time as _time

    try:
        from ..browser.engine import get_browser_page
    except ImportError:
        log.info("   [altcha] browser engine not available for ALTCHA bypass")
        return None

    domain = urllib.parse.urlparse(landing_url).netloc
    if _wall_guard(domain, config):
        log.info(f"   [altcha] {domain} in wall cooldown — skipping this attempt")
        return None
    _wall_pace(domain, config)

    page = None
    try:
        page = get_browser_page(config)
        if not page:
            log.info("   [altcha] could not get browser page")
            return None

        # Navigate to the landing URL
        page.goto(landing_url, wait_until="domcontentloaded", timeout=20000)
        _time.sleep(2)

        # Find and click the ALTCHA checkbox
        checkbox_selectors = [
            "input[type='checkbox']",
            "#altcha_checkbox",
            "[id^='altcha_checkbox_']",
        ]
        clicked = False
        for selector in checkbox_selectors:
            try:
                el = page.query_selector(selector)
                if el:
                    el.click(timeout=5000)
                    clicked = True
                    log.info(f"   [altcha] clicked checkbox: {selector}")
                    break
            except Exception:
                continue

        if not clicked:
            # Try clicking the "不是" div
            try:
                no_btn = page.query_selector("div[onclick='check()']")
                if no_btn:
                    no_btn.click(timeout=5000)
                    clicked = True
                    log.info("   [altcha] clicked '不是' button")
            except Exception:
                pass

        if not clicked:
            log.info("   [altcha] could not find checkbox/button to click")
            return None

        # Wait for verification to complete (poll for "您是人类" or "verified")
        for i in range(15):
            _time.sleep(1)
            try:
                body_text = page.evaluate("() => document.body ? document.body.innerText : ''")
            except Exception:
                continue
            if "您是人类" in body_text or "verified" in body_text.lower():
                log.info(f"   [altcha] verified after {i + 3}s")
                break
            if i % 5 == 4:
                log.info(f"   [altcha] still verifying... ({i + 3}s)")

        # Reload the page to get the actual paper content
        log.info("   [altcha] reloading page after verification...")
        page.goto(landing_url, wait_until="domcontentloaded", timeout=20000)
        _time.sleep(2)

        # Now try to extract PDF
        try:
            html = page.content()
        except Exception:
            log.info("   [altcha] failed to get page content after reload")
            return None

        # Check for a PERSISTENT wall: if the reloaded page is still the
        # "你是机器人吗" verification, solving again would only deepen the
        # rate limit — record it and let the cooldown skip this domain.
        from ..download.pdf import is_pdf_file, success, extract_pdf_url_from_html
        from ..browser.engine import download_pdf_via_browser

        lower = html.lower()
        if "你是机器人吗" in html or "altcha" in lower and "iframe" not in lower:
            _note_wall(domain, config)
            log.info("   [altcha] verification wall persists after solve")
            return None

        if any(sig in lower for sig in ["article not found", "статья не найдена", "не найден"]):
            log.info("   [altcha] article not found after verification")
            return None

        # Extract PDF URL
        pdf_url = extract_pdf_url_from_html(html, landing_url)
        if pdf_url:
            log.info(f"   [altcha] found PDF: {pdf_url[:80]}")
            if download_pdf_via_browser(pdf_url, output_path, config):
                if is_pdf_file(output_path):
                    _note_wall_success(domain, config)
                    return success(doi, output_path, "Sci-Hub(altcha)")

        log.info("   [altcha] no PDF found after verification")
        return None

    except Exception as e:
        log.info(f"   [altcha] error: {e}")
        return None
    finally:
        if page:
            try:
                page.close()
            except Exception:
                pass


def _browser_first_download(
    landing_url: str,
    doi: str,
    output_path: Path,
    config: dict[str, Any],
    fail_notes: list[str] | None = None,
) -> dict[str, Any] | None:
    """Try browser-first download for Sci-Hub. Bypasses Cloudflare/CAPTCHA.

    fail_notes (optional): appended with a short classification string at
    every failure exit so callers can report WHY Sci-Hub gave up
    (not_in_library / challenge_* / network / http_*).
    """
    try:
        from ..browser.engine import solve_url, download_pdf_via_browser
        from ..download.pdf import is_pdf_file, success, extract_pdf_url_from_html
        from urllib.parse import urlparse
        domain = urlparse(landing_url).netloc or landing_url[:40]

        log.info(f"   [browser-first] trying {landing_url[:80]}")
        result = solve_url(landing_url, config, max_timeout=30000)
        if not result:
            log.info(f"   [browser-first] no response")
            if fail_notes is not None:
                fail_notes.append("network(no response)")
            return None

        solution = result.get("solution", {})
        html = solution.get("response", "")
        if not html:
            log.info(f"   [browser-first] empty response")
            if fail_notes is not None:
                fail_notes.append("network(empty response)")
            return None

        # Check for article not found
        lower = html.lower()
        if any(sig in lower for sig in ["article not found", "статья не найдена", "не найден"]):
            log.info(f"   [browser-first] article not found on {domain}")
            if fail_notes is not None:
                fail_notes.append("not_in_library")
            return None

        # Structural failures: mirror shell or interactive gate. These cost a
        # fixed timeout every paper until cooled down — note once, skip for hours.
        kind = _classify_mirror_page(html)
        if kind == "homepage":
            _note_structural(domain, config)
            log.info(f"   [browser-first] {domain} serves its homepage shell — structural, cooling down")
            if fail_notes is not None:
                fail_notes.append("structural_homepage")
            return None
        if kind == "turnstile":
            if _racing_browser_headless(config) or not config.get("scihub_turnstile_click", True):
                _note_structural(domain, config)
                log.info(f"   [browser-first] Turnstile gate on {domain} — headless/no-click session, cooling down")
                return None
            # Interactive mode: surface it on the progress bar, wait for one
            # human click. The clearance cookie then lasts the whole batch.
            # Serialized across pool workers — see _TURNSTILE_INTERACTIVE_LOCK.
            with _TURNSTILE_INTERACTIVE_LOCK:
                from ..browser.engine import get_browser_page
                page = get_browser_page(config)
                if page is None:
                    _note_structural(domain, config)
                    return None
                attention_key = f"turnstile:{domain}"
                try:
                    from ..download import progress as _pr
                    _pr.set_attention(attention_key, "请在浏览器窗口完成 Turnstile 人机验证",
                                      current=doi, phase="人工验证")
                except Exception:
                    _pr = None
                passed = False
                try:
                    deadline = time.time() + max(30, int(config.get("turnstile_wait_sec", 180)))
                    while time.time() < deadline:
                        time.sleep(5)
                        page.goto(landing_url, wait_until="domcontentloaded", timeout=30000)
                        html = page.content()
                        if _classify_mirror_page(html) != "turnstile":
                            passed = True
                            break
                    if not passed:
                        log.info(f"   [browser-first] Turnstile not passed within wait window")
                        if fail_notes is not None:
                            fail_notes.append("challenge_turnstile_timeout")
                        return None
                    solution["url"] = page.url
                    log.info(f"   [browser-first] Turnstile cleared by human — cookie kept for the batch")
                finally:
                    if _pr is not None:
                        try:
                            _pr.clear_attention(attention_key)
                        except Exception:
                            pass
                    try:
                        page.close()
                    except Exception:
                        pass
                lower = html.lower()

        # Check for ALTCHA anti-bot verification (used by sci-hub.ru and other mirrors)
        if any(sig in lower for sig in ["altcha", "你是机器人吗", "not a robot"]):
            log.info(f"   [browser-first] ALTCHA detected on {domain}, attempting bypass...")
            try:
                altcha_result = _solve_altcha_and_reload(result, landing_url, doi, output_path, config)
                if altcha_result:
                    return altcha_result
            except Exception as e:
                log.info(f"   [browser-first] ALTCHA bypass failed: {e}")

        # Check for Cloudflare challenge page
        if any(sig in lower for sig in ["checking your browser", "just a moment", "cf-browser-verification"]):
            log.info(f"   [browser-first] Cloudflare challenge on {domain}, page may need more time")
            # The solve_url should have waited, but if we still see the challenge,
            # mark this domain as needing browser bypass for future attempts
            if fail_notes is not None:
                fail_notes.append("challenge_cloudflare")
            return None

        # Check for empty embed (Sci-Hub has no PDF)
        if '<embed' in lower and 'src=""' in lower:
            log.info(f"   [browser-first] empty embed — article not in Sci-Hub database")
            if fail_notes is not None:
                fail_notes.append("not_in_library")
            return None

        # Extract PDF URL from HTML
        pdf_url = extract_pdf_url_from_html(html, solution.get("url", landing_url))
        if pdf_url:
            log.info(f"   [browser-first] found PDF: {pdf_url[:80]}")
            # Download via browser (handles Cloudflare on PDF host too)
            if download_pdf_via_browser(pdf_url, output_path, config):
                # Retry is_pdf_file check — browser may still be flushing to disk
                for _retry in range(5):
                    if is_pdf_file(output_path):
                        return success(doi, output_path, f"Sci-Hub(browser)")
                    time.sleep(0.2)
                log.info(f"   [browser-first] downloaded but file not recognized as PDF")

        # Check if the response itself is a PDF
        import base64
        resp_data = solution.get("response", "")
        if isinstance(resp_data, str) and len(resp_data) > 5000:
            try:
                pdf_bytes = base64.b64decode(resp_data) if resp_data.startswith("JVBER") else resp_data.encode("utf-8")
                if pdf_bytes[:5] == b"%PDF-":
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path.write_bytes(pdf_bytes)
                    if is_pdf_file(output_path):
                        return success(doi, output_path, f"Sci-Hub(browser)")
            except Exception:
                pass

        log.info(f"   [browser-first] no PDF found in response")
        if fail_notes is not None:
            fail_notes.append("not_in_library(no pdf in response)")
        return None
    except Exception as e:
        log.info(f"   [browser-first] error: {e}")
        if fail_notes is not None:
            fail_notes.append(f"network({type(e).__name__})")
        return None


def _said_absent(domain: str, fail_notes: list[str]) -> bool:
    """The domain answered "not in the library": a correct answer, not a failure of the mirror."""
    return any(n.endswith(f"@{domain}") and n.startswith("not_in_library") for n in fail_notes)


# _http_altcha_download's answer when the gate was solved and the article page
# has no PDF: the mirror does not hold the paper, so no browser is opened for it.
ABSENT: dict[str, Any] = {"success": False, "not_in_library": True}

# Papers every answering mirror said it does not have, with when: a later
# download of the same paper within the hour (a short list's second round)
# does not ask Sci-Hub again, so the browser slot goes to the publisher's site.
_ABSENT_AT: dict[str, float] = {}
_ABSENT_TTL = 3600.0


def recently_absent(doi: str) -> bool:
    return time.time() - _ABSENT_AT.get((doi or "").strip().lower(), 0.0) < _ABSENT_TTL


# Publication years the caller knows (an app job has them), by DOI.
_YEARS: dict[str, int] = {}
_DOI_YEAR = re.compile(r"[./](20[0-9]{2})[./]")  # 10.1016/j.ceramint.2026.06.274, 10.26599/jac.2025.9221068


def note_years(years: dict[str, Any]) -> None:
    for doi, year in years.items():
        try:
            _YEARS[(doi or "").strip().lower()] = int(str(year)[:4])
        except (TypeError, ValueError):
            pass


def publication_year(doi: str) -> int | None:
    """The year noted by the caller, else one written in the DOI, else None."""
    key = (doi or "").strip().lower()
    if key in _YEARS:
        return _YEARS[key]
    m = _DOI_YEAR.search(key.split("/", 1)[-1])
    return int(m.group(1)) if m else None


def too_new(doi: str, config: dict[str, Any]) -> bool:
    """Published in or after scihub_skip_from_year: Sci-Hub has almost none of
    those (2026-10-17: 0 of 19 papers from 2024-2026), so it is not asked."""
    try:
        start = int(config.get("scihub_skip_from_year") or 0)
    except (TypeError, ValueError):
        return False
    year = publication_year(doi) if start else None
    return bool(year and year >= start)


def _http_altcha_download(landing_url: str, domain: str, doi: str, output_path: Path,
                          config: dict[str, Any]) -> dict[str, Any] | None:
    """Open the mirror page over HTTP, solve an ALTCHA gate if any, fetch the PDF.

    Returns the download, ABSENT (gate solved, no PDF on the page), or None
    (nothing learned: unreachable, a gate that needs a browser, ...).
    """
    from ..network import CHROME_UA
    from . import altcha

    session = requests.Session()
    try:
        session.trust_env = False
        session.headers.update({"User-Agent": CHROME_UA,
                                "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
        session.proxies = proxy_dict(select_proxy_for_url(landing_url, config)) or {}
        timeout = (10, 25)
        try:
            resp = session.get(landing_url, timeout=timeout)
        except Exception as exc:
            log.info(f"   [altcha-http] {domain}: {type(exc).__name__}")
            return None
        if resp.status_code != 200:
            return None
        html = resp.text
        gated = altcha.is_altcha_page(html)
        if gated:
            # The article page behind the gate still embeds an ALTCHA widget (for
            # its own buttons), so judge success by the PDF link, not by "altcha".
            html = altcha.pass_gate(session, html, landing_url, timeout) or ""
            if not html:
                return None
        elif _classify_mirror_page(html) == "turnstile":
            return None  # needs a real browser: leave it to the browser-first path
        pdf_url = extract_pdf_url_from_html(html, landing_url)
        if not pdf_url:
            return ABSENT if gated else None
        log.info(f"   [altcha-http] {domain}: PDF {pdf_url[:80]}")
        from ..download import progress as progress_reporter
        progress_reporter.item_stage(doi, "Sci-Hub 有下载链接，正在核对")
        result = download_pdf_from_scihub(pdf_url, output_path, config, f"Sci-Hub({domain})",
                                          cookies=session.cookies, referer=landing_url)
        if result:
            result["doi"] = doi
            result["identifier"] = doi
        return result
    finally:
        close_fn = getattr(session, "close", None)
        if callable(close_fn):
            close_fn()


def try_scihub_domain(
    doi: str,
    domain: str,
    output_path: Path,
    config: dict[str, Any],
    use_tor: bool = False,
    fail_notes: list[str] | None = None,
) -> dict[str, Any] | None:
    landing_url = f"{domain.rstrip('/')}/{urllib.parse.quote(doi, safe='/')}"

    # Plain HTTP first: an ALTCHA gate is a proof-of-work that Python solves in
    # seconds, so mirrors behind it (sci-hub.ru) need no browser window at all.
    # Only gates that need a real browser (Cloudflare Turnstile) fall through.
    if config.get("scihub_http_altcha", True) and not use_tor:
        result = _http_altcha_download(landing_url, domain, doi, output_path, config)
        if result is ABSENT:
            log.info(f"   [altcha-http] {domain}: gate solved, the paper is not in this mirror")
            if fail_notes is not None:
                fail_notes.append(f"not_in_library(after altcha)@{domain}")
            return None
        if result:
            return result

    # Browser-first: bypass Cloudflare/CAPTCHA before HTTP attempt.
    # scihub_browser_first=false forces the pure-HTTP path — when the PDF
    # CDN challenges headless browsers but serves plain requests (observed
    # in the field, 2026-09: sci.bban.top), HTTP is the working lane.
    if (config.get("scihub_browser_first", True)
            and _is_browser_available(config)):
        result = _browser_first_download(landing_url, doi, output_path, config,
                                         fail_notes=fail_notes)
        if result:
            return result

    # Sci-Hub pages and the PDF CDN are slow through proxies; racing-grade
    # timeouts (users run connect=3/read=7 for source racing) starve this
    # lane — a 3s read timeout kills every attempt before the page lands.
    # Floor the timeouts for this lane only; other sources keep their pace.
    config = {
        **config,
        "connect_timeout": max(int(config.get("connect_timeout", 3)), 10),
        "read_timeout": max(int(config.get("read_timeout", 7)), 25),
    }

    try:
        resp = fetch(landing_url, config, stream=True, use_tor=use_tor)

        # Fallback to browser on Cloudflare/403/CAPTCHA
        if resp.status_code in (403, 503) or _is_cloudflare_block(resp):
            _mark_browser_required(domain, config)
            resp = _try_browser(landing_url, config, resp) if _is_browser_available(config) else None
            if resp is None:
                if fail_notes is not None:
                    fail_notes.append("challenge(browser bypass failed)")
                return None

        if resp.status_code >= 400:
            if fail_notes is not None:
                fail_notes.append(f"http_{resp.status_code}")
            return None

        first = next(resp.iter_content(chunk_size=8192), b"")
        # Check for CAPTCHA in first chunk
        if resp.status_code == 200 and first:
            content_sample = first[:5000].decode('utf-8', errors='ignore').lower()
            if 'captcha' in content_sample or 'recaptcha' in content_sample:
                log.info(f"   CAPTCHA detected, trying browser...")
                # Use browser to bypass CAPTCHA
                browser_resp = _try_browser(landing_url, config, resp) if _is_browser_available(config) else None
                if browser_resp is None:
                    log.warning(f"   browser bypass failed — is CloakBrowser installed? Run: pip install cloakbrowser")
                    if fail_notes is not None:
                        fail_notes.append("challenge(captcha bypass failed)")
                    return None
                # Get new content from browser response
                resp = browser_resp
                first = resp.content[:8192] if resp.content else b""
                log.info(f"   browser bypassed CAPTCHA, content size: {len(first)}")

        if _response_looks_pdf(resp, first):
            output_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = output_path.with_suffix(output_path.suffix + ".part")
            try:
                with tmp_path.open("wb") as fh:
                    fh.write(first)
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            fh.write(chunk)
                tmp_path.replace(output_path)
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
            if is_pdf_file(output_path):
                return success(doi, output_path, f"Sci-Hub({domain})")

        # Collect full HTML content (browser responses have _content, direct responses need raw.read)
        if resp._content:
            html = first + resp._content
        else:
            try:
                html = first + resp.raw.read(512_000, decode_content=True)
            except Exception:
                html = first
        pdf_url = extract_pdf_url_from_html(html.decode("utf-8", errors="ignore"), resp.url)
        if not pdf_url:
            if fail_notes is not None:
                fail_notes.append("not_in_library(no pdf url)")
            return None
        result = download_pdf_from_scihub(pdf_url, output_path, config, f"Sci-Hub({domain})",
                                          use_tor=use_tor, cookies=resp.cookies, referer=landing_url)
        if result:
            result["doi"] = doi
            result["identifier"] = doi
        elif fail_notes is not None:
            fail_notes.append("not_in_library(pdf download failed)")
        return result
    except Exception as e:
        log.warning("   [scihub] %s HTTP lane failed: %r", domain, e, exc_info=True)
        if fail_notes is not None:
            fail_notes.append(f"network({type(e).__name__})")
        if isinstance(e, (requests.Timeout, requests.ConnectionError)):
            # A mirror that does not answer (2026-10-17: sci-hub.mksa.top now
            # redirects to a host that times out) costs every paper 15-30 s:
            # mark it unreachable, so the next 10 minutes skip it.
            try:
                from .scihub_domains import record_result as _db_result, update_probe
                _db_result(domain, False, config)
                update_probe(domain, False, 0.0, config)
            except Exception:
                pass
        return None


def _try_browser(
    url: str,
    config: dict[str, Any],
    original_resp: requests.Response,
) -> requests.Response | None:
    """Try CloakBrowser to bypass Cloudflare. Returns Response or None."""
    if not _is_browser_available(config):
        return None
    # solve_url lives in browser_engine; the old import path (the FlareSolverr
    # client module, removed 2026-10-19) broke the challenge bypass with ImportError.
    from ..browser.engine import solve_url
    result = solve_url(url, config)
    if not result:
        return None
    solution = result.get("solution", {})
    status = solution.get("status", 0)
    if status >= 400:
        return None
    # Build a Response from browser solution
    resp = requests.Response()
    resp.status_code = status
    html_content = solution.get("response", "")
    resp._content = html_content.encode("utf-8") if isinstance(html_content, str) else html_content
    resp.url = solution.get("url", url)
    cookies = solution.get("cookies", [])
    if isinstance(cookies, list):
        for c in cookies:
            if "name" in c and "value" in c:
                resp.cookies.set(c["name"], c["value"])
    # Mock raw attribute so downstream code can read content
    class _RawMock:
        def read(self, size=0, decode_content=False):
            return resp._content[size:] if size else resp._content
    resp.raw = _RawMock()
    return resp


def _await_slow_pdfs(pending: dict[Any, tuple[str, Path]],
                     config: dict[str, Any]) -> tuple[Any, dict[str, Any]] | None:
    """Wait for backup lanes whose PDF is already streaming but missed the race.

    Only lanes with a growing ``.part`` file are worth waiting for: a lane that
    has not started writing is not about to deliver a PDF. Each waits at most
    ``scihub_slow_pdf_seconds`` in total and is dropped after
    ``scihub_slow_pdf_idle_seconds`` without new bytes.
    """
    total = float(config.get("scihub_slow_pdf_seconds", 90) or 0)
    if total <= 0 or not pending:
        return None
    idle = float(config.get("scihub_slow_pdf_idle_seconds", 30) or 30)
    deadline = time.monotonic() + total
    last_size: dict[Any, int] = {}
    grew_at: dict[Any, float] = {}
    while pending:
        now = time.monotonic()
        for future in list(pending):
            if future.done():
                pending.pop(future)
                try:
                    result = future.result()
                except Exception:
                    result = None
                if result and result.get("success"):
                    return future, result
                continue
            src = pending[future][1]
            part = src.with_suffix(src.suffix + ".part")
            try:
                size = part.stat().st_size
            except OSError:
                size = 0
            if size > last_size.get(future, 0):
                last_size[future] = size
                grew_at[future] = now
            elif future not in grew_at or now - grew_at[future] > idle:
                pending.pop(future)  # never started writing, or it stalled
        if not pending or time.monotonic() >= deadline:
            break
        time.sleep(0.5)
    return None


def download_pdf_from_scihub(
    url: str,
    output_path: Path,
    config: dict[str, Any],
    source: str,
    use_tor: bool = False,
    cookies: Any = None,
    referer: str = "",
) -> dict[str, Any] | None:
    from ..download.pdf import download_pdf
    return download_pdf(url, output_path, config, source, require_pdf_like_url=False,
                        use_tor=use_tor, cookies=cookies, referer=referer, browser_ua=True)


def _race_browser_domains(
    domains: list[str],
    doi: str,
    output_path: Path,
    config: dict[str, Any],
    max_workers: int = 3,
) -> dict[str, Any] | None:
    """Race multiple Sci-Hub domains using multiple tabs in ONE browser.

    Instead of spawning N threads each with their own browser (heavy),
    this opens N tabs in a single browser context and polls them in
    round-robin. The browser's internal network stack handles all tabs
    concurrently, so we get real parallelism without multiple processes.

    Each tab writes to its own temp output file to avoid conflicts.
    The winning file is renamed to output_path; loser tabs and temp
    files are cleaned up.
    """
    from ..browser.engine import _get_shared_browser, is_available as _browser_available

    if not _browser_available(config):
        return None

    try:
        browser, context = _get_shared_browser(config)
    except Exception as e:
        log.info(f"   Sci-Hub: cannot get browser: {e}")
        return None

    log.info(f"   Sci-Hub: racing {len(domains)} browser domains via tabs (1 browser)...")

    # Phase 1: Fire all navigations — open a tab per domain, trigger navigation
    # without blocking (use JS location assignment, returns immediately)
    tabs: list[tuple[str, Any, Path]] = []  # (domain, page, temp_output)
    for domain in domains:
        landing_url = f"{domain.rstrip('/')}/{urllib.parse.quote(doi, safe='/')}"
        safe_suffix = domain.split("//")[-1].replace(".", "_").replace("/", "_")[:25]
        temp_output = output_path.parent / f"{output_path.stem}_browser_{safe_suffix}.pdf"
        try:
            page = context.new_page()
            # Fire-and-forget via JS — navigate without blocking so all tabs load concurrently
            page.evaluate(f"window.location.href = '{landing_url}'")
            tabs.append((domain, page, temp_output))
        except Exception as e:
            log.info(f"   Sci-Hub: tab open failed for {domain}: {e}")
            try:
                page.close()
            except Exception:
                pass

    if not tabs:
        return None

    # Wait a moment for all navigations to start, then poll for DOM readiness
    time.sleep(1.5)

    # Phase 2: Poll tabs in round-robin — wait for DOM, then extract PDF URL
    deadline = time.time() + 30
    winner: tuple[dict[str, Any], Path] | None = None

    while time.time() < deadline and winner is None:
        for domain, page, temp_output in tabs:
            try:
                # Wait for this tab's DOM to be ready (short timeout per check)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=3000)
                except Exception:
                    pass  # Not ready yet, try next tab

                html = page.content()
                if len(html) < 5000:
                    continue

                lower = html.lower()
                # Skip if still on Cloudflare challenge or article not found
                if any(sig in lower for sig in ["checking your browser", "just a moment"]):
                    continue
                if any(sig in lower for sig in ["article not found", "статья не найдена"]):
                    log.info(f"   Sci-Hub: {domain} — article not found")
                    continue

                # Try to extract PDF URL
                pdf_url = extract_pdf_url_from_html(html, page.url)
                if pdf_url:
                    log.info(f"   Sci-Hub: {domain} found PDF, downloading...")
                    from ..browser.engine import download_pdf_via_browser
                    if download_pdf_via_browser(pdf_url, temp_output, config):
                        # Verify PDF file — retry with backoff (browser may still flush)
                        for _retry in range(10):
                            if temp_output.exists() and temp_output.stat().st_size > 5000:
                                if is_pdf_file(temp_output):
                                    result = success(doi, temp_output, f"Sci-Hub(tab:{domain.split('//')[-1][:15]})")
                                    winner = (result, temp_output)
                                    break
                            time.sleep(0.3)
                        if winner is not None:
                            break
                        else:
                            log.info(f"   Sci-Hub: {domain} download finished but PDF check failed")
            except Exception:
                continue
        if winner is None:
            time.sleep(0.3)

    # Phase 3: Cleanup — close all tabs, remove loser temp files
    for domain, page, temp_output in tabs:
        try:
            page.close()
        except Exception:
            pass
        if winner is None or temp_output != winner[1]:
            if temp_output.exists():
                try:
                    temp_output.unlink(missing_ok=True)
                except OSError:
                    pass

    if winner is not None:
        result, temp_output = winner
        if temp_output != output_path and temp_output.exists():
            output_path.parent.mkdir(parents=True, exist_ok=True)
            if output_path.exists():
                output_path.unlink()
            temp_output.rename(output_path)
            result["file"] = str(output_path)
        return result

    log.info("   Sci-Hub: no tab found a PDF")
    return None


def try_scihub(doi: str, output_path: Path, config: dict[str, Any], use_tor: bool = False) -> dict[str, Any] | None:
    # All browser-backed attempts below run on the persistent worker pool
    # (_race_pool): pool threads live for the whole process, so each worker's
    # thread-local browser is created once and reused across papers — no
    # per-paper window flashing. Do NOT shut browsers down here; cleanup is
    # _shutdown_scihub_pool (atexit) plus browser_engine's process-exit reaper.
    if too_new(doi, config):
        log.info(f"   Sci-Hub: skipped, published {publication_year(doi)} (scihub_skip_from_year)")
        return None
    try:
        return _try_scihub_impl(doi, output_path, config, use_tor)
    except Exception as e:
        log.info(f"   Sci-Hub: unexpected error: {type(e).__name__}: {e}")
        # Check if a PDF was written to disk despite the exception
        if output_path.exists():
            from ..download.pdf import is_pdf_file as _is_pdf
            if _is_pdf(output_path):
                log.info(f"   Sci-Hub: recovered PDF after {type(e).__name__}")
                return {"success": True, "identifier": doi, "doi": doi,
                        "file": str(output_path), "source": "Sci-Hub(recovered)"}
        return None


def _try_scihub_impl(doi: str, output_path: Path, config: dict[str, Any], use_tor: bool = False) -> dict[str, Any] | None:
    log.info(f"   try_scihub called for {doi}")
    if not config.get("scihub_enabled", False):
        log.info(f"   Sci-Hub disabled")
        return None

    # Browser-first pass: race configured domains via browser in parallel.
    # Opt-in (default off) — opening CloakBrowser for every Sci-Hub attempt
    # is slow and can leave orphan Chromium processes (issue #19). The HTTP
    # path below still works; browser is only tried when explicitly enabled
    # or as a Cloudflare/ALTCHA challenge fallback.
    if config.get("scihub_browser_first_enabled", False) and _is_browser_available(config):
        configured_domains = config.get("scihub_domains") or DEFAULT_SCIHUB_DOMAINS
        browser_domains = [d for d in configured_domains[:5] if not _wall_guard(d, config)]
        if not browser_domains:
            browser_domains = [d for d in configured_domains[:5]]  # all cooling down — try anyway, paced
        max_workers = min(config.get("scihub_browser_workers", 3), len(browser_domains))

        pool = _race_pool(config)
        if max_workers <= 1 or len(browser_domains) == 1:
            # Single worker or single domain: sequential attempts on the pool
            # (browser lives on the pool worker, not the caller's thread).
            for domain in browser_domains:
                landing_url = f"{domain.rstrip('/')}/{urllib.parse.quote(doi, safe='/')}"
                result = _submit(
                    pool, _browser_first_download, landing_url, doi, output_path, config
                ).result()
                if result:
                    return result
        else:
            result = _submit(
                pool, _race_browser_domains, browser_domains, doi, output_path, config, max_workers
            ).result()
            if result:
                return result

    all_domains = config.get("scihub_domains") or DEFAULT_SCIHUB_DOMAINS
    fastest = scihub_speed.preferred_mirror()
    if fastest and fastest in all_domains and not _wall_guard(fastest, config):
        # The batch's speed test has just reached this mirror end to end: start
        # with it, and refresh the reachability stats in the background
        # (2026-10-19: the probe held the first paper 15 s after a 5 s speed test).
        _probe_in_background(config)
    else:
        _probe_scihub_domains(config)
    stats = load_stats(config)

    # Track failure reason for better diagnostic messages
    _failure_reason = "all domains unreachable"
    _any_reachable = False
    _any_browser_tried = False
    fail_notes: list[str] = []

    now = time.time()
    cooldown_domains = []
    for d in all_domains:
        if _wall_guard(d, config):
            continue  # persistent verification wall — pacing cooldown
        d_stats = stats.get(d, {})
        last_fail = d_stats.get("last_fail_time", 0)
        fail_streak = d_stats.get("fail_streak", 0)
        reachable = d_stats.get("reachable")
        # Skip domains with many consecutive failures
        if fail_streak >= 10 and (now - last_fail) < 300:
            continue
        # Skip domains that are unreachable (from recent probe)
        if reachable is False and (now - last_fail) < 600:
            continue
        cooldown_domains.append(d)

    if not cooldown_domains:
        for d in all_domains:
            stats[d] = {"success": 0, "fail": 0, "last_fail_time": 0, "fail_streak": 0}
        cooldown_domains = all_domains

    def _domain_score(d: str) -> float:
        s = stats.get(d, {})
        successes = s.get("success", 0)
        failures = s.get("fail", 0)
        reachable = s.get("reachable")
        total = successes + failures
        # Unreachable domains get lowest score
        if reachable is False:
            return -99999
        if total == 0:
            return 0.5
        success_rate = successes / total
        avg_latency = s.get("avg_latency_ms", 5000)
        score = success_rate * 1000 - avg_latency / 1000
        # Boost browser-accessible domains (bypasses Cloudflare)
        if _is_browser_available(config) and _is_browser_domain(d):
            score += 5000
        return score

    cooldown_domains.sort(key=_domain_score, reverse=True)
    domains = cooldown_domains[:3]
    # The batch's speed test picked a mirror: ask it first (the others follow).
    fastest = scihub_speed.preferred_mirror()
    if fastest and fastest in all_domains and not _wall_guard(fastest, config):
        domains = [fastest] + [d for d in domains if d != fastest][:2]
    log.info(f"   Sci-Hub domains to try: {domains}")

    if len(domains) == 1:
        try:
            result = try_scihub_domain(doi, domains[0], output_path, config, use_tor=use_tor,
                                       fail_notes=fail_notes)
            if result:
                record_result(domains[0], True, config)
                return result
            if not _said_absent(domains[0], fail_notes):
                record_result(domains[0], False, config)
        except Exception:
            record_result(domains[0], False, config)
        log.info(f"   Sci-Hub: only domain {domains[0]} failed")
        return None

    # Try best domain first with short timeout
    best_domain = domains[0]
    best_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", best_domain.split("//")[-1])
    best_output = output_path.parent / f"{output_path.stem}_scihub_{best_tag}.pdf"
    log.info(f"   Sci-Hub: trying {best_domain} first...")
    try:
        result = _submit(
            _race_pool(config), try_scihub_domain, doi, best_domain, best_output, config, use_tor, fail_notes
        ).result()
        if result and result.get("success"):
            final_path = Path(result.get("file", ""))
            if final_path != output_path and final_path.exists():
                output_path.parent.mkdir(parents=True, exist_ok=True)
                if output_path.exists():
                    output_path.unlink()
                final_path.rename(output_path)
                result["file"] = str(output_path)
            log.info(f"   Sci-Hub: OK {best_domain}")
            record_result(best_domain, True, config)
            scihub_speed.note_result(best_domain, True)
            return result
        scihub_speed.note_result(best_domain, False, absent=_said_absent(best_domain, fail_notes))
        if not _said_absent(best_domain, fail_notes):
            record_result(best_domain, False, config)
    except Exception:
        record_result(best_domain, False, config)

    # Best domain failed - race remaining domains
    remaining = domains[1:]
    if not remaining:
        return None

    log.info(f"   Sci-Hub: racing {len(remaining)} backup domains...")
    # Persistent pool — workers (and their browsers) are NOT torn down here.
    # Losers that outlive the 45 s collection window keep streaming in the
    # background and are simply ignored. Each lane deletes its own temp file
    # once the race is over: cleanup here only sees the files that exist by
    # then, and a loser writing its PDF afterwards used to leave
    # "<doi>_Sci-Hub_scihub_<mirror>.pdf" behind (2026-11-03).
    pool = _race_pool(config)
    race_over = threading.Event()

    def _adopt(domain: str, result: dict[str, Any]) -> dict[str, Any]:
        final_path = Path(result.get("file", ""))
        if final_path != output_path and final_path.exists():
            output_path.parent.mkdir(parents=True, exist_ok=True)
            if output_path.exists():
                output_path.unlink()
            final_path.rename(output_path)
            result["file"] = str(output_path)
        for _, other_path in futures.values():
            if other_path != output_path and other_path.exists():
                try:
                    other_path.unlink(missing_ok=True)
                except OSError:
                    pass
        record_result(domain, True, config)
        log.info(f"   Sci-Hub: OK {domain}")
        race_over.set()
        return result

    futures = {}
    for domain in remaining:
        dom_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", domain.split("//")[-1])
        src_output = output_path.parent / f"{output_path.stem}_scihub_{dom_tag}.pdf"
        futures[_submit(pool, _lane_that_cleans_up, try_scihub_domain, doi, domain, src_output,
                        config, use_tor, fail_notes, race_over)] = (domain, src_output)
    backup_timeout = float(config.get("scihub_backup_race_seconds", 45) or 45)
    try:
        # 10 s ended the race while the backups were still streaming PDFs they
        # had already found (sci.bban.top serves at a few hundred KB/s here).
        for future in as_completed(futures, timeout=backup_timeout):
            domain, src_output = futures[future]
            try:
                result = future.result(timeout=1)
            except Exception:
                result = None
            if result and result.get("success"):
                return _adopt(domain, result)
            else:
                if not _said_absent(domain, fail_notes):
                    record_result(domain, False, config)
                if src_output.exists():
                    try:
                        src_output.unlink(missing_ok=True)
                    except OSError:
                        pass
    except TimeoutError:
        log.info("   Sci-Hub: backup domains timed out")
    # A mirror that found the PDF but streams it slowly loses the 45 s race
    # while its file is still growing on disk (sci.bban.top serves at a few
    # hundred KB/s). Give those lanes a longer leash instead of calling the
    # download a failure and fetching the paper again later.
    pending = {f: v for f, v in futures.items() if not f.done()}
    slow = _await_slow_pdfs(pending, config)
    if slow is not None:
        return _adopt(futures[slow[0]][0], slow[1])
    for _, src_output in futures.values():
        if src_output.exists():
            try:
                src_output.unlink(missing_ok=True)
            except OSError:
                pass
    # Whatever still runs now deletes its own copy when it ends.
    race_over.set()

    # Every mirror that answered said the paper is not there: Tor would ask the
    # same library again, only slower.
    absent = bool(fail_notes) and all(n.startswith("not_in_library") for n in fail_notes)
    if absent:
        log.warning(f"   Sci-Hub: {doi} is not in the Sci-Hub library (every mirror that answered said so)")
        _ABSENT_AT[(doi or "").strip().lower()] = time.time()
        return None
    # All clearnet domains failed — auto-retry with Tor + .onion (only if config allows)
    if not use_tor and config.get("use_tor_for_scihub", True):
        log.info("   Sci-Hub: all clearnet domains failed, retrying via Tor...")
        return try_scihub(doi, output_path, config, use_tor=True)

    if fail_notes:
        from collections import Counter
        summary = ", ".join(f"{k}×{v}" for k, v in Counter(fail_notes).most_common())
        log.warning(f"   Sci-Hub: all domains failed for {doi} ({summary})")
    else:
        log.warning(f"   Sci-Hub: all domains failed for {doi}. Check: 1) network connectivity 2) Tor status (litloop tor_start)")
    return None
