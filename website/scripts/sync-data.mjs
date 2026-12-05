import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEBSITE_DIR = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(WEBSITE_DIR, "..");

const ALLOWED_TYPES = new Set(["webvpn", "easyconnect", "atrust", "ezproxy"]);

/**
 * Sanitize webvpn.json into public-safe school list:
 * ONLY { name, province, type } — NEVER host, gateway, crypto_key, crypto_iv.
 */
export function sanitizeWebvpnData(raw) {
  const out = [];
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return out;
  }
  for (const [province, schools] of Object.entries(raw)) {
    if (!schools || typeof schools !== "object" || Array.isArray(schools)) continue;
    for (const [name, info] of Object.entries(schools)) {
      if (!info || typeof info !== "object") continue;
      const host = typeof info.host === "string" ? info.host.trim() : "";
      if (!host) continue;
      const rawType = typeof info.type === "string" ? info.type.trim().toLowerCase() : "webvpn";
      const type = ALLOWED_TYPES.has(rawType) ? rawType : "webvpn";
      out.push({
        name: String(name).trim(),
        province: String(province).trim(),
        type,
      });
    }
  }
  out.sort((a, b) => a.province.localeCompare(b.province, "zh-CN") || a.name.localeCompare(b.name, "zh-CN"));
  return out;
}

export function extractVersionFromPyproject(pyprojectText) {
  const m = /^version\s*=\s*"([^"]+)"/m.exec(String(pyprojectText || ""));
  return m ? m[1].trim() : "1.18.5";
}

export function buildFallbackRelease(version) {
  const cleanVer = String(version || "1.18.5").replace(/^v/i, "");
  const tag = `v${cleanVer}`;
  const repo = "dysprosium231/litloop-paper-agent";
  const exeName = `LitLoop_${cleanVer}_x64-setup.exe`;
  const msiName = `LitLoop_${cleanVer}_x64_zh-CN.msi`;
  const sumsName = "SHA256SUMS.txt";
  const mkAsset = (name, kind, labelZh, labelEn, recommended = false) => ({
    name,
    kind,
    label_zh: labelZh,
    label_en: labelEn,
    recommended,
    size: null,
    github_url: `https://github.com/${repo}/releases/download/${tag}/${name}`,
    mirror_url: `https://litloop.net/releases/download/${tag}/${name}`,
  });
  return {
    tag,
    version: cleanVer,
    published_at: "",
    html_url: `https://github.com/${repo}/releases/tag/${tag}`,
    notes: "",
    fallback: true,
    assets: [
      mkAsset(exeName, "nsis", "Windows 安装包（NSIS .exe，推荐）", "Windows Installer (NSIS .exe, Recommended)", true),
      mkAsset(msiName, "msi", "Windows 安装包（MSI .msi，可选目录）", "Windows Installer (MSI .msi, Custom Path)", false),
      mkAsset(sumsName, "checksum", "SHA256 校验文件", "SHA256 Checksums", false),
    ],
  };
}

async function generateWebpScreenshots(pubShots, names) {
  let sharp = null;
  try {
    const mod = await import("sharp");
    sharp = mod.default || mod;
  } catch {
    return 0;
  }
  let count = 0;
  for (const name of names) {
    const src = path.join(pubShots, name);
    if (!fs.existsSync(src)) continue;
    const dst = path.join(pubShots, name.replace(/\.png$/i, ".webp"));
    try {
      await sharp(src).webp({ quality: 82, effort: 4 }).toFile(dst);
      count += 1;
    } catch {
      // Keep PNG fallback if WebP encoding fails on a platform
    }
  }
  return count;
}

export async function syncAll() {
  const dataDir = path.join(WEBSITE_DIR, "src", "data");
  fs.mkdirSync(dataDir, { recursive: true });

  // 1. Schools (sanitized)
  const webvpnPath = path.join(REPO_ROOT, "src", "litloop", "data", "webvpn.json");
  const rawWebvpn = JSON.parse(fs.readFileSync(webvpnPath, "utf-8"));
  const schools = sanitizeWebvpnData(rawWebvpn);
  fs.writeFileSync(
    path.join(dataDir, "schools.json"),
    JSON.stringify(schools, null, 2) + "\n",
    "utf-8",
  );

  // 2. Fallback release metadata from pyproject.toml
  const pyprojectPath = path.join(REPO_ROOT, "pyproject.toml");
  const version = extractVersionFromPyproject(fs.readFileSync(pyprojectPath, "utf-8"));
  const fallback = buildFallbackRelease(version);
  fs.writeFileSync(
    path.join(dataDir, "release-fallback.json"),
    JSON.stringify(fallback, null, 2) + "\n",
    "utf-8",
  );

  // 3. Copy brand icon & screenshots into website/public/assets/
  const pubAssets = path.join(WEBSITE_DIR, "public", "assets");
  const pubBrand = path.join(pubAssets, "brand");
  const pubShots = path.join(pubAssets, "screenshots");
  fs.mkdirSync(pubBrand, { recursive: true });
  fs.mkdirSync(pubShots, { recursive: true });

  for (const name of ["litloop-icon.svg", "litloop-icon.png"]) {
    const src = path.join(REPO_ROOT, "assets", "brand", name);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, path.join(pubBrand, name));
    }
  }
  const shotNames = ["screening.png", "downloads.png", "zotero.png", "settings.png"];
  for (const name of shotNames) {
    const src = path.join(REPO_ROOT, "assets", "screenshots", name);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, path.join(pubShots, name));
    }
  }

  const webpCount = await generateWebpScreenshots(pubShots, shotNames);
  console.log(`[sync-data] schools=${schools.length}, version=${version}, webp=${webpCount}, assets synced.`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await syncAll();
}
