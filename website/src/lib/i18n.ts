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

export const NAV_LABELS: Record<Lang, {
  home: string;
  download: string;
  schools: string;
  docs: string;
  github: string;
  switchLang: string;
  themeLabel: string;
}> = {
  zh: {
    home: "首页",
    download: "下载",
    schools: "高校支持",
    docs: "文档",
    github: "GitHub",
    switchLang: "EN",
    themeLabel: "切换浅色/暗色主题",
  },
  en: {
    home: "Home",
    download: "Download",
    schools: "Universities",
    docs: "Docs",
    github: "GitHub",
    switchLang: "中文",
    themeLabel: "Toggle light/dark theme",
  },
};
