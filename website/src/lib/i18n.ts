export type Lang = "zh" | "en";

export const SITE_URL = "https://litloop.net";
export const REPO_URL = "https://github.com/dysprosium231/litloop-paper-agent";
export const UPSTREAM_URL = "https://github.com/Rimagination/scansci-pdf";
export const PYPI_URL = "https://pypi.org/project/litloop/";

export function switchLangPath(pathname: string, target: Lang): string {
  const clean = pathname.replace(/\.html$/i, "").replace(/\/+$/, "") || "/";
  if (target === "en") {
    if (clean === "/") return "/en";
    if (clean === "/en" || clean.startsWith("/en/")) return clean;
    return `/en${clean}`;
  }
  if (clean === "/en") return "/";
  if (clean.startsWith("/en/")) return clean.slice(3) || "/";
  return clean;
}

export function alternateUrls(pathname: string): { zh: string; en: string } {
  const zhPath = switchLangPath(pathname, "zh");
  const enPath = switchLangPath(pathname, "en");
  return {
    zh: `${SITE_URL}${zhPath === "/" ? "/" : zhPath}`,
    en: `${SITE_URL}${enPath}`,
  };
}

export interface ToolCatalogEntry {
  id: string;
  href: string;
  title: Record<Lang, string>;
  shortDesc: Record<Lang, string>;
  summary: Record<Lang, string>;
  tags: Record<Lang, string[]>;
}

export const TOOLS_CATALOG: ToolCatalogEntry[] = [
  {
    id: "fracture",
    href: "/tools/fracture",
    title: {
      zh: "断裂韧性计算器",
      en: "Fracture toughness calculator",
    },
    shortDesc: {
      zh: "SENB 三点弯曲 · ASTM E1820-25",
      en: "SENB three-point bending · ASTM E1820-25",
    },
    summary: {
      zh: "上传载荷–位移曲线与试样参数，按 ASTM E1820-25dε2 在浏览器本地计算断裂韧性，原始数据不上传。",
      en: "Upload load-displacement data and specimen geometry to compute fracture toughness per ASTM E1820-25dε2 locally in your browser. Raw data never leaves your device.",
    },
    tags: {
      zh: ["ASTM E1820-25", "SENB", "本地计算"],
      en: ["ASTM E1820-25", "SENB", "Local-only"],
    },
  },
];

export const NAV_LABELS: Record<Lang, {
  home: string;
  download: string;
  schools: string;
  docs: string;
  tools: string;
  allTools: string;
  moreToolsHint: string;
  github: string;
  switchLang: string;
  themeLabel: string;
}> = {
  zh: {
    home: "首页",
    download: "下载",
    schools: "高校支持",
    docs: "文档",
    tools: "工具",
    allTools: "全部工具",
    moreToolsHint: "更多科研计算工具持续补充",
    github: "GitHub",
    switchLang: "EN",
    themeLabel: "切换浅色/暗色主题",
  },
  en: {
    home: "Home",
    download: "Download",
    schools: "Universities",
    docs: "Docs",
    tools: "Tools",
    allTools: "All tools",
    moreToolsHint: "More research calculators coming soon",
    github: "GitHub",
    switchLang: "中文",
    themeLabel: "Toggle light/dark theme",
  },
};
