"""CLI entrypoint for LitLoop server."""

from __future__ import annotations

import json
import sys
from enum import Enum
from pathlib import Path
from typing import Annotated, Any

import typer

app = typer.Typer(help="LitLoop server")


class ServerMode(str, Enum):
    STDIO = "stdio"
    HTTP = "streamable_http"
    WEB = "web"


def _default_output_dir(output: str) -> str:
    """CLI downloads land where MCP downloads do (config output_dir), not in the cwd."""
    if output:
        return output
    from ..config import load_config
    return str(Path(load_config().get("output_dir") or ".").expanduser())

def _version_callback(value: bool) -> None:
    if value:
        from .. import __version__

        typer.echo(f"litloop {__version__}")
        raise typer.Exit()


@app.callback()
def _options(
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True,
        help="Show the version and exit.",
    ),
) -> None:
    """Search, screen, download and file papers."""


@app.command("run")
def run_server(
    mode: ServerMode = typer.Option(ServerMode.STDIO, help="Transport mode"),
    host: str = typer.Option("127.0.0.1", help="HTTP host (default localhost; bind 0.0.0.0 only behind auth)"),
    port: int = typer.Option(8000, help="HTTP port"),
) -> None:
    """Start the LitLoop server."""
    from ..deps import print_status
    from ..log import get_logger
    log = get_logger()

    # Check dependencies before starting
    print_status()

    from ..server import mcp_app

    if mode == ServerMode.STDIO:
        log.info("Starting in stdio mode")
        mcp_app.run(transport="stdio")
    elif mode == ServerMode.WEB:
        try:
            import uvicorn
            from .web import app as web_app
        except ModuleNotFoundError as e:
            typer.echo(f"  Missing dependency: {e.name}. Install with: pip install 'litloop[web]'")
            raise typer.Exit(1)
        log.info(f"Starting web UI on http://{host}:{port}")
        uvicorn.run(web_app, host=host, port=port)
    else:
        import uvicorn
        log.info(f"Starting HTTP server on {host}:{port}")
        asgi_app = mcp_app.streamable_http_app()
        uvicorn.run(asgi_app, host=host, port=port)


@app.command("check")
def check_deps() -> None:
    """Check dependency status."""
    from ..deps import print_status
    print_status()


@app.command("diagnose")
def diagnose(
    out: str = typer.Option("", "--out", "-o", help="Where to write the zip (default: ~/.litloop/exports/)"),
) -> None:
    """Write a diagnostic bundle: version, system, settings (keys masked), recent log."""
    from ..diagnostics import write_bundle
    path = write_bundle(Path(out) if out else None)
    print(f"  {path}")
    print("  设置里的密钥已经打码；包里没有 PDF、没有 Zotero 数据。")


@app.command("web")
def web_server(
    # It downloads with the user's school session and has no login: never on
    # every interface by default (2026-10-23 review).
    host: str = typer.Option("127.0.0.1", help="Web server host (default localhost; bind 0.0.0.0 only behind auth)"),
    port: int = typer.Option(8080, help="Web server port"),
) -> None:
    """Start the LitLoop web UI for browser-based paper downloading."""
    try:
        import uvicorn
        from .web import app as web_app
    except ModuleNotFoundError as e:
        typer.echo(f"  Missing dependency: {e.name}. Install with: pip install 'litloop[web]'")
        raise typer.Exit(1)
    print(f"  Starting LitLoop Web UI on http://{host}:{port}")
    print(f"  Open http://localhost:{port} in your browser")
    uvicorn.run(web_app, host=host, port=port)


@app.command("login")
def login(
    login_type: str = typer.Option("cookies", help="Login type: cookies, webvpn, carsi, ezproxy, custom"),
    url: str = typer.Option("", help="URL to open (for cookies/custom type)"),
) -> None:
    """Log in to your institution via stealth browser. Cookies are saved for all future downloads."""
    from ..config import load_config
    config = load_config()

    if login_type == "cookies":
        from ..browser.cookies import extract_via_browser
        target_url = url or "https://www.sciencedirect.com/"
        result = extract_via_browser(config, url=target_url)
        if result["success"]:
            print(f"  {result['message']}")
        else:
            print(f"  {result.get('message') or result.get('error', 'Failed')}")
            raise typer.Exit(1)
    elif login_type == "webvpn":
        from ..browser.login import webvpn_login
        success = webvpn_login(config)
        raise typer.Exit(0 if success else 1)
    elif login_type == "ezproxy":
        from ..browser.login import ezproxy_login
        success = ezproxy_login(config)
        raise typer.Exit(0 if success else 1)
    elif login_type == "custom":
        if not url:
            print("  Error: --url is required for login_type=custom")
            raise typer.Exit(1)
        from ..browser.login import open_login_browser
        from ..config import DATA_DIR
        cookie_file = Path(config.get("cache_dir", str(DATA_DIR / "cache"))) / "custom_cookies.json"
        success = open_login_browser(url, config, cookie_file=cookie_file)
        raise typer.Exit(0 if success else 1)
    else:
        print(f"  Unknown login type: {login_type}")
        raise typer.Exit(1)


@app.command("get")
def get_paper(
    identifier: str = typer.Argument(help="DOI or arXiv ID"),
    output: str = typer.Option("", help="Output directory (default: output_dir in config, ~/.litloop/papers)"),
    no_bibtex: bool = typer.Option(False, help="Skip BibTeX citation"),
    strategy: str = typer.Option("", help="Override download strategy: fastest, grey_only(all 3 grey sources), scihub_only(Sci-Hub only), scihub_first, oa_first, legal_only"),
    si: bool = typer.Option(False, "--si", help="Also fetch Supplementary Information attachments"),
    md: bool = typer.Option(False, "--md", help="Also export the PDF as agent-ready markdown"),
) -> None:
    """Download a paper with zero configuration. Just give a DOI."""
    output = _default_output_dir(output)
    from ..sources import download
    from ..config import load_config, update_config

    result = download(
        identifier, output,
        scihub_enabled=None, use_tor=True, use_vpnsci=True,  # None: follow scihub_enabled in the config
        bibtex=not no_bibtex,
        strategy=strategy if strategy else None,
    )
    if result.get("success"):
        print(f"  OK: {result.get('file', '')}")
        print(f"  Source: {result.get('source', '?')}")
        if md:
            from ..download.markdown import pdf_to_markdown

            md_path = pdf_to_markdown(result["file"])
            print(f"  Markdown: {md_path}")
        if si:
            from ..publishers.supplementary import fetch_supplementary

            out_dir = str(Path(result.get("file", output)).parent) if result.get("file") else output
            si_files = fetch_supplementary(identifier, out_dir, load_config())
            print(f"  SI files: {len(si_files)}")
            for f in si_files:
                print(f"    {f}")
    else:
        reason = (result.get("reason") or result.get("error")
                  or result.get("error_type") or "unknown")
        print(f"  FAILED: {reason}")
        source_failures = result.get("source_failures") or []
        if source_failures:
            print(f"  渠道明细 ({len(source_failures)} 个渠道失败，部分可能只是临时不可用):")
            for f in source_failures:
                note = f" — {f['reason']}" if f.get("reason") else ""
                print(f"    {f.get('source', '?')}: {f.get('error_type') or 'failed'}{note}")
        hint = result.get('agent_hint', '')
        if hint:
            print(f"  Hint: {hint}")
        else:
            print(f"  Hint: 运行 litloop login 配置机构代理，或检查网络连接")


@app.command("browser-status")
def browser_status() -> None:
    """Check browser backend availability and which browser kernel is in effect."""
    from ..config import load_config
    from ..browser.engine import is_available
    from ..browser.backend import browser_info
    import importlib.metadata as _md

    config = load_config()
    available = is_available(config)
    print(f"  Browser backend: {'available' if available else 'not installed'}")
    if not available:
        return
    info = browser_info(config)
    print(f"  backend: {info.get('backend', '?')}")
    for pkg in ("patchright", "cloakbrowser"):
        try:
            print(f"  {pkg} package: {_md.version(pkg)}")
        except Exception:
            pass
    if info.get("binary"):
        print(f"  browser kernel: {info['binary']} (version {info.get('version') or '?'})")
    else:
        print(f"  browser kernel: {info.get('binary') or '?'}")


@app.command("browser-doctor")
def browser_doctor_cmd() -> None:
    """Report reusable shared browser runtime options without installing anything."""
    import json as _json

    from ..browser.runtime import doctor

    print(_json.dumps(doctor(), ensure_ascii=False))


@app.command("import-cookies")
def import_cookies_cmd(cookie_file: str = typer.Argument(help="Netscape-format cookie file path")) -> None:
    """Import Netscape cookies into browser context."""
    from ..config import load_config
    from ..browser.engine import import_cookies, is_available

    config = load_config()
    if not is_available(config):
        print("Error: CloakBrowser not available")
        raise typer.Exit(1)
    try:
        count = import_cookies(cookie_file, config)
        print(f"Imported {count} cookies from {cookie_file}")
    except Exception as exc:
        print(f"Error: {exc}")
        raise typer.Exit(1)


@app.command("coverage")
def coverage_report(
    input_file: str = typer.Argument(help="File with one DOI per line"),
    json_output: str = typer.Option("", help="Save JSON coverage report to file"),
    no_browser: bool = typer.Option(False, help="Disable browser-based sources"),
) -> None:
    """Dry-run coverage audit: test DOI routing without downloading PDFs.

    Reports which sources would be attempted for each DOI and how
    publishers map to source tiers.
    """
    from pathlib import Path
    from ..config import load_config
    from ..sources.publishers import get_publisher, get_publisher_fast_sources, DOI_PREFIX_TO_PUBLISHER

    config = load_config()
    if no_browser:
        config["browser_headless"] = True
        config["vpnsci_enabled"] = False
        config["carsi_enabled"] = False

    dois = [line.strip() for line in Path(input_file).read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]

    by_publisher: dict[str, dict[str, int]] = {}
    items: list[dict] = []

    for doi in dois:
        publisher = get_publisher(doi) or "Unknown"
        sources = get_publisher_fast_sources(doi)
        source_names = [name for _, name in sources]

        tier_info = {"doi": doi, "publisher": publisher, "sources": source_names}

        if not publisher:
            tier_info["status"] = "not_routed"
            tier_info["action"] = f"No publisher mapping for DOI prefix. Add to DOI_PREFIX_TO_PUBLISHER."
        elif not sources:
            tier_info["status"] = "no_sources"
            tier_info["action"] = f"Publisher '{publisher}' has no registered sources."
        else:
            tier_info["status"] = "routed"

        items.append(tier_info)

        if publisher not in by_publisher:
            by_publisher[publisher] = {"count": 0, "routed": 0, "not_routed": 0}
        by_publisher[publisher]["count"] += 1
        if tier_info["status"] == "routed":
            by_publisher[publisher]["routed"] += 1
        else:
            by_publisher[publisher]["not_routed"] += 1

    report = {
        "total": len(dois),
        "by_publisher": by_publisher,
        "items": items,
    }

    # Print summary
    print(f"\n  Coverage Report: {len(dois)} DOIs")
    print(f"  {'='*50}")
    for pub, stats in sorted(by_publisher.items(), key=lambda x: -x[1]["count"]):
        pct = stats["routed"] / stats["count"] * 100 if stats["count"] else 0
        print(f"  {pub:25s}  {stats['count']:3d} DOIs  {stats['routed']:3d} routed  {stats['not_routed']:3d} gaps  ({pct:.0f}%)")

    routed = sum(s["routed"] for s in by_publisher.values())
    not_routed = sum(s["not_routed"] for s in by_publisher.values())
    print(f"  {'='*50}")
    print(f"  {'TOTAL':25s}  {len(dois):3d} DOIs  {routed:3d} routed  {not_routed:3d} gaps  ({routed/len(dois)*100:.0f}%)\n")

    if not_routed > 0:
        print("  Unrouted DOIs (no publisher mapping):")
        for item in items:
            if item["status"] != "routed":
                print(f"    {item['doi']:45s}  {item['action']}")
        print()

    if json_output:
        import json as _json
        Path(json_output).write_text(_json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  JSON report saved to: {json_output}")


# ── Institutional access commands ─────────────────────────────────────────────

@app.command("setup")
def setup_school(
    school: str = typer.Argument("", help="School name to configure"),
    show: bool = typer.Option(False, "--show", help="Show current configuration"),
) -> None:
    """Configure institutional access (WebVPN/EZproxy/CARSI)."""
    from ..config import load_config, save_config

    config = load_config()

    if show:
        print(f"  School:           {config.get('vpnsci_school', '(not set)')}")
        print(f"  WebVPN base URL:  {config.get('vpnsci_base_url', '(not set)')}")
        print(f"  EZproxy URL:      {config.get('ezproxy_login_url', '(not set)')}")
        print(f"  CARSI enabled:    {config.get('carsi_enabled', False)}")
        print(f"  CARSI IdP:        {config.get('carsi_idp_name', '(not set)')}")
        print(f"  Elsevier API key: {'set' if config.get('elsevier_api_key') else '(not set)'}")
        print(f"  Elsevier inst:    {'set' if config.get('elsevier_insttoken') else '(not set)'}")
        print(f"  Proxy:            {config.get('network_proxy', '(not set)')}")
        return

    if not school:
        from ..institutional.schools import list_schools
        schools = list_schools()
        print(f"  Available schools ({len(schools)} total):\n")
        for s in schools[:30]:
            print(f"    {s.name:30s}  [{s.school_type}]  {s.host}")
        if len(schools) > 30:
            print(f"\n  ... and {len(schools) - 30} more. Use: litloop schools <query>")
        return

    from ..institutional.schools import search_schools
    matches = search_schools(school)
    if not matches:
        print(f"  No school matching '{school}' found.")
        print(f"  Run 'litloop setup' to list available schools.")
        raise typer.Exit(1)

    chosen = matches[0]
    config["vpnsci_school"] = chosen.name
    config["vpnsci_base_url"] = chosen.host
    save_config(config)
    print(f"  Configured: {chosen.name}")
    print(f"  Type:       {chosen.school_type}")
    print(f"  Gateway:    {chosen.host}")
    if len(matches) > 1:
        others = ", ".join(m.name for m in matches[1:5])
        print(f"  Other matches: {others}")


@app.command("schools")
def list_schools_cmd(
    query: str = typer.Argument("", help="Search query (name, province, or host)"),
) -> None:
    """List or search available schools/institutions."""
    from ..institutional.schools import list_schools, search_schools

    if query:
        results = search_schools(query)
        if not results:
            print(f"  No schools matching '{query}'.")
            return
        print(f"  Found {len(results)} school(s):\n")
        for s in results:
            print(f"    {s.name:30s}  [{s.school_type}]  {s.host}")
    else:
        schools = list_schools()
        print(f"  Available schools ({len(schools)} total):\n")
        for s in schools:
            print(f"    {s.name:30s}  [{s.school_type}]  {s.host}")


@app.command("fetch")
def fetch_paper_cmd(
    identifier: str = typer.Argument(help="DOI or article URL"),
    output: str = typer.Option("", help="Output directory (default: output_dir in config, ~/.litloop/papers)"),
    format: str = typer.Option("markdown", help="Output format: markdown, json, text"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Skip cache"),
) -> None:
    """Fetch a paper via 7-step institutional cascade.
    
    Cascade: cache → OA → Elsevier API → DOI resolve → CARSI → publisher → browser → gateway.
    """
    output = _default_output_dir(output)
    from ..institutional.config_adapter import ConfigAdapter
    from ..download.fetcher import PaperFetcher

    config = ConfigAdapter.load()
    config._config["output_dir"] = output

    fetcher = PaperFetcher(config)
    result = fetcher.fetch_with_result(identifier, use_cache=not no_cache)

    if format == "json":
        print(result.to_json())
    elif format == "text":
        print(result.to_text())
    else:
        print(result.to_markdown(include_pdf_path=True))

    fetcher.close()


def _atomic_write_json(path: Path, data: Any) -> None:
    """Write JSON atomically (temp file then replace) so a crash mid-write
    never leaves a truncated batch report."""
    tmp = path.with_suffix(str(path.suffix) + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _write_retry_file(output: str, results: list) -> None:
    """Persist failed identifiers as retry.txt so 'batch --retry' can pick them up."""
    try:
        from ..download.pipeline import collect_failures

        failed = collect_failures(results)
        if failed:
            p = Path(output) / "retry.txt"
            p.write_text("\n".join(failed) + "\n", encoding="utf-8")
            print(f"  {len(failed)} failed → retry list: {p}")
    except Exception:
        pass


@app.command("batch")
def batch_fetch_cmd(
    input_file: str = typer.Argument(help="File with one DOI/URL per line, a queue TSV, a csv/xlsx table, APA or BibTeX"),
    output: str = typer.Option("", help="Output directory (default: output_dir in config, ~/.litloop/papers)"),
    format: str = typer.Option("json", help="Output format: json, text"),
    scihub: bool = typer.Option(False, "--scihub", help="Use Sci-Hub racing engine (includes grey sources) instead of institutional cascade"),
    runs_dir: str = typer.Option("", "--runs-dir", help="ScanSci Find run directory: use its download queue as input and its preprint arXiv IDs as fallbacks for failed DOIs"),
    lanes: bool = typer.Option(True, "--lanes/--no-lanes", help="Channel-lane scheduling (default on): pretriage + Elsevier API/OA/MDPI fast lane -> grey racing -> institutional cascade. --no-lanes falls back to per-item racing"),
    retry: str = typer.Option("", "--retry", help="Retry failed identifiers from a previous batch_results.json"),
) -> None:
    """Batch fetch papers. Default: institutional cascade. Use --scihub for grey-source racing."""
    output = _default_output_dir(output)
    import json as _json
    from ..config import load_config as _load_config

    fallbacks: dict[str, list[str]] | None = None
    entries = None
    if retry:
        from ..download.pipeline import collect_failures

        prev = _json.loads(Path(retry).read_text(encoding="utf-8"))
        dois = collect_failures(prev)
        print(f"  Retrying {len(dois)} failed identifiers from {retry}")
    elif runs_dir:
        from ..search.scansci_find import build_download_queue, build_preprint_fallbacks
        run_identifiers = build_download_queue(runs_dir)
        fallbacks = build_preprint_fallbacks(runs_dir) or None
        if not run_identifiers:
            print(f"  No identifiers found in {runs_dir}/download_queue.json")
            return
        dois = run_identifiers
        print(f"  Using ScanSci Find queue from {runs_dir}: {len(dois)} identifiers")
    else:
        from ..download.pipeline import load_job

        entries = load_job(input_file)
        dois = [e.identifier for e in entries if e.identifier and not e.unresolved]
        unresolved = sum(1 for e in entries if e.unresolved)
        if unresolved:
            print(f"  {unresolved} 行无法识别为 DOI/arXiv，已跳过（可用标题检索补全后重试）")
    if not dois:
        print("  No DOIs/URLs found in input file.")
        return

    # Channel-lane scheduling (default; --no-lanes falls back to per-item
    # racing). Grey-oriented strategies (scihub_only/grey_only/scihub_first)
    # express a lane-ORDER preference the fast->grey->institutional schedule
    # would invert, and an explicit --scihub asks for the racing engine —
    # both stay on racing.
    from ..download.pipeline import collect_failures, grey_allowed, run_lanes

    _cfg = _load_config()
    _grey_oriented = (
        scihub
        or _cfg.get("download_strategy", "fastest") in ("scihub_only", "grey_only", "scihub_first")
    )
    use_lanes = lanes and entries is not None and not _grey_oriented
    if use_lanes:
        cfg = _load_config()
        try:
            # Lane scheduling only changes the schedule, never the source
            # authorization: allow_grey is derived from the user's config.
            results = run_lanes(entries, output, config=cfg, allow_grey=grey_allowed(cfg))
        except Exception as exc:
            print(f"\n  Lane scheduling error: {exc}")
            results = [
                {"doi": e.identifier, "success": False, "error": f"lane error: {exc}"}
                for e in entries if not e.unresolved
            ]
            partial_path = Path(output) / "batch_results.partial.json"
            _atomic_write_json(partial_path, results)
            print(f"  Partial results saved to: {partial_path}")
            return
        ok = sum(1 for r in results if r.get("success"))
        print(f"\n  Lane results: {ok}/{len(results)} succeeded")
        if format == "json":
            _write_retry_file(output, results)
            out_path = Path(output) / "batch_results.json"
            _atomic_write_json(out_path, results)
            print(f"  Results saved to: {out_path}")
        return

    # Auto-detect: if download_strategy is grey/scihub-oriented, switch to racing engine
    _cfg = _load_config()
    _strategy = _cfg.get("download_strategy", "fastest")
    # A grey-oriented strategy only switches engines when the user also allowed
    # grey sources; scihub_enabled=false is a veto (download.pipeline.grey_allowed).
    # --scihub on this command is itself the user's explicit choice.
    _auto_scihub = scihub or (_strategy in ("scihub_only", "grey_only", "scihub_first")
                              and bool(_cfg.get("scihub_enabled", False)))
    if not scihub and _auto_scihub:
        print(f"  Auto-switching to Sci-Hub racing engine (download_strategy={_strategy})")

    if _auto_scihub:
        # Use the source-racing engine (includes Sci-Hub/SciBban/LibGen)
        from ..sources import batch_download
        results = batch_download(dois, output_dir=output, scihub_enabled=True, fallbacks=fallbacks)
        # Verify file existence for each "success" result before writing report
        _verify_batch_results(results, output)
        if format == "json":
            _write_retry_file(output, results)
            out_path = Path(output) / "batch_results.json"
            _atomic_write_json(out_path, results)
            print(f"\n  Results saved to: {out_path}")
        return

    # Default: institutional cascade (PaperFetcher)
    from ..institutional.config_adapter import ConfigAdapter
    from ..download.fetcher import PaperFetcher

    config = ConfigAdapter.load()
    config._config["output_dir"] = output

    fetcher = PaperFetcher(config)
    results = []

    for i, doi in enumerate(dois, 1):
        print(f"  [{i}/{len(dois)}] {doi}")
        try:
            result = fetcher.fetch_with_result(doi)
            result_dict = result.to_dict()
            # Verify file actually exists on disk for success status
            if result_dict.get("status") == "success" or result_dict.get("success"):
                pdf_path = result_dict.get("file") or result_dict.get("pdf_path", "")
                if pdf_path and not Path(pdf_path).exists():
                    result_dict["status"] = "error"
                    result_dict["error"] = "PDF file not found on disk (may have been saved elsewhere)"
            results.append(result_dict)
            status = result.status
            quality = result.quality
            print(f"         → {status} ({quality})")
        except Exception as e:
            results.append({"doi": doi, "error": str(e)})
            print(f"         → error: {e}")

    fetcher.close()

    if format == "json":
        out_path = Path(output) / "batch_results.json"
        _atomic_write_json(out_path, results)
        print(f"\n  Results saved to: {out_path}")


def _verify_batch_results(results: dict, output_dir: str) -> None:
    """Verify that 'success' results have actual files on disk; fix stale entries."""
    output_path = Path(output_dir)
    for r in results.get("results", []):
        if r.get("success"):
            file_path = r.get("file", "")
            if file_path and not Path(file_path).exists():
                # Check if file exists under a different name in the output dir
                doi = r.get("doi", "")
                if doi:
                    from ..identifiers import safe_filename
                    safe = safe_filename(doi)
                    found = list(output_path.glob(f"{safe}*.pdf"))
                    if found:
                        r["file"] = str(found[0])
                    else:
                        r["success"] = False
                        r["error"] = "File missing from disk"
                        results["succeeded"] = max(0, results.get("succeeded", 1) - 1)
                        results["failed"] = results.get("failed", 0) + 1


@app.command("elsevier-setup")
def elsevier_setup(
    api_key: str = typer.Option("", help="Elsevier API key"),
    inst_token: str = typer.Option("", help="Elsevier institutional token（可选，通常无需配置：校园网 + API key 即可）"),
) -> None:
    """Configure Elsevier API access for direct full-text retrieval."""
    from ..config import load_config, save_config

    config = load_config()
    changed = False

    if api_key:
        config["elsevier_api_key"] = api_key
        changed = True
        print(f"  Elsevier API key: saved")
        # 配置即验证：自检样本自动跑一遍，当场给出 key 画像
        try:
            from ..sources.elsevier_check import check_key_profile

            _rows, profile, advice = check_key_profile(config)
            print(f"  key 画像: {profile}")
            print(f"  建议: {advice}")
        except Exception as e:
            print(f"  自检失败（可稍后运行 elsevier-check）: {e}")
    if inst_token:
        config["elsevier_insttoken"] = inst_token
        changed = True
        print(f"  Elsevier inst token: saved")

    if not changed:
        has_key = bool(config.get("elsevier_api_key"))
        has_token = bool(config.get("elsevier_insttoken"))
        print(f"  Elsevier API key:   {'set' if has_key else '(not set)'}")
        print(f"  Elsevier inst token: {'set' if has_token else '(not set, 通常不需要)'}")
        print(f"\n  Usage: litloop elsevier-setup --api-key YOUR_KEY")
        print(f"\n  申请 key：机构邮箱注册 Elsevier 账号，并在校园网/学校 VPN 下创建 key"
              f"（门户靠注册时的邮箱域 + 出口 IP 识别机构，个人邮箱/校外创建绑不上机构）。")
        print(f"  创建后当场跑 elsevier-check：无 key 基线 406、大刊样本 200 即绑定成功。")
        print(f"  提示：insttoken 通常不需要——API key + 校园网/机构网络出口即可（仅拿不到校园出口时申请）。")
        print(f"  NOT_ENTITLED 表示未连校园网或学校未订阅该刊，不是缺 insttoken。")
        print(f"  403 'Requestor configuration settings insufficient'：出口不在机构注册段（配 network_proxy 走校园出口），"
              f"或机构未给该 key 开 API 全文权限（联系机构 Elsevier 管理员）。")


@app.command("elsevier-check")
def elsevier_check_cmd(
    doi: str = typer.Option("", "--doi", help="单篇 DOI 逐篇双路由探测"),
    file: str = typer.Option("", "--file", help="DOI 清单（每行一个，逐篇探测）"),
    json_out: bool = typer.Option(False, "--json", help="输出机读 JSON"),
) -> None:
    """Elsevier API key 权限自检与逐篇探测（纯查询，零下载）。"""
    from rich.console import Console
    from rich.table import Table

    console = Console()

    from ..download import progress as _pr
    from ..config import load_config
    from ..sources.elsevier_check import check_dois, check_key_profile

    config = load_config()
    console.print("[bold]Elsevier key 权限自检[/bold]")
    profile_rows, profile, advice = check_key_profile(config)
    t = Table(title="key 自检样本")
    for col in ("DOI", "样本类型", "代理路由", "直连路由", "判定"):
        t.add_column(col)
    for r in profile_rows:
        t.add_row(r["doi"][:34], r["sample_type"], r["proxy"], r["direct"], r["verdict"])
    console.print(t)
    console.print(f"[bold]key 画像:[/bold] {profile} — {advice}")

    dois: list[str] = []
    if doi:
        dois.append(doi.strip())
    elif file:
        from pathlib import Path as _Path

        p = _Path(file)
        if p.exists():
            dois = [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        else:
            console.print(f"[red]清单不存在: {file}[/red]")
    if dois:
        _pr.start_task("Elsevier权限检测", total=len(dois))
        rows = check_dois(dois, config, progress=_pr)
        _pr.finish()
        t2 = Table(title="用户样本双路由探测")
        for col in ("DOI", "代理路由", "直连路由", "判定", "建议通道"):
            t2.add_column(col)
        for r in rows:
            t2.add_row(r["doi"][:34], r["proxy"], r["direct"], r["verdict"], r["route_advice"])
        console.print(t2)
        if json_out:
            import json as _json

            console.print(_json.dumps({"profile": profile, "advice": advice,
                                       "rows": profile_rows + rows},
                                      ensure_ascii=False, indent=2))


@app.command("session-doctor")
def session_doctor() -> None:
    """Diagnose browser profile sessions and cookie health."""
    from ..institutional.config_adapter import ConfigAdapter
    from ..browser.profile_health import candidate_profile_dirs, inspect_browser_profile

    config = ConfigAdapter.load()
    profiles = candidate_profile_dirs(config.chrome_profile_dir)

    domains = [
        "sciencedirect.com", "springer.com", "nature.com", "wiley.com",
        "acs.org", "rsc.org", "ieeexplore.ieee.org", "openathens.net",
    ]

    print("  Browser Profile Diagnostics\n")
    for profile_dir in profiles:
        report = inspect_browser_profile(profile_dir, domains)
        exists = report["exists"]
        cookies_db = report["cookies_db_exists"]
        print(f"  Profile: {report['profile_dir']}")
        print(f"    Exists:     {exists}")
        print(f"    Cookies DB: {cookies_db}")

        if report["error"]:
            print(f"    Error:      {report['error']}")

        for domain, info in report.get("domains", {}).items():
            total = info["cookie_count"]
            if total > 0:
                print(f"    {domain:25s}  {total:3d} cookies  (session={info['session_cookie_count']}, persistent={info['persistent_cookie_count']}, expired={info['expired_cookie_count']})")
        print()


@app.command("federated-login")
def federated_login(
    publisher: str = typer.Argument(help="Publisher key (e.g. sciencedirect, springer, wiley)"),
    force: bool = typer.Option(False, "--force", help="Force re-login"),
) -> None:
    """Log in to a publisher via CARSI/Shibboleth federation."""
    from ..institutional.carsi_login import CARSIClient
    from ..config import load_config

    config = load_config()
    client = CARSIClient(config)

    success = client.login(publisher, force=force)
    if success:
        print(f"  Login successful for {publisher}.")
    else:
        print(f"  Login failed for {publisher}.")
        raise typer.Exit(1)
    client.close()


@app.command("search")
def search_cmd(
    query: str = typer.Argument("", help="Search query (keywords, author, title)"),
    limit: int = typer.Option(10, help="Max results"),
    year_from: int = typer.Option(None, help="Start year"),
    year_to: int = typer.Option(None, help="End year"),
    sort: str = typer.Option("", help="Sort: cited_by_count, publication_date"),
    json_output: bool = typer.Option(True, help="Output as JSON (default)"),
    author: str = typer.Option("", "--author", help="Search by author name (resolves to OpenAlex author ID)"),
    author_id: str = typer.Option("", "--author-id", help="Search by OpenAlex author ID directly"),
    out: Annotated[str, typer.Option("--out", help="Write results to a channel-annotated queue file (feed to 'batch --lanes')")] = "",
) -> None:
    """Search academic papers via OpenAlex, Semantic Scholar, and Crossref.

    Results include DOI, title, authors, year, and citation count.
    Use the DOIs with 'litloop get' or 'litloop batch' to download.

    Examples:
      litloop search "carbon cycle" --limit 10 --sort cited_by_count
      litloop search --author "Fang Jingyun" --limit 10 --sort cited_by_count
      litloop search --author-id A5102961214 --limit 10 --sort cited_by_count
    """
    import json as _json
    from ..search.quick import search_papers_v2 as search_papers

    if author or author_id:
        # Author-based search
        results = search_papers(
            limit=limit, year_from=year_from, year_to=year_to, sort=sort,
            author=author if author else None,
            author_id=author_id if author_id else None,
        )
        # Keep the resolved author match for the JSON payload; the human
        # readable line is only shown in non-JSON mode.
        author_match = None
        if results and results[0].get("_author_match"):
            author_match = results[0].pop("_author_match")
    else:
        sort_key = sort if sort else None
        stats: dict = {}
        results = search_papers(query, limit=limit, year_from=year_from, year_to=year_to,
                                sort=sort_key, stats=stats)
        author_match = None
        if not results:
            _explain_empty_search(stats.get("errors") or [])

    if out:
        from ..download.pipeline import QueueEntry, predict_channel, write_queue

        qe = [
            QueueEntry(
                identifier=r.get("doi") or r.get("arxiv_id") or "",
                channel=predict_channel(r.get("doi") or ""),
                title=str(r.get("title", "")),
            )
            for r in results
            if r.get("doi") or r.get("arxiv_id")
        ]
        p = write_queue(qe, out)
        print(f"  Queue written: {p} ({len(qe)} entries)")

    if json_output:
        payload = {"results": results}
        if author_match is not None:
            payload["author_match"] = author_match
        print(_json.dumps(payload, indent=2, ensure_ascii=True))
    else:
        if author_match is not None:
            print(f"  Author: {author_match['name']} (ID:{author_match['id']}, works:{author_match['works_count']}, cited:{author_match['cited_by_count']})")
        for i, r in enumerate(results, 1):
            authors = ", ".join(r.get("authors", [])[:3] or [])
            cited = r.get("cited_by_count", 0)
            print(f"{i:2d}. {r.get('title', '?')[:80]}")
            print(f"    {authors}  ({r.get('year', '?')})  cited={cited}  doi:{r.get('doi', '?')}")
            if i < len(results):
                print()


def _explain_empty_search(errors: list[str]) -> None:
    """Say why nothing came back instead of printing an empty list."""
    if not errors:
        typer.echo("没有搜到结果：换个关键词，或者放宽年份再试。", err=True)
        return
    typer.echo("没有搜到结果：" + "；".join(errors), err=True)
    if any("429" in e.lower() or "限流" in e or "rate" in e.lower() for e in errors):
        typer.echo(
            "OpenAlex 对不带 Key 的检索限流很紧：可以在 https://openalex.org/settings/api "
            "申请一个免费 Key，再填到 app 的「设置 → 检索接口」或 config 里。",
            err=True,
        )


@app.command("plan")
def plan_cmd(
    query: str = typer.Argument(help="Research topic"),
    domain: str = typer.Option("general", "--domain", help="Domain profile (general/medicine/computer_science/chinese_general/...)"),
    depth: str = typer.Option("standard", "--depth", help="Depth: quick/standard/systematic"),
    question: str = typer.Option("", "--question", help="Research question"),
    year_from: int = typer.Option(None, "--year-from"),
    year_to: int = typer.Option(None, "--year-to"),
) -> None:
    """Build an auditable search protocol without running a search (ScanSci Find)."""
    from ..search.scansci_find import find_cli_available, plan
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    print(json.dumps(plan(query, domain=domain, depth=depth, question=question,
                          year_from=year_from, year_to=year_to), ensure_ascii=False, indent=2))


@app.command("estimate")
def estimate_cmd(
    query: str = typer.Argument(help="Research topic"),
    domain: str = typer.Option("general", "--domain"),
    depth: str = typer.Option("standard", "--depth"),
    question: str = typer.Option("", "--question"),
    year_from: int = typer.Option(None, "--year-from"),
    year_to: int = typer.Option(None, "--year-to"),
) -> None:
    """Estimate result volume before spending a full search budget (ScanSci Find)."""
    from ..search.scansci_find import find_cli_available, estimate
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    print(json.dumps(estimate(query, domain=domain, depth=depth, question=question,
                              year_from=year_from, year_to=year_to), ensure_ascii=False, indent=2))


@app.command("smoke")
def smoke_cmd(
    query: str = typer.Argument(help="Research topic"),
    domain: str = typer.Option("general", "--domain"),
    records: int = typer.Option(4, "--records", help="Records per source (default 4)"),
) -> None:
    """Fetch a few records per source and validate the candidate contract (ScanSci Find)."""
    from ..search.scansci_find import find_cli_available, smoke
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    print(json.dumps(smoke(query, domain=domain, records_per_source=records), ensure_ascii=False, indent=2))


@app.command("calibrate")
def calibrate_cmd(
    query: str = typer.Argument(help="Research topic"),
    domain: str = typer.Option("general", "--domain"),
    depth: str = typer.Option("standard", "--depth"),
    sample_size: int = typer.Option(100, "--sample-size"),
) -> None:
    """Run a bounded calibration sample before a high-recall search (ScanSci Find)."""
    from ..search.scansci_find import find_cli_available, calibrate
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    print(json.dumps(calibrate(query, domain=domain, depth=depth, sample_size=sample_size), ensure_ascii=False, indent=2))


@app.command("verify")
def verify_cmd(
    input_file: str = typer.Argument(help="Candidates JSON file (from discovery search)"),
    limit: int = typer.Option(None, "--limit"),
) -> None:
    """Verify DOI/PMID/arXiv identifiers against authoritative APIs (ScanSci Find)."""
    from ..search.scansci_find import find_cli_available, verify
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    print(json.dumps(verify(input_file, limit=limit), ensure_ascii=False, indent=2))


@app.command("resolve-oa")
def resolve_oa_cmd(
    input_file: str = typer.Argument(help="Candidates JSON file (from discovery search)"),
    limit: int = typer.Option(None, "--limit"),
) -> None:
    """Resolve DOI open-access locations through Unpaywall (ScanSci Find)."""
    from ..search.scansci_find import find_cli_available, resolve_oa
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    print(json.dumps(resolve_oa(input_file, limit=limit), ensure_ascii=False, indent=2))


@app.command("build-queue")
def build_queue_cmd(
    input_path: str = typer.Argument(help="Discovery output dir (with download_queue.json) or candidates JSON file"),
    out: str = typer.Option("", "--out", help="Write identifier list to file (one per line)"),
) -> None:
    """Build a download identifier queue from ScanSci Find output — feed to 'litloop batch'."""
    from pathlib import Path as _Path
    from ..search.scansci_find import build_download_queue
    import json as _json

    p = _Path(input_path)
    if p.is_dir():
        identifiers = build_download_queue(p)
    else:
        try:
            candidates = _json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            print(f"Error: cannot read {input_path}")
            raise typer.Exit(1)
        if isinstance(candidates, dict):
            candidates = candidates.get("candidates", [])
        identifiers = []
        for c in candidates:
            for key in ("doi", "arxiv_id"):
                if c.get(key):
                    identifiers.append(str(c[key]))
                    break
    # Resolve any bare titles (no DOI/arXiv) through the built-in resolver
    unresolved = [i for i in identifiers if i]
    for i in unresolved:
        print(i)
    if out:
        _Path(out).write_text("\n".join(unresolved) + "\n", encoding="utf-8")
        print(f"\nWrote {len(unresolved)} identifiers to {out} (use: litloop batch {out})")
    else:
        print(f"\n{len(unresolved)} identifiers ready (use: litloop batch <file>)")


@app.command("find")
def find_cmd(
    query: str = typer.Argument(help="Research topic"),
    out: str = typer.Option(..., "--out", help="Output directory for ScanSci Find artifacts"),
    domain: str = typer.Option("general", "--domain"),
    depth: str = typer.Option("quick", "--depth", help="quick/standard/systematic"),
    limit: int = typer.Option(20, "--limit"),
    expand_citations: bool = typer.Option(False, "--expand-citations"),
    citation_rounds: int = typer.Option(None, "--citation-rounds"),
    citation_source: str = typer.Option("semantic", "--citation-source"),
    verify_identifiers: bool = typer.Option(False, "--verify-identifiers"),
    resolve_oa: bool = typer.Option(False, "--resolve-oa"),
    find_preprints: bool = typer.Option(False, "--find-preprints", help="Find lawful preprint copies of paywalled candidates"),
    code_links: bool = typer.Option(False, "--code-links", help="Attach Papers with Code code-availability metadata"),
    sort: str = typer.Option("", "--sort", help="relevance | recency | citations"),
    year_from: int = typer.Option(None, "--year-from"),
    year_to: int = typer.Option(None, "--year-to"),
) -> None:
    """Full discovery search via ScanSci Find's 13-source engine.

    Writes candidates.json / download_queue.json / coverage & PRISMA reports
    into --out. Follow up with 'litloop build-queue <dir>' then
    'litloop batch <queue file>' to download.
    """
    from ..search.scansci_find import build_download_queue, find_cli_available, search
    if not find_cli_available():
        print("Error: scansci-find CLI not available. Install the scansci-find discovery engine (see README, 依赖与 Key)")
        raise typer.Exit(1)
    payload = search(
        query, out, domain=domain, depth=depth, limit=limit,
        expand_citations=expand_citations, citation_source=citation_source,
        citation_rounds=citation_rounds,
        verify_identifiers=verify_identifiers, resolve_oa=resolve_oa,
        find_preprints=find_preprints, code_links=code_links, sort=sort,
        year_from=year_from, year_to=year_to,
    )
    queue = build_download_queue(out)
    print(f"  Query: {query}")
    print(f"  Domain: {domain} | Depth: {depth} | Total candidates: {payload.get('total', 0)}")
    print(f"  Download queue: {len(queue)} identifiers")
    print(f"  Artifacts: {out}")
    if queue:
        print(f"  Next: litloop build-queue {out} --out queue.txt && litloop batch queue.txt")


@app.command("manifest")
def manifest_cmd(
    input_file: str = typer.Argument(help="oa_manifest.json produced by scansci-find"),
    output: str = typer.Option(".", help="Output directory"),
    scihub: bool = typer.Option(False, "--scihub", help="Allow grey sources for non-eligible entries"),
    use_tor: bool = typer.Option(False, "--use-tor"),
    use_vpnsci: bool = typer.Option(True, "--use-vpnsci", help="Enable WebVPN/institutional phase for needs_institution entries"),
) -> None:
    """Download per a ScanSci Find oa_manifest.

    Eligible entries (open_pdf/preprint with a PDF URL) are fetched directly
    from the manifest URL; needs_institution entries go through the racing
    engine with the institutional phase enabled. Writes download_results.json
    so scansci-find reconcile can write results back into the candidate set.
    """
    import json as _json
    from pathlib import Path as _Path

    from ..identifiers import safe_filename
    from ..download.pdf import download_pdf, is_pdf_file
    from ..sources import _update_doi_index, download

    payload = _json.loads(_Path(input_file).read_text(encoding="utf-8"))
    entries = payload.get("entries") if isinstance(payload, dict) else payload
    if not isinstance(entries, list):
        print("  Invalid manifest: expected a list of entries or {'entries': [...]}")
        raise typer.Exit(1)
    config = load_config()
    out_dir = _Path(output)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    direct_hits = 0
    for entry in entries:
        identifier = str(entry.get("identifier") or "").strip()
        if not identifier:
            continue
        status = str(entry.get("download_status") or "")
        pdf_url = str(entry.get("pdf_url") or "").strip()
        if status == "eligible" and pdf_url:
            out_path = out_dir / f"{safe_filename(identifier)}.pdf"
            result = download_pdf(pdf_url, out_path, config, source="oa_manifest")
            if result and result.get("success") and is_pdf_file(out_path):
                result["identifier"] = identifier
                result["doi"] = identifier
                result["cached"] = False
                _update_doi_index(out_dir, identifier, out_path, source="oa_manifest", strategy=config.get("download_strategy", ""), config=config)
                results.append(result)
                direct_hits += 1
                continue
            print(f"  Direct PDF failed for {identifier}, falling back to engine")
        result = download(identifier, out_dir, scihub_enabled=scihub, use_tor=use_tor, use_vpnsci=use_vpnsci)
        results.append(result)

    succeeded = sum(1 for r in results if r and r.get("success"))
    report = {
        "total": len(results),
        "direct_downloads": direct_hits,
        "succeeded": succeeded,
        "failed": len(results) - succeeded,
        "results": results,
    }
    (out_dir / "download_results.json").write_text(_json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(_json.dumps(report, indent=2, ensure_ascii=False))


@app.command("check-citations")
def check_citations_cmd(
    manuscript: Path = typer.Argument(help="Manuscript file path (.md, .txt, .tex, or .docx)"),
    bib: str = typer.Option("", "--bib", "-b", help="Optional BibTeX (.bib) file path"),
    session: str = typer.Option("", "--session", "-s", help="Optional screening session ID to bind local PDFs for Layer 2"),
    pdf_dir: str = typer.Option("", "--pdf-dir", help="Optional folder containing .doi_index.json to bind local PDFs"),
    no_claims: bool = typer.Option(False, "--no-claims", help="Skip Layer 2 claim-support audit (Layer 1 metadata only)"),
    fmt: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown or json"),
    out: str = typer.Option("", "--out", "-o", help="Optional output file path (UTF-8 + LF)"),
    workers: int = typer.Option(3, "--workers", "-w", help="Max concurrent workers (1-6)"),
    strict: bool = typer.Option(False, "--strict", help="Exit with code 2 if any reference is unverified/mismatched or any claim is unsupported"),
) -> None:
    """Verify manuscript references and audit claim support against local PDFs."""
    from ..agents import client as agent_client
    from ..citations import checker
    from ..config import load_config
    from ..desktop import download_jobs, synthesis_jobs

    norm_fmt = (fmt or "markdown").strip().lower()
    if norm_fmt not in ("markdown", "md", "json"):
        typer.echo(f"Error: unsupported format '{fmt}' (use markdown or json)", err=True)
        raise typer.Exit(1)

    if not manuscript.is_file():
        typer.echo(f"Error: manuscript file not found: {manuscript}", err=True)
        raise typer.Exit(1)

    bib_text: str | None = None
    if bib:
        bib_path = Path(bib)
        if not bib_path.is_file():
            typer.echo(f"Error: BibTeX file not found: {bib_path}", err=True)
            raise typer.Exit(1)
        try:
            bib_text = bib_path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            bib_text = bib_path.read_text(encoding="gb18030", errors="replace")

    if manuscript.suffix.lower() == ".docx":
        try:
            text = checker.extract_docx_manuscript(manuscript)
        except ValueError as exc:
            typer.echo(f"Error: failed to read DOCX manuscript: {exc}", err=True)
            raise typer.Exit(1)
    else:
        try:
            text = manuscript.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = manuscript.read_text(encoding="gb18030", errors="replace")

    pdf_map: dict[str, str] = {}
    if session.strip():
        try:
            for p in synthesis_jobs.list_session_pdfs(session.strip()):
                if not p.get("pdf_exists") or not p.get("pdf_path"):
                    continue
                for alias in download_jobs.same_paper(str(p.get("doi") or "")):
                    pdf_map[alias] = str(p["pdf_path"])
                label = str(p.get("label") or "").strip()
                if label:
                    pdf_map[label] = str(p["pdf_path"])
        except FileNotFoundError:
            typer.echo(f"Error: screening session not found: {session}", err=True)
            raise typer.Exit(1)

    if pdf_dir.strip():
        idx_path = Path(pdf_dir.strip()) / ".doi_index.json"
        if not idx_path.is_file():
            typer.echo(f"Error: .doi_index.json not found in {pdf_dir}", err=True)
            raise typer.Exit(1)
        try:
            idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            typer.echo(f"Error: failed to read {idx_path}: {exc}", err=True)
            raise typer.Exit(1)
        if isinstance(idx_data, dict):
            for key, entry in idx_data.items():
                fpath = entry.get("file") if isinstance(entry, dict) else entry
                if not fpath:
                    continue
                p = Path(str(fpath))
                if p.is_file() and p.suffix.lower() == ".pdf":
                    resolved = str(p.resolve())
                    for alias in download_jobs.same_paper(str(key)):
                        pdf_map[alias] = resolved

    cfg = load_config()
    model_cfg = agent_client.model_config(cfg)
    has_model = bool(model_cfg.get("model"))
    run_layer2 = (not no_claims) and has_model

    report = checker.check_manuscript(
        text,
        bib_text=bib_text,
        pdf_map=pdf_map if run_layer2 else {},
        judge_fn=(None if run_layer2 else (lambda _s, _u: "")),
        config=(cfg if run_layer2 else None),
        max_workers=max(1, min(int(workers or 3), 6)),
    )

    rendered = checker.to_json(report) if norm_fmt == "json" else checker.to_markdown(report)
    stats = report.get("stats") or {}

    if out.strip():
        out_path = Path(out.strip())
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8", newline="\n")
        typer.echo(
            f"Saved {out_path} | refs: {stats.get('verified', 0)}/{stats.get('total_refs', 0)} verified, "
            f"{stats.get('mismatch', 0)} mismatch, {stats.get('not_found', 0)} not found | "
            f"claims: {stats.get('supported', 0)} supported, {stats.get('unsupported', 0)} unsupported"
        )
    else:
        typer.echo(rendered, nl=False)

    if strict and (
        stats.get("not_found", 0) > 0
        or stats.get("mismatch", 0) > 0
        or stats.get("unsupported", 0) > 0
    ):
        raise typer.Exit(2)


@app.command("synthesize")
def synthesize_cmd(
    pdfs: list[Path] | None = typer.Argument(None, help="Optional PDF file paths to extract"),
    question: str = typer.Option("", "--question", "-q", help="Research question (defaults to --session question when --session is set)"),
    session: str = typer.Option("", "--session", "-s", help="Optional screening session ID to pull downloaded papers and criteria from"),
    directory: str = typer.Option("", "--dir", "-d", help="Optional folder of downloaded PDFs (auto-excludes companion SI PDFs)"),
    schema_opt: str = typer.Option("", "--schema", help="Optional custom schema JSON file path or inline JSON array"),
    criteria: list[str] | None = typer.Option(None, "--criteria", "-c", help="Optional inclusion criteria (repeatable)"),
    fmt: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown, csv, or json"),
    out: str = typer.Option("", "--out", "-o", help="Optional output file path (UTF-8 + LF)"),
    workers: int = typer.Option(3, "--workers", "-w", help="Max concurrent workers (1-8)"),
    max_pages: int = typer.Option(0, "--max-pages", help="Optional max pages per PDF (0 = all pages)"),
) -> None:
    """Build a traceable structured comparison table from local PDFs, captions, and SI files."""
    from .. import db
    from ..agents import client as agent_client
    from ..config import load_config
    from ..desktop import synthesis_jobs
    from ..extractors import si_parser, synthesis

    norm_fmt = (fmt or "markdown").strip().lower()
    if norm_fmt not in ("markdown", "md", "csv", "json"):
        typer.echo(f"Error: unsupported format '{fmt}' (use markdown, csv, or json)", err=True)
        raise typer.Exit(1)

    custom_schema: list[dict[str, Any]] | None = None
    if schema_opt.strip():
        raw_schema = schema_opt.strip()
        schema_path = Path(raw_schema)
        try:
            schema_text = (
                schema_path.read_text(encoding="utf-8-sig")
                if schema_path.is_file()
                else raw_schema
            )
            parsed_schema = json.loads(schema_text)
        except (OSError, ValueError) as exc:
            typer.echo(f"Error: invalid --schema JSON: {exc}", err=True)
            raise typer.Exit(1)
        if not isinstance(parsed_schema, list):
            typer.echo("Error: --schema must be a JSON array of column definitions", err=True)
            raise typer.Exit(1)
        custom_schema = synthesis.normalize_schema(parsed_schema)

    eff_question = question.strip()
    eff_criteria: list[str] = [c.strip() for c in (criteria or []) if str(c).strip()]
    papers: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    if session.strip():
        sid = session.strip()
        try:
            rec = db.load_screening(sid)
        except FileNotFoundError:
            typer.echo(f"Error: screening session not found: {sid}", err=True)
            raise typer.Exit(1)
        if not eff_question:
            eff_question = str(rec.get("question") or "").strip()
        if not eff_criteria:
            eff_criteria = [str(c).strip() for c in (rec.get("criteria") or []) if str(c).strip()]
        avail = [p for p in synthesis_jobs.list_session_pdfs(sid) if p.get("pdf_exists") and p.get("pdf_path")]
        preferred = [
            p for p in avail
            if p.get("decision") == "selected" or p.get("relevance") in ("高", "中")
        ] or avail
        for p in preferred:
            res_p = str(Path(str(p["pdf_path"])).resolve())
            if res_p not in seen_paths:
                seen_paths.add(res_p)
                papers.append(dict(p))

    if directory.strip():
        dir_path = Path(directory.strip())
        if not dir_path.is_dir():
            typer.echo(f"Error: directory not found: {dir_path}", err=True)
            raise typer.Exit(1)
        top_pdfs = sorted(p for p in dir_path.glob("*.pdf") if p.is_file())
        companion_si_pdfs = {
            sp.resolve()
            for p in top_pdfs
            for sp in si_parser.discover_si_files(p)
            if sp.suffix.lower() == ".pdf"
        }
        doi_by_path: dict[str, str] = {}
        idx_file = dir_path / ".doi_index.json"
        if idx_file.is_file():
            try:
                idx_data = json.loads(idx_file.read_text(encoding="utf-8"))
                if isinstance(idx_data, dict):
                    for d_key, entry in idx_data.items():
                        fp = entry.get("file") if isinstance(entry, dict) else entry
                        if fp and Path(str(fp)).is_file():
                            doi_by_path[str(Path(str(fp)).resolve())] = str(d_key)
            except (OSError, ValueError):
                pass
        for p in top_pdfs:
            res_p = p.resolve()
            if res_p in companion_si_pdfs:
                continue
            res_str = str(res_p)
            if res_str not in seen_paths:
                seen_paths.add(res_str)
                papers.append({
                    "doi": doi_by_path.get(res_str, ""),
                    "title": p.stem,
                    "pdf_path": res_str,
                })

    for p in pdfs or []:
        if not p.is_file():
            typer.echo(f"Error: PDF file not found: {p}", err=True)
            raise typer.Exit(1)
        res_str = str(p.resolve())
        if res_str not in seen_paths:
            seen_paths.add(res_str)
            papers.append({"doi": "", "title": p.stem, "pdf_path": res_str})

    if not eff_question:
        typer.echo("Error: --question (-q) is required unless --session provides one", err=True)
        raise typer.Exit(1)
    if not papers:
        typer.echo("Error: no local PDF files found to synthesize", err=True)
        raise typer.Exit(1)

    cfg = load_config()
    model_cfg = agent_client.model_config(cfg)
    if not model_cfg.get("model"):
        typer.echo(
            "Error: built-in Agent model is not configured. Set builtin_agent_model and builtin_agent_api_key first.",
            err=True,
        )
        raise typer.Exit(1)

    def _extractor(sys_prompt: str, user_prompt: str) -> str:
        resp = agent_client.chat(
            [{"role": "user", "content": user_prompt}],
            system=sys_prompt,
            config=cfg,
            max_tokens=2048,
            timeout=120,
            task="default",
        )
        return str(resp.get("text") or "")

    result = synthesis.synthesize_papers(
        eff_question,
        papers,
        extractor_fn=_extractor,
        criteria=eff_criteria or None,
        schema=custom_schema,
        max_workers=max(1, min(int(workers or 3), 8)),
        max_pages_per_paper=(int(max_pages) if int(max_pages or 0) > 0 else None),
    )

    if norm_fmt == "json":
        rendered = synthesis.to_json(result)
    elif norm_fmt == "csv":
        rendered = synthesis.to_csv(result, include_meta=True)
    else:
        rendered = synthesis.to_markdown(result)

    stats = result.get("stats") or {}
    if out.strip():
        out_path = Path(out.strip())
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8", newline="\n")
        typer.echo(
            f"Saved {out_path} | {stats.get('succeeded', 0)}/{stats.get('total', 0)} papers extracted, "
            f"{stats.get('failed', 0)} failed, {stats.get('irrelevant', 0)} irrelevant"
        )
    else:
        typer.echo(rendered, nl=False)


@app.command("config-cmd")
def config_show(
    key: str = typer.Argument("", help="Config key to show/set"),
    value: str = typer.Argument("", help="Value to set"),
) -> None:
    """Show or set configuration values."""
    from ..config import load_config, save_config, update_config

    config = load_config()

    if not key:
        # Show all config
        for k, v in sorted(config.items()):
            if "key" in k.lower() or "token" in k.lower() or "secret" in k.lower() or "password" in k.lower():
                v = "***" if v else "(not set)"
            print(f"  {k:30s} = {v}")
        return

    if not value:
        v = config.get(key, "(not set)")
        if "key" in key.lower() or "token" in key.lower():
            v = "***" if v and v != "(not set)" else "(not set)"
        print(f"  {key} = {v}")
        return

    # Use update_config for proper type coercion and validation
    try:
        update_config(key, value)
        print(f"  Set {key} = {value}")
    except ValueError as e:
        print(f"  Error: {e}")


def main() -> None:
    # Console-safe printing: replace characters the target encoding cannot
    # represent (e.g. GBK consoles with non-ASCII author names) instead of
    # crashing on UnicodeEncodeError.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass
    app()


if __name__ == "__main__":
    main()
