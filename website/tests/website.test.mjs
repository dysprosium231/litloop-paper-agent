import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { sanitizeWebvpnData, extractVersionFromPyproject, buildFallbackRelease } from "../scripts/sync-data.mjs";
import { filterSchools } from "../src/lib/schools-search.mjs";
import { validateDownloadPath, rewriteLatestJson, formatLatestRelease } from "../functions/_lib/release-proxy.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEBSITE_DIR = path.resolve(__dirname, "..");

test("sync-data sanitizes webvpn.json and strips all sensitive fields", () => {
  const sample = {
    北京: {
      北京航空航天大学: {
        host: "https://e2.buaa.edu.cn",
        type: "webvpn",
        crypto_key: "secret-key-123",
        crypto_iv: "secret-iv-456",
        gateway: "internal.gw",
      },
      无效学校: { host: "" },
    },
  };
  const out = sanitizeWebvpnData(sample);
  assert.equal(out.length, 1);
  assert.deepEqual(out[0], { name: "北京航空航天大学", province: "北京", type: "webvpn" });
  const serialized = JSON.stringify(out);
  assert.ok(!serialized.includes("crypto_key"));
  assert.ok(!serialized.includes("crypto_iv"));
  assert.ok(!serialized.includes("secret-key"));
  assert.ok(!serialized.includes("e2.buaa.edu.cn"));

  // Also verify the real generated src/data/schools.json
  const realJson = fs.readFileSync(path.join(WEBSITE_DIR, "src", "data", "schools.json"), "utf-8");
  assert.ok(!realJson.includes("crypto_key"));
  assert.ok(!realJson.includes("crypto_iv"));
  assert.ok(!realJson.includes('"host"'));
  const parsed = JSON.parse(realJson);
  assert.ok(parsed.length >= 100);
  for (const row of parsed) {
    assert.deepEqual(Object.keys(row).sort(), ["name", "province", "type"]);
  }
});

test("school search matches Chinese abbreviations and ordered subsequences at top", () => {
  const schools = JSON.parse(fs.readFileSync(path.join(WEBSITE_DIR, "src", "data", "schools.json"), "utf-8"));

  const buaa = filterSchools(schools, { query: "北航" });
  assert.ok(buaa.length > 0);
  assert.equal(buaa[0].name, "北京航空航天大学");

  const ustc = filterSchools(schools, { query: "中科大" });
  assert.ok(ustc.length > 0);
  assert.equal(ustc[0].name, "中国科学技术大学");

  const thu = filterSchools(schools, { query: "清华" });
  assert.ok(thu.length > 0);
  assert.equal(thu[0].name, "清华大学");

  // Subsequence + alias test with synthetic HIT entry if not in webvpn.json
  const withHit = [...schools, { name: "哈尔滨工业大学", province: "黑龙江", type: "webvpn" }];
  const hit = filterSchools(withHit, { query: "哈工大" });
  assert.ok(hit.length > 0);
  assert.equal(hit[0].name, "哈尔滨工业大学");
});

test("download proxy whitelist blocks traversal, bad extensions, and wrong segments", () => {
  const okExe = validateDownloadPath(["v1.18.5", "LitLoop_1.18.5_x64-setup.exe"]);
  assert.equal(okExe.ok, true);
  assert.equal(
    okExe.upstreamUrl,
    "https://github.com/dysprosium231/litloop-paper-agent/releases/download/v1.18.5/LitLoop_1.18.5_x64-setup.exe",
  );

  const okTarGz = validateDownloadPath(["v1.18.5", "litloop-1.18.5.tar.gz"]);
  assert.equal(okTarGz.ok, true);

  // Path traversal
  assert.equal(validateDownloadPath(["v1.18.5", "../secret.txt"]).ok, false);
  assert.equal(validateDownloadPath(["v1.18.5", "..%2Fsecret.exe"]).ok, false);
  // Extra segments (open-proxy attempt)
  assert.equal(validateDownloadPath(["v1.18.5", "sub", "file.exe"]).ok, false);
  assert.equal(validateDownloadPath(["v1.18.5"]).ok, false);
  // Invalid tag
  assert.equal(validateDownloadPath(["main", "LitLoop.exe"]).ok, false);
  assert.equal(validateDownloadPath(["../other-repo/v1.0.0", "a.exe"]).ok, false);
  // Disallowed extension
  const badExt = validateDownloadPath(["v1.18.5", "payload.sh"]);
  assert.equal(badExt.ok, false);
  assert.equal(badExt.status, 404);
});

test("rewriteLatestJson rewrites only official repo download URLs and preserves signature", () => {
  const input = {
    version: "1.18.6",
    notes: "Bug fixes",
    pub_date: "2026-12-02T00:00:00Z",
    platforms: {
      "windows-x86_64": {
        signature: "SIG_ABC_123",
        url: "https://github.com/dysprosium231/litloop-paper-agent/releases/download/v1.18.6/LitLoop_1.18.6_x64-setup.exe",
      },
      "other-untrusted": {
        signature: "SIG_OTHER",
        url: "https://evil.example.com/releases/download/v1.18.6/bad.exe",
      },
    },
  };
  const out = rewriteLatestJson(input);
  assert.equal(out.version, "1.18.6");
  assert.equal(out.notes, "Bug fixes");
  assert.equal(out.pub_date, "2026-12-02T00:00:00Z");
  assert.equal(out.platforms["windows-x86_64"].signature, "SIG_ABC_123");
  assert.equal(
    out.platforms["windows-x86_64"].url,
    "https://litloop.net/releases/download/v1.18.6/LitLoop_1.18.6_x64-setup.exe",
  );
  // Untrusted external URL is untouched
  assert.equal(out.platforms["other-untrusted"].url, "https://evil.example.com/releases/download/v1.18.6/bad.exe");
});

test("extractVersionFromPyproject & formatLatestRelease produce expected shape", () => {
  assert.equal(extractVersionFromPyproject('name = "litloop"\nversion = "1.18.5"\n'), "1.18.5");
  const fb = buildFallbackRelease("1.18.5");
  assert.equal(fb.tag, "v1.18.5");
  assert.equal(fb.assets.length, 3);

  const formatted = formatLatestRelease({
    tag_name: "v1.18.6",
    published_at: "2026-12-02T08:00:00Z",
    html_url: "https://github.com/dysprosium231/litloop-paper-agent/releases/tag/v1.18.6",
    body: "Release notes",
    assets: [
      { name: "LitLoop_1.18.6_x64_zh-CN.msi", size: 52000000, browser_download_url: "https://github.com/dysprosium231/litloop-paper-agent/releases/download/v1.18.6/LitLoop_1.18.6_x64_zh-CN.msi" },
      { name: "LitLoop_1.18.6_x64-setup.exe", size: 48000000, browser_download_url: "https://github.com/dysprosium231/litloop-paper-agent/releases/download/v1.18.6/LitLoop_1.18.6_x64-setup.exe" },
      { name: "SHA256SUMS.txt", size: 256, browser_download_url: "https://github.com/dysprosium231/litloop-paper-agent/releases/download/v1.18.6/SHA256SUMS.txt" },
    ],
  });
  assert.equal(formatted.version, "1.18.6");
  assert.equal(formatted.assets[0].kind, "nsis");
  assert.equal(formatted.assets[0].recommended, true);
  assert.equal(
    formatted.assets[0].mirror_url,
    "https://litloop.net/releases/download/v1.18.6/LitLoop_1.18.6_x64-setup.exe",
  );
});

test("Cloudflare Pages Functions export onRequestHead and validate HEAD paths", async () => {
  const dl = await import("../functions/releases/download/[[path]].js");
  const latestRel = await import("../functions/api/latest-release.js");
  const latestJson = await import("../functions/releases/latest.json.js");

  assert.equal(typeof dl.onRequestHead, "function");
  assert.equal(typeof latestRel.onRequestHead, "function");
  assert.equal(typeof latestJson.onRequestHead, "function");

  const res = await dl.onRequestHead({
    request: new Request("https://litloop.net/releases/download/bad/../evil.exe", { method: "HEAD" }),
    params: { path: ["bad", "../evil.exe"] },
  });
  assert.equal(res.status, 400);
  assert.equal(await res.text(), "");
});

test("static caching headers and prefetch/file build config are present", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const headers = fs.readFileSync(path.resolve("public/_headers"), "utf-8");
  assert.ok(headers.includes("/_astro/*"));
  assert.ok(headers.includes("immutable"));
  assert.ok(headers.includes("/assets/*"));

  const cfg = fs.readFileSync(path.resolve("astro.config.mjs"), "utf-8");
  assert.ok(cfg.includes('format: "file"'));
  assert.ok(cfg.includes("prefetchAll: true"));
});
