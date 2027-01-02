"""Agent harness discovery, runtime invocation, and global MCP/skill sync.

Supports:
- Runnable CLI/hybrid harnesses (sync + desktop background runner):
  Claude Code, WorkBuddy, DeepSeek Harness (dsh), Codex (Desktop / CLI),
  built-in model API agent, and a custom command fallback.
- Desktop-only MCP/skill clients (one-click sync only):
  Antigravity, Claude Desktop (incl. Windows MSIX), and Cursor.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import sys
from pathlib import Path
from typing import Any

from .. import config as _config

HARNESS_LABELS: dict[str, str] = {
    "claude": "Claude Code",
    "workbuddy": "WorkBuddy",
    "dsh": "DeepSeek Harness",
    "codex": "Codex（桌面端 / CLI）",
    "antigravity": "Antigravity",
    "claude_desktop": "Claude Desktop",
    "cursor": "Cursor",
    "builtin": "内置 Agent",
    "custom": "自定义命令",
}

HARNESS_ORDER: tuple[str, ...] = (
    "claude",
    "workbuddy",
    "dsh",
    "codex",
    "antigravity",
    "claude_desktop",
    "cursor",
    "builtin",
    "custom",
)
AUTO_PROBED_ORDER: tuple[str, ...] = ("claude", "workbuddy", "dsh", "codex")
SYNCABLE_HARNESSES: frozenset[str] = frozenset({
    "claude",
    "workbuddy",
    "dsh",
    "codex",
    "antigravity",
    "claude_desktop",
    "cursor",
})
RUNNABLE_HARNESSES: frozenset[str] = frozenset({
    "claude",
    "workbuddy",
    "dsh",
    "codex",
    "builtin",
    "custom",
})
RESUMABLE_HARNESSES: frozenset[str] = frozenset({"claude", "workbuddy", "dsh", "codex"})
VALID_HARNESS_IDS: frozenset[str] = frozenset({"auto", *RUNNABLE_HARNESSES})

# Codex official default tool_timeout_sec is 60s, too short for deep search / batch download.
CODEX_STARTUP_TIMEOUT_SEC = 30
CODEX_TOOL_TIMEOUT_SEC = 300


def _home() -> Path:
    return Path.home()


def _write_text_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content.replace("\r\n", "\n"))


def _read_json_dict(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _which_preferred(name: str) -> str | None:
    """Resolve a CLI binary, preferring Windows .exe/.cmd over bare POSIX shims."""
    if os.name == "nt":
        for ext in (".exe", ".cmd"):
            found = shutil.which(name + ext)
            if found:
                return found
    return shutil.which(name)


def _env_program_roots() -> list[Path]:
    """Standard install roots discovered from environment variables (no hardcoded drives)."""
    roots: list[Path] = []
    seen: set[str] = set()
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        val = os.environ.get(var, "").strip()
        if not val:
            continue
        p = Path(val)
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            roots.append(p)
    return roots


def _uninstall_install_dirs(display_keyword: str) -> list[Path]:
    """Query Windows Uninstall registry keys for entries whose DisplayName contains display_keyword."""
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []

    roots = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    kw_lower = display_keyword.lower()
    found: list[Path] = []
    seen: set[str] = set()

    for hive, subkey_path in roots:
        try:
            with winreg.OpenKey(hive, subkey_path) as root_key:
                count = winreg.QueryInfoKey(root_key)[0]
                for idx in range(count):
                    try:
                        sub_name = winreg.EnumKey(root_key, idx)
                        with winreg.OpenKey(root_key, sub_name) as item_key:
                            name_val, _ = winreg.QueryValueEx(item_key, "DisplayName")
                            if not isinstance(name_val, str) or kw_lower not in name_val.lower():
                                continue
                            for val_name in ("InstallLocation", "DisplayIcon", "UninstallString"):
                                try:
                                    raw, _ = winreg.QueryValueEx(item_key, val_name)
                                except OSError:
                                    continue
                                if not isinstance(raw, str) or not raw.strip():
                                    continue
                                cleaned = raw.strip().strip('"').split(",")[0].strip().strip('"')
                                p = Path(cleaned)
                                if p.suffix.lower() == ".exe":
                                    p = p.parent
                                norm = str(p).lower()
                                if norm not in seen and p.is_dir():
                                    seen.add(norm)
                                    found.append(p)
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def _system_install_dirs(kind: str) -> list[Path]:
    """System-wide install directories (Windows registry + env roots + macOS /Applications)."""
    dirs: list[Path] = []
    if kind == "workbuddy":
        dirs.extend(_uninstall_install_dirs("WorkBuddy"))
        for root in _env_program_roots():
            dirs.append(root / "WorkBuddyAI")
            dirs.append(root / "Programs" / "WorkBuddyAI")
        if sys.platform == "darwin":
            dirs.append(Path("/Applications/WorkBuddyAI.app/Contents"))
            dirs.append(Path("/Applications/WorkBuddy.app/Contents"))
    elif kind == "dsh":
        dirs.extend(_uninstall_install_dirs("DeepSeek Harness"))
        for root in _env_program_roots():
            dirs.append(root / "DSH")
            dirs.append(root / "Programs" / "DSH")
        if sys.platform == "darwin":
            dirs.append(Path("/Applications/DeepSeek Harness.app/Contents"))
            dirs.append(Path("/Applications/DSH.app/Contents"))
    elif kind == "cursor":
        dirs.extend(_uninstall_install_dirs("Cursor"))
        for root in _env_program_roots():
            dirs.append(root / "Cursor")
            dirs.append(root / "Programs" / "cursor")
        if sys.platform == "darwin":
            dirs.append(Path("/Applications/Cursor.app"))
    elif kind == "codex":
        dirs.extend(_uninstall_install_dirs("Codex"))
        if sys.platform == "darwin":
            dirs.append(Path("/Applications/Codex.app"))
    return dirs


def _common_cli_dirs(home: Path) -> list[Path]:
    return [
        home / ".local" / "bin",
        home / "AppData" / "Roaming" / "npm",
        home / "AppData" / "Local" / "pnpm",
        home / ".volta" / "bin",
        home / ".bun" / "bin",
    ]


def _find_cli_in_dirs(home: Path, names: tuple[str, ...]) -> str | None:
    for name in names:
        which = _which_preferred(name)
        if which:
            return which
    for d in _common_cli_dirs(home):
        for name in names:
            for ext in ((".exe", ".cmd", "") if os.name == "nt" else ("",)):
                candidate = d / f"{name}{ext}"
                if candidate.is_file():
                    return str(candidate)
    return None


def _find_claude_binary(home: Path) -> str | None:
    return _find_cli_in_dirs(home, ("claude",))


def _find_workbuddy_paths(home: Path) -> tuple[str | None, str | None]:
    """Return (binary_path, cli_mjs_path).

    When the desktop WorkBuddy package is installed, binary_path is WorkBuddyAI.exe
    and cli_mjs_path is resources/app.asar.unpacked/cli/dist/codebuddy-lite-wb.mjs.
    When a standalone codebuddy/workbuddy CLI is on PATH, cli_mjs_path is None.
    """
    dirs: list[Path] = [
        home / "AppData" / "Local" / "Programs" / "WorkBuddyAI",
        home / "WorkBuddyAI",
        *_system_install_dirs("workbuddy"),
    ]
    seen: set[str] = set()
    for d in dirs:
        key = str(d).lower()
        if key in seen:
            continue
        seen.add(key)
        exe = d / "WorkBuddyAI.exe"
        mjs = d / "resources" / "app.asar.unpacked" / "cli" / "dist" / "codebuddy-lite-wb.mjs"
        if exe.is_file() and mjs.is_file():
            return str(exe), str(mjs)

    cli = _find_cli_in_dirs(home, ("codebuddy", "workbuddy"))
    if cli:
        return cli, None
    return None, None


def _find_dsh_binary(home: Path) -> str | None:
    dirs: list[Path] = [
        home / "AppData" / "Local" / "Programs" / "DSH",
        home / "DSH",
        *_system_install_dirs("dsh"),
    ]
    seen: set[str] = set()
    for d in dirs:
        key = str(d).lower()
        if key in seen:
            continue
        seen.add(key)
        for name in ("dsh.exe", "dsh.cmd", "dsh"):
            candidate = d / "resources" / "runtime" / "cli" / "bin" / name
            if candidate.is_file():
                return str(candidate)
    return _which_preferred("dsh")


def _find_codex_binary(home: Path) -> str | None:
    return _find_cli_in_dirs(home, ("codex",))


def _claude_desktop_config_paths(home: Path) -> list[Path]:
    """Return all candidate claude_desktop_config.json paths (standard + Windows MSIX)."""
    paths: list[Path] = []
    if os.name == "nt":
        local_appdata = os.environ.get("LOCALAPPDATA")
        local_root = Path(local_appdata) if local_appdata else (home / "AppData" / "Local")
        packages_dir = local_root / "Packages"
        if packages_dir.is_dir():
            for pkg in sorted(packages_dir.glob("Claude_*")):
                cfg_path = pkg / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json"
                if cfg_path.is_file() or cfg_path.parent.is_dir():
                    paths.append(cfg_path)
        appdata = os.environ.get("APPDATA")
        roaming_root = Path(appdata) if appdata else (home / "AppData" / "Roaming")
        paths.append(roaming_root / "Claude" / "claude_desktop_config.json")
    elif sys.platform == "darwin":
        paths.append(home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json")
    else:
        paths.append(home / ".config" / "Claude" / "claude_desktop_config.json")
    return paths


def _default_claude_desktop_config_path(home: Path) -> Path:
    candidates = _claude_desktop_config_paths(home)
    for p in candidates:
        if p.is_file() or p.parent.is_dir():
            return p
    return candidates[-1]


def _workbuddy_config_targets(home: Path) -> list[tuple[Path, Path]]:
    """Return (mcp_json_path, skill_dir) pairs for ~/.workbuddy-ai and ~/.codebuddy."""
    targets: list[tuple[Path, Path]] = []
    cb_dir = home / ".codebuddy"
    wb_dir = home / ".workbuddy-ai"
    if cb_dir.is_dir():
        targets.append((cb_dir / ".mcp.json", cb_dir / "skills" / "litloop"))
    if wb_dir.is_dir() or not targets:
        targets.append((wb_dir / "mcp.json", wb_dir / "skills" / "litloop"))
    return targets


def _has_json_mcp_litloop(path: Path) -> bool:
    data = _read_json_dict(path)
    servers = data.get("mcpServers")
    return isinstance(servers, dict) and isinstance(servers.get("litloop"), dict)


def _has_dsh_patch_litloop(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    return "mcp-litloop" in text or "serverName: litloop" in text


def _has_codex_litloop(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    return "[mcp_servers.litloop]" in text


def _external_detail(
    label: str,
    binary: str | None,
    mcp_ok: bool,
    skill_ok: bool,
    *,
    detected: bool | None = None,
    supports_skill: bool = True,
    can_select: bool = True,
    location_hint: str = "",
) -> str:
    is_detected = bool(binary) if detected is None else detected
    if not is_detected:
        return f"未检测到 {label}"
    target = binary or location_hint
    suffix = f" · {target}" if target else ""
    if not supports_skill:
        if mcp_ok:
            return f"已就绪（MCP 已配置）{suffix}"
        return f"已安装（可一键配置 MCP）{suffix}"
    if mcp_ok and skill_ok:
        return f"已就绪（MCP 与技能已配置）{suffix}"
    if mcp_ok:
        return f"已安装（全局 MCP 已配置，技能待同步）{suffix}"
    if skill_ok:
        return f"已安装（技能已同步，全局 MCP 待同步）{suffix}"
    if not can_select:
        return f"已安装（桌面端一键同步 MCP 与技能）{suffix}"
    return f"已安装（app 内可直接调用；可一键同步全局配置）{suffix}"


def _probe_all(cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    home = _home()

    # 1. Claude Code
    claude_bin = _find_claude_binary(home)
    claude_mcp = _has_json_mcp_litloop(home / ".claude.json")
    claude_skill = (home / ".claude" / "skills" / "litloop" / "SKILL.md").is_file()

    # 2. WorkBuddy (supports both ~/.workbuddy-ai and ~/.codebuddy distributions)
    wb_bin, wb_mjs = _find_workbuddy_paths(home)
    wb_detected = bool(wb_bin) or (home / ".workbuddy-ai").is_dir() or (home / ".codebuddy").is_dir()
    wb_mcp = (
        _has_json_mcp_litloop(home / ".workbuddy-ai" / "mcp.json")
        or _has_json_mcp_litloop(home / ".workbuddy-ai" / ".mcp.json")
        or _has_json_mcp_litloop(home / ".codebuddy" / ".mcp.json")
        or _has_json_mcp_litloop(home / ".codebuddy" / "mcp.json")
        or _has_json_mcp_litloop(home / ".claude.json")
    )
    wb_skill = (
        (home / ".workbuddy-ai" / "skills" / "litloop" / "SKILL.md").is_file()
        or (home / ".codebuddy" / "skills" / "litloop" / "SKILL.md").is_file()
    )
    wb_hint = (
        str(home / ".codebuddy")
        if (home / ".codebuddy").is_dir()
        else str(home / ".workbuddy-ai")
    )

    # 3. DeepSeek Harness (dsh)
    dsh_bin = _find_dsh_binary(home)
    dsh_detected = bool(dsh_bin) or (home / ".dsh").is_dir()
    dsh_desktop_patch = home / ".dsh" / "profiles" / "desktop" / "cordis.patch.yml"
    dsh_headless_patch = home / ".dsh" / "profiles" / "headless" / "cordis.patch.yml"
    dsh_global_patch = home / ".dsh" / "cordis.patch.yml"
    dsh_mcp = (
        (_has_dsh_patch_litloop(dsh_desktop_patch) and _has_dsh_patch_litloop(dsh_headless_patch))
        or _has_dsh_patch_litloop(dsh_global_patch)
    )
    dsh_skill = (home / ".dsh" / "skills" / "litloop" / "SKILL.md").is_file()

    # 4. Codex (Desktop + CLI share ~/.codex/config.toml; Desktop also reads ~/.agents/skills/)
    codex_bin = _find_codex_binary(home)
    codex_dir = home / ".codex"
    codex_app_dirs = _system_install_dirs("codex")
    codex_detected = bool(codex_bin) or codex_dir.is_dir() or any(d.is_dir() for d in codex_app_dirs)
    codex_mcp = _has_codex_litloop(codex_dir / "config.toml")
    codex_skill = (
        (home / ".agents" / "skills" / "litloop" / "SKILL.md").is_file()
        or (codex_dir / "skills" / "litloop" / "SKILL.md").is_file()
    )

    # 5. Antigravity (sync only)
    agy_bin = _which_preferred("agy")
    agy_detected = (
        (home / ".gemini" / "antigravity").is_dir()
        or (home / ".gemini" / "config").is_dir()
        or bool(agy_bin)
    )
    agy_mcp_path = home / ".gemini" / "config" / "mcp_config.json"
    agy_mcp = _has_json_mcp_litloop(agy_mcp_path)
    agy_skill = (home / ".gemini" / "config" / "skills" / "litloop" / "SKILL.md").is_file()

    # 6. Claude Desktop (sync MCP only; standard + Windows MSIX)
    cd_candidates = _claude_desktop_config_paths(home)
    cd_existing = [p for p in cd_candidates if p.is_file() or p.parent.is_dir()]
    cd_detected = bool(cd_existing)
    cd_mcp = any(_has_json_mcp_litloop(p) for p in cd_existing)
    cd_hint = str(cd_existing[0]) if cd_existing else ""

    # 7. Cursor (sync only)
    cursor_bin = _which_preferred("cursor")
    cursor_dir = home / ".cursor"
    cursor_app_dirs = _system_install_dirs("cursor")
    cursor_detected = bool(cursor_bin) or cursor_dir.is_dir() or any(d.is_dir() for d in cursor_app_dirs)
    cursor_mcp = _has_json_mcp_litloop(cursor_dir / "mcp.json")
    cursor_skill = (cursor_dir / "skills" / "litloop" / "SKILL.md").is_file()

    # 8. Built-in Agent
    builtin_model = str(cfg.get("builtin_agent_model") or "").strip()
    builtin_detail = (
        f"当前模型：{builtin_model}"
        if builtin_model
        else "在下方「内置 Agent」填写模型接口与 Key"
    )

    # 9. Custom Command
    custom_cmd = str(cfg.get("agent_command") or "claude").strip()
    custom_args = str(cfg.get("agent_args") or "").strip()
    custom_found = _which_preferred(custom_cmd) or (custom_cmd if Path(custom_cmd).is_file() else None)
    custom_detail = f"{custom_cmd} {custom_args}".strip()

    return {
        "claude": {
            "id": "claude",
            "label": HARNESS_LABELS["claude"],
            "detected": bool(claude_bin),
            "selected": False,
            "binary": claude_bin,
            "version": None,
            "mcp_configured": claude_mcp,
            "skill_installed": claude_skill,
            "can_sync": True,
            "can_resume": True,
            "can_select": True,
            "supports_skill": True,
            "detail": _external_detail(HARNESS_LABELS["claude"], claude_bin, claude_mcp, claude_skill),
        },
        "workbuddy": {
            "id": "workbuddy",
            "label": HARNESS_LABELS["workbuddy"],
            "detected": wb_detected,
            "selected": False,
            "binary": wb_bin,
            "version": None,
            "mcp_configured": wb_mcp,
            "skill_installed": wb_skill,
            "can_sync": True,
            "can_resume": True,
            "can_select": True,
            "supports_skill": True,
            "detail": _external_detail(
                HARNESS_LABELS["workbuddy"],
                wb_bin,
                wb_mcp,
                wb_skill,
                detected=wb_detected,
                location_hint=wb_hint,
            ),
            "_mjs": wb_mjs,
        },
        "dsh": {
            "id": "dsh",
            "label": HARNESS_LABELS["dsh"],
            "detected": dsh_detected,
            "selected": False,
            "binary": dsh_bin,
            "version": None,
            "mcp_configured": dsh_mcp,
            "skill_installed": dsh_skill,
            "can_sync": True,
            "can_resume": True,
            "can_select": True,
            "supports_skill": True,
            "detail": _external_detail(
                HARNESS_LABELS["dsh"],
                dsh_bin,
                dsh_mcp,
                dsh_skill,
                detected=dsh_detected,
                location_hint=str(home / ".dsh"),
            ),
        },
        "codex": {
            "id": "codex",
            "label": HARNESS_LABELS["codex"],
            "detected": codex_detected,
            "selected": False,
            "binary": codex_bin,
            "version": None,
            "mcp_configured": codex_mcp,
            "skill_installed": codex_skill,
            "can_sync": True,
            "can_resume": bool(codex_bin),
            "can_select": bool(codex_bin),
            "supports_skill": True,
            "detail": _external_detail(
                HARNESS_LABELS["codex"],
                codex_bin,
                codex_mcp,
                codex_skill,
                detected=codex_detected,
                can_select=bool(codex_bin),
                location_hint=str(codex_dir),
            ),
        },
        "antigravity": {
            "id": "antigravity",
            "label": HARNESS_LABELS["antigravity"],
            "detected": agy_detected,
            "selected": False,
            "binary": agy_bin,
            "version": None,
            "mcp_configured": agy_mcp,
            "skill_installed": agy_skill,
            "can_sync": True,
            "can_resume": False,
            "can_select": False,
            "supports_skill": True,
            "detail": _external_detail(
                HARNESS_LABELS["antigravity"],
                agy_bin,
                agy_mcp,
                agy_skill,
                detected=agy_detected,
                can_select=False,
                location_hint=str(agy_mcp_path),
            ),
        },
        "claude_desktop": {
            "id": "claude_desktop",
            "label": HARNESS_LABELS["claude_desktop"],
            "detected": cd_detected,
            "selected": False,
            "binary": None,
            "version": None,
            "mcp_configured": cd_mcp,
            "skill_installed": False,
            "can_sync": True,
            "can_resume": False,
            "can_select": False,
            "supports_skill": False,
            "detail": _external_detail(
                HARNESS_LABELS["claude_desktop"],
                None,
                cd_mcp,
                False,
                detected=cd_detected,
                supports_skill=False,
                can_select=False,
                location_hint=cd_hint,
            ),
        },
        "cursor": {
            "id": "cursor",
            "label": HARNESS_LABELS["cursor"],
            "detected": cursor_detected,
            "selected": False,
            "binary": cursor_bin,
            "version": None,
            "mcp_configured": cursor_mcp,
            "skill_installed": cursor_skill,
            "can_sync": True,
            "can_resume": False,
            "can_select": False,
            "supports_skill": True,
            "detail": _external_detail(
                HARNESS_LABELS["cursor"],
                cursor_bin,
                cursor_mcp,
                cursor_skill,
                detected=cursor_detected,
                can_select=False,
                location_hint=str(cursor_dir / "mcp.json"),
            ),
        },
        "builtin": {
            "id": "builtin",
            "label": HARNESS_LABELS["builtin"],
            "detected": True,
            "selected": False,
            "binary": None,
            "version": None,
            "mcp_configured": True,
            "skill_installed": True,
            "can_sync": False,
            "can_resume": False,
            "can_select": True,
            "supports_skill": False,
            "detail": builtin_detail,
        },
        "custom": {
            "id": "custom",
            "label": HARNESS_LABELS["custom"],
            "detected": bool(custom_found),
            "selected": False,
            "binary": str(custom_found) if custom_found else None,
            "version": None,
            "mcp_configured": False,
            "skill_installed": False,
            "can_sync": False,
            "can_resume": False,
            "can_select": True,
            "supports_skill": False,
            "detail": custom_detail,
        },
    }


def _resolve_with_probed(cfg: dict[str, Any], probed: dict[str, dict[str, Any]]) -> str:
    backend = str(cfg.get("agent_backend") or "").strip().lower()
    harness = str(cfg.get("agent_harness") or "auto").strip().lower()
    if backend == "builtin" or harness == "builtin":
        return "builtin"
    if harness in ("claude", "workbuddy", "dsh", "codex", "custom"):
        return harness

    cmd = str(cfg.get("agent_command") or "claude").strip()
    cmd_name = Path(cmd).name.lower() if cmd else "claude"
    if cmd_name not in ("", "claude", "claude.exe", "claude.cmd"):
        if "dsh" in cmd_name:
            return "dsh"
        if "workbuddy" in cmd_name or "codebuddy" in cmd_name:
            return "workbuddy"
        if "codex" in cmd_name:
            return "codex"
        return "custom"

    for hid in AUTO_PROBED_ORDER:
        info = probed.get(hid, {})
        if hid == "codex":
            if info.get("binary"):
                return hid
        elif info.get("detected"):
            return hid
    return "claude"


def resolve_harness(cfg: dict[str, Any] | None = None) -> str:
    """Resolve the active harness ID from configuration and installed binaries."""
    active_cfg = cfg if cfg is not None else _config.load_config()
    probed = _probe_all(active_cfg)
    return _resolve_with_probed(active_cfg, probed)


def detect_harnesses(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Detect all supported agent harnesses and mark the currently selected one."""
    active_cfg = cfg if cfg is not None else _config.load_config()
    probed = _probe_all(active_cfg)
    selected_id = _resolve_with_probed(active_cfg, probed)
    out: list[dict[str, Any]] = []
    for hid in HARNESS_ORDER:
        info = {k: v for k, v in probed[hid].items() if not k.startswith("_")}
        info["selected"] = hid == selected_id
        out.append(info)
    return out


def _skill_source_files() -> list[Path]:
    here = Path(__file__).resolve()
    for parent in here.parents:
        skill_dir = parent / "skills" / "litloop"
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_file():
            files = [skill_md]
            ref_md = skill_dir / "reference.md"
            if ref_md.is_file():
                files.append(ref_md)
            return files
    return []


def _copy_skill_files(target_dir: Path) -> list[str]:
    sources = _skill_source_files()
    written: list[str] = []
    target_dir.mkdir(parents=True, exist_ok=True)
    if sources:
        for src in sources:
            dst = target_dir / src.name
            _write_text_lf(dst, src.read_text(encoding="utf-8"))
            written.append(str(dst))
    else:
        dst = target_dir / "SKILL.md"
        if not dst.is_file():
            _write_text_lf(dst, "---\nname: litloop\ndescription: LitLoop literature search and download\n---\n")
        written.append(str(dst))
    return written


def _extract_dsh_llm_blocks(yaml_text: str) -> list[tuple[str, str]]:
    """Extract top-level `- id: llm-*` YAML blocks from a cordis.patch.yml file."""
    blocks: list[tuple[str, str]] = []
    lines = yaml_text.replace("\r\n", "\n").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^-\s+id:\s*(llm-[\w-]+)\s*$", line)
        if not m:
            i += 1
            continue
        llm_id = m.group(1)
        chunk = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if nxt.startswith("  "):
                chunk.append(nxt)
                i += 1
            elif not nxt.strip() and i + 1 < len(lines) and lines[i + 1].startswith("  "):
                chunk.append(nxt)
                i += 1
            else:
                break
        blocks.append((llm_id, "\n".join(chunk)))
    return blocks


def _format_dsh_mcp_litloop_block(python_cmd: str) -> str:
    py_posix = Path(python_cmd).as_posix()
    return "\n".join([
        "- insert:",
        "    - id: mcp-litloop",
        '      name: "@deepseek-ai/dsh-mcp-client"',
        "      config:",
        "        serverName: litloop",
        "        transport: stdio",
        f'        command: "{py_posix}"',
        '        args: [ "-m", "litloop", "run" ]',
    ])


def _merge_dsh_patch_text(
    existing_text: str,
    python_cmd: str,
    *,
    llm_blocks_to_sync: list[tuple[str, str]] | None = None,
) -> str:
    text = existing_text.replace("\r\n", "\n").rstrip()
    fresh_block = _format_dsh_mcp_litloop_block(python_cmd)

    # In-place replace existing `- insert: ... mcp-litloop` block so Python upgrades refresh command path.
    mcp_block_re = re.compile(
        r"(?m)^-\s+insert:\s*\n(?:[ \t]+.*\n?)*?(?=[ \t]+-\s+id:\s*mcp-litloop\b)(?:[ \t]+.*\n?)*?(?=^-\s|\Z)"
    )
    if mcp_block_re.search(text):
        text = mcp_block_re.sub(fresh_block + "\n", text).rstrip()
        has_mcp = True
    elif "mcp-litloop" in text or "serverName: litloop" in text:
        has_mcp = True
    else:
        has_mcp = False

    parts: list[str] = [text] if text else []

    if llm_blocks_to_sync and not re.search(r"(?m)^-\s+id:\s*llm-", text):
        for _, block in llm_blocks_to_sync:
            parts.append(block)

    if not has_mcp:
        parts.append(fresh_block)

    return "\n".join(parts).rstrip() + "\n"


def _sync_codex_config_toml(config_path: Path, python_cmd: str) -> None:
    py_posix = Path(python_cmd).as_posix()
    section = "\n".join([
        "[mcp_servers.litloop]",
        f'command = "{py_posix}"',
        'args = ["-m", "litloop", "run"]',
        f"startup_timeout_sec = {CODEX_STARTUP_TIMEOUT_SEC}",
        f"tool_timeout_sec = {CODEX_TOOL_TIMEOUT_SEC}",
    ])
    if not config_path.is_file():
        _write_text_lf(config_path, section + "\n")
        return
    try:
        existing = config_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError:
        existing = ""
    pattern = re.compile(r"(?ms)^\[mcp_servers\.litloop\]\s*\n.*?(?=^\[|\Z)")
    if pattern.search(existing):
        updated = pattern.sub(section + "\n\n", existing).rstrip() + "\n"
    else:
        updated = (existing.rstrip() + "\n\n" + section + "\n") if existing.strip() else (section + "\n")
    _write_text_lf(config_path, updated)


def _upsert_json_mcp_server(mcp_path: Path, entry: dict[str, Any]) -> None:
    data = _read_json_dict(mcp_path)
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
        data["mcpServers"] = servers
    servers["litloop"] = entry
    _write_text_lf(mcp_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def sync_harness(harness_id: str) -> dict[str, Any]:
    """One-click global MCP and skill synchronization for an external harness."""
    hid = str(harness_id or "").strip().lower()
    if hid not in SYNCABLE_HARNESSES:
        raise ValueError(f"不支持同步此 Agent：{harness_id}")

    home = _home()
    python_cmd = sys.executable
    stdio_entry = {
        "type": "stdio",
        "command": python_cmd,
        "args": ["-m", "litloop", "run"],
    }
    plain_stdio_entry = {
        "command": python_cmd,
        "args": ["-m", "litloop", "run"],
    }
    files: list[str] = []

    if hid == "claude":
        mcp_path = home / ".claude.json"
        _upsert_json_mcp_server(mcp_path, stdio_entry)
        files.append(str(mcp_path))
        files.extend(_copy_skill_files(home / ".claude" / "skills" / "litloop"))

    elif hid == "workbuddy":
        for mcp_path, skill_dir in _workbuddy_config_targets(home):
            _upsert_json_mcp_server(mcp_path, stdio_entry)
            files.append(str(mcp_path))
            files.extend(_copy_skill_files(skill_dir))

    elif hid == "dsh":
        desktop_patch = home / ".dsh" / "profiles" / "desktop" / "cordis.patch.yml"
        headless_patch = home / ".dsh" / "profiles" / "headless" / "cordis.patch.yml"
        web_patch = home / ".dsh" / "profiles" / "web" / "cordis.patch.yml"
        desktop_existing = desktop_patch.read_text(encoding="utf-8") if desktop_patch.is_file() else ""
        llm_blocks = _extract_dsh_llm_blocks(desktop_existing)

        desktop_updated = _merge_dsh_patch_text(desktop_existing, python_cmd)
        _write_text_lf(desktop_patch, desktop_updated)
        files.append(str(desktop_patch))

        headless_existing = headless_patch.read_text(encoding="utf-8") if headless_patch.is_file() else ""
        headless_updated = _merge_dsh_patch_text(
            headless_existing, python_cmd, llm_blocks_to_sync=llm_blocks
        )
        _write_text_lf(headless_patch, headless_updated)
        files.append(str(headless_patch))

        if web_patch.parent.is_dir():
            web_existing = web_patch.read_text(encoding="utf-8") if web_patch.is_file() else ""
            web_updated = _merge_dsh_patch_text(
                web_existing, python_cmd, llm_blocks_to_sync=llm_blocks
            )
            _write_text_lf(web_patch, web_updated)
            files.append(str(web_patch))

        files.extend(_copy_skill_files(home / ".dsh" / "skills" / "litloop"))

    elif hid == "codex":
        config_toml = home / ".codex" / "config.toml"
        _sync_codex_config_toml(config_toml, python_cmd)
        files.append(str(config_toml))
        # Official Codex Desktop path (~/.agents/skills/) + legacy CLI compatibility (~/.codex/skills/).
        files.extend(_copy_skill_files(home / ".agents" / "skills" / "litloop"))
        files.extend(_copy_skill_files(home / ".codex" / "skills" / "litloop"))

    elif hid == "antigravity":
        mcp_path = home / ".gemini" / "config" / "mcp_config.json"
        _upsert_json_mcp_server(mcp_path, plain_stdio_entry)
        files.append(str(mcp_path))
        files.extend(_copy_skill_files(home / ".gemini" / "config" / "skills" / "litloop"))

    elif hid == "claude_desktop":
        candidates = _claude_desktop_config_paths(home)
        existing = [p for p in candidates if p.is_file() or p.parent.is_dir()]
        targets = existing if existing else [_default_claude_desktop_config_path(home)]
        for mcp_path in targets:
            _upsert_json_mcp_server(mcp_path, plain_stdio_entry)
            files.append(str(mcp_path))

    elif hid == "cursor":
        mcp_path = home / ".cursor" / "mcp.json"
        _upsert_json_mcp_server(mcp_path, plain_stdio_entry)
        files.append(str(mcp_path))
        files.extend(_copy_skill_files(home / ".cursor" / "skills" / "litloop"))

    updated_list = detect_harnesses()
    updated_info = next((h for h in updated_list if h["id"] == hid), None)
    label = HARNESS_LABELS.get(hid, hid)
    message = (
        f"已配置 {label} 的全局 LitLoop MCP 工具"
        if hid == "claude_desktop"
        else f"已配置 {label} 的全局 LitLoop 工具与技能"
    )
    return {
        "ok": True,
        "harness": updated_info,
        "message": message,
        "files": files,
    }


def select_harness(harness_id: str) -> list[dict[str, Any]]:
    """Switch the active harness in config and return the updated harness list."""
    hid = str(harness_id or "").strip().lower()
    if hid not in VALID_HARNESS_IDS:
        raise ValueError(f"此平台仅用于同步 MCP 与技能，或类型未知：{harness_id}")
    if hid == "builtin":
        _config.update_config("agent_backend", "builtin")
        _config.update_config("agent_harness", "builtin")
    else:
        _config.update_config("agent_backend", "command")
        _config.update_config("agent_harness", hid)
    return detect_harnesses()


def _write_runtime_mcp_json(run_dir: Path) -> Path:
    mcp_json = run_dir / "litloop-mcp.json"
    payload = {
        "mcpServers": {
            "litloop": {
                "type": "stdio",
                "command": sys.executable,
                "args": ["-m", "litloop", "run"],
            }
        }
    }
    _write_text_lf(mcp_json, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    return mcp_json


def _write_runtime_dsh_patch(run_dir: Path) -> Path:
    patch_yml = run_dir / "litloop-dsh.patch.yml"
    home = _home()
    desktop_patch = home / ".dsh" / "profiles" / "desktop" / "cordis.patch.yml"
    desktop_text = desktop_patch.read_text(encoding="utf-8") if desktop_patch.is_file() else ""
    llm_blocks = _extract_dsh_llm_blocks(desktop_text)

    parts: list[str] = [block for _, block in llm_blocks]
    parts.append(_format_dsh_mcp_litloop_block(sys.executable))
    _write_text_lf(patch_yml, "\n".join(parts).rstrip() + "\n")
    return patch_yml


def build_invocation(
    cfg: dict[str, Any] | None = None,
    *,
    harness_id: str | None = None,
    resume_session: str | None = None,
) -> tuple[list[str], dict[str, str], str]:
    """Build (cmd_list, extra_env, resolved_harness_id) for launching an external harness."""
    active_cfg = cfg if cfg is not None else _config.load_config()
    probed = _probe_all(active_cfg)
    resolved = (
        str(harness_id).strip().lower()
        if harness_id and str(harness_id).strip().lower() in RUNNABLE_HARNESSES
        else _resolve_with_probed(active_cfg, probed)
    )
    run_dir = _config.DATA_DIR / "agent_runs"
    run_dir.mkdir(parents=True, exist_ok=True)
    resume = str(resume_session or "").strip() or None

    if resolved == "claude":
        binary = probed["claude"].get("binary") or "claude"
        mcp_json = _write_runtime_mcp_json(run_dir)
        cmd = [
            str(binary),
            "-p",
            "--verbose",
            "--output-format",
            "stream-json",
            "--allowedTools",
            "mcp__litloop__*",
            "Skill",
            "Read",
            "--mcp-config",
            str(mcp_json),
        ]
        if resume:
            cmd.extend(["--resume", resume])
        return cmd, {}, "claude"

    if resolved == "workbuddy":
        wb_info = probed["workbuddy"]
        binary = wb_info.get("binary") or "workbuddy"
        mjs = wb_info.get("_mjs")
        mcp_json = _write_runtime_mcp_json(run_dir)
        common_args = [
            "-p",
            "--verbose",
            "--output-format",
            "stream-json",
            "--allowedTools",
            "mcp__litloop__*",
            "Skill",
            "Read",
            "--mcp-config",
            str(mcp_json),
        ]
        if resume:
            common_args.extend(["--resume", resume])
        if mjs:
            return [str(binary), str(mjs), *common_args], {"ELECTRON_RUN_AS_NODE": "1"}, "workbuddy"
        return [str(binary), *common_args], {}, "workbuddy"

    if resolved == "dsh":
        binary = probed["dsh"].get("binary") or "dsh"
        patch_yml = _write_runtime_dsh_patch(run_dir)
        cmd = [
            str(binary),
            "--profile",
            "headless",
            "--json",
            "--approval-policy",
            "never",
            "--patch",
            str(patch_yml),
        ]
        if resume:
            cmd.extend(["--session-id", resume])
        cmd.append("-")
        return cmd, {}, "dsh"

    if resolved == "codex":
        binary = probed["codex"].get("binary") or "codex"
        if resume:
            cmd = [str(binary), "exec", "resume", "--json", "--full-auto", resume, "-"]
        else:
            cmd = [str(binary), "exec", "--json", "--full-auto", "-"]
        return cmd, {}, "codex"

    # Fallback: custom command (or builtin if caller asked for command invocation)
    cmd_str = str(active_cfg.get("agent_command") or "claude").strip()
    exe = _which_preferred(cmd_str) or cmd_str
    args = [
        a.strip('"')
        for a in shlex.split(str(active_cfg.get("agent_args") or ""), posix=os.name != "nt")
    ]
    return [exe, *args], {}, "custom"
