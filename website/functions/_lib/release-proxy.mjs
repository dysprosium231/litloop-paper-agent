export const REPO_OWNER = "dysprosium231";
export const REPO_NAME = "litloop-paper-agent";
export const REPO_SLUG = `${REPO_OWNER}/${REPO_NAME}`;
export const SITE_ORIGIN = "https://litloop.net";

const TAG_RE = /^v?\d+\.\d+\.\d+([.-][0-9A-Za-z]+)*$/;
const ASSET_RE = /^[A-Za-z0-9._-]+$/;
const ALLOWED_EXTS = [".exe", ".msi", ".zip", ".tar.gz", ".sig", ".json", ".txt"];

const GITHUB_DOWNLOAD_PREFIX = `https://github.com/${REPO_SLUG}/releases/download/`;

export function validateDownloadPath(segments) {
  if (!Array.isArray(segments) || segments.length !== 2) {
    return { ok: false, status: 400, error: "Invalid download path: expected /releases/download/<tag>/<asset>" };
  }
  const [rawTag, rawAsset] = segments;
  const tag = String(rawTag || "").trim();
  const asset = String(rawAsset || "").trim();

  if (!TAG_RE.test(tag)) {
    return { ok: false, status: 400, error: "Invalid release tag format" };
  }
  if (!ASSET_RE.test(asset) || asset.includes("..") || asset.startsWith(".")) {
    return { ok: false, status: 400, error: "Invalid asset filename" };
  }
  const lowAsset = asset.toLowerCase();
  const extOk = ALLOWED_EXTS.some((ext) => lowAsset.endsWith(ext));
  if (!extOk) {
    return { ok: false, status: 404, error: "Unsupported asset extension" };
  }
  return {
    ok: true,
    tag,
    asset,
    upstreamUrl: `${GITHUB_DOWNLOAD_PREFIX}${tag}/${asset}`,
  };
}

export function rewriteLatestJson(payload) {
  if (!payload || typeof payload !== "object") {
    return payload;
  }
  const cloned = { ...payload };
  if (payload.platforms && typeof payload.platforms === "object") {
    const nextPlatforms = {};
    for (const [plat, info] of Object.entries(payload.platforms)) {
      if (!info || typeof info !== "object") {
        nextPlatforms[plat] = info;
        continue;
      }
      const nextInfo = { ...info };
      if (typeof info.url === "string" && info.url.startsWith(GITHUB_DOWNLOAD_PREFIX)) {
        const rest = info.url.slice(GITHUB_DOWNLOAD_PREFIX.length);
        const parts = rest.split("/");
        const check = validateDownloadPath(parts);
        if (check.ok) {
          nextInfo.url = `${SITE_ORIGIN}/releases/download/${check.tag}/${check.asset}`;
        }
      }
      nextPlatforms[plat] = nextInfo;
    }
    cloned.platforms = nextPlatforms;
  }
  return cloned;
}

export function formatLatestRelease(gh) {
  const tag = String(gh?.tag_name || "").trim();
  const version = tag.replace(/^v/i, "");
  const rawAssets = Array.isArray(gh?.assets) ? gh.assets : [];
  const assets = [];
  for (const a of rawAssets) {
    const name = String(a?.name || "").trim();
    if (!name) continue;
    const low = name.toLowerCase();
    let kind = null;
    let label_zh = name;
    let label_en = name;
    let recommended = false;
    if (low.endsWith("-setup.exe") || low.endsWith(".exe")) {
      kind = "nsis";
      label_zh = "Windows 安装包（NSIS .exe，推荐）";
      label_en = "Windows Installer (NSIS .exe, Recommended)";
      recommended = true;
    } else if (low.endsWith(".msi")) {
      kind = "msi";
      label_zh = "Windows 安装包（MSI .msi，可选目录）";
      label_en = "Windows Installer (MSI .msi, Custom Path)";
    } else if (low === "sha256sums.txt") {
      kind = "checksum";
      label_zh = "SHA256 校验文件";
      label_en = "SHA256 Checksums";
    }
    if (!kind) continue;
    const check = validateDownloadPath([tag, name]);
    assets.push({
      name,
      kind,
      label_zh,
      label_en,
      recommended,
      size: typeof a.size === "number" ? a.size : null,
      github_url: String(a.browser_download_url || `${GITHUB_DOWNLOAD_PREFIX}${tag}/${name}`),
      mirror_url: check.ok ? `${SITE_ORIGIN}/releases/download/${tag}/${name}` : null,
    });
  }
  assets.sort((a, b) => (b.recommended ? 1 : 0) - (a.recommended ? 1 : 0));
  return {
    tag,
    version,
    published_at: String(gh?.published_at || ""),
    html_url: String(gh?.html_url || `https://github.com/${REPO_SLUG}/releases/latest`),
    notes: String(gh?.body || "").slice(0, 3000),
    fallback: false,
    assets,
  };
}
