import * as React from "react"
import {
  CheckCircle2Icon,
  CircleDashedIcon,
  GraduationCapIcon,
  LoaderIcon,
  RefreshCwIcon,
  SearchIcon,
  ShieldCheckIcon,
} from "lucide-react"

import { Card } from "@/components/page"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  settingsApi,
  zoteroApi,
  errorMessage,
  type AcademicRouteSite,
  type ComponentStatus,
  type RouteBenchmarkResponse,
  type SchoolItem,
  type SchoolStatus,
  type SettingField,
  type WriteMode,
  type ZoteroOverview,
} from "@/lib/api"
import { cn } from "@/lib/utils"

function SiteRow({
  site,
  checked,
  canCheck,
  onToggle,
}: {
  site: AcademicRouteSite
  checked: boolean
  canCheck: boolean
  onToggle: () => void
}) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-3 px-3 py-2 hover:bg-muted/40">
      <div className="flex min-w-0 items-center gap-2.5">
        <input
          type="checkbox"
          checked={checked}
          onChange={onToggle}
          disabled={!canCheck}
          className="h-3.5 w-3.5 rounded border-input"
        />
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 font-medium text-foreground">
            <span>{site.name}</span>
            <span className="truncate text-[11px] font-normal text-muted-foreground">{site.host}</span>
          </div>
          <div className="truncate text-[11px] text-muted-foreground">{site.reason}</div>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-3 text-[11px] tabular-nums">
        <span className={site.direct.ok ? "text-foreground" : "text-destructive"}>
          直连 {site.direct.ok ? `${site.direct.ms} ms` : `失败 (${site.direct.error || site.direct.status})`}
        </span>
        <span className={site.proxy ? (site.proxy.ok ? "text-foreground" : "text-destructive") : "text-muted-foreground"}>
          代理 {site.proxy ? (site.proxy.ok ? `${site.proxy.ms} ms` : `失败 (${site.proxy.error || site.proxy.status})`) : "—"}
        </span>
        <span
          className={cn(
            "rounded px-1.5 py-0.5 font-medium",
            site.recommendation === "proxy"
              ? "bg-primary/10 text-primary"
              : site.recommendation === "direct"
                ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                : "bg-destructive/10 text-destructive",
          )}
        >
          {site.recommendation === "proxy" ? "建议代理" : site.recommendation === "direct" ? "建议直连" : "均不可达"}
        </span>
      </div>
    </label>
  )
}

export function RouteBenchmarkCard({
  fields,
  onFieldUpdated,
}: {
  fields: SettingField[]
  onFieldUpdated?: (field: SettingField) => void
}) {
  const [running, setRunning] = React.useState(false)
  const [applying, setApplying] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const [appliedMsg, setAppliedMsg] = React.useState<string | null>(null)
  const [report, setReport] = React.useState<RouteBenchmarkResponse | null>(null)
  const [liveSites, setLiveSites] = React.useState<AcademicRouteSite[]>([])
  const [progress, setProgress] = React.useState<{ done: number; total: number; proxyUrl: string; isCampus: boolean } | null>(null)
  const [selectedHosts, setSelectedHosts] = React.useState<string[]>([])
  const abortRef = React.useRef<AbortController | null>(null)

  React.useEffect(() => () => { abortRef.current?.abort() }, [])

  const proxyField = fields.find((f) => f.key === "host_proxy_url")
  const campusField = fields.find((f) => f.key === "is_campus_network")
  const configuredProxy = String(proxyField?.value ?? "")
  const isCampus = Boolean(campusField?.value)

  async function runBenchmark() {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    setRunning(true)
    setError(null)
    setAppliedMsg(null)
    setReport(null)
    setLiveSites([])
    setProgress(null)
    try {
      await settingsApi.benchmarkRoutesStream(
        configuredProxy,
        isCampus,
        (ev) => {
          if (ev.type === "start") {
            setProgress({ done: 0, total: ev.total, proxyUrl: ev.proxy_url, isCampus: ev.is_campus })
          } else if (ev.type === "site") {
            setLiveSites((prev) => [...prev, ev.site])
            setProgress((prev) => ({
              done: ev.done,
              total: ev.total,
              proxyUrl: prev?.proxyUrl ?? "",
              isCampus: prev?.isCampus ?? isCampus,
            }))
          } else if (ev.type === "done") {
            setReport(ev.report)
            setSelectedHosts(ev.report.recommended_hosts)
            setLiveSites([])
            setProgress(null)
          }
        },
        controller.signal,
      )
    } catch (e) {
      if ((e as { name?: string })?.name !== "AbortError") {
        setError(errorMessage(e))
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null
      setRunning(false)
    }
  }

  function toggleHost(host: string) {
    setSelectedHosts((prev) => (prev.includes(host) ? prev.filter((h) => h !== host) : [...prev, host]))
    setAppliedMsg(null)
  }

  async function applySelection() {
    if (!report) return
    setApplying(true)
    setError(null)
    setAppliedMsg(null)
    try {
      const res = await settingsApi.applyHostProxy(report.proxy_url, selectedHosts)
      if (proxyField && res.proxy_url && res.proxy_url !== configuredProxy) {
        onFieldUpdated?.({ ...proxyField, value: res.proxy_url })
      }
      setAppliedMsg(
        res.hosts.length > 0
          ? `已保存 ${res.hosts.length} 个代理域名${res.proxy_url ? `（代理 ${res.proxy_url}）` : ""}`
          : "已清空代理域名清单（全部直连）",
      )
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setApplying(false)
    }
  }

  const shownSites = report ? report.sites : liveSites
  const activeProxyUrl = report ? report.proxy_url : (progress?.proxyUrl ?? "")
  const activeCampus = report ? report.is_campus : (progress?.isCampus ?? isCampus)

  return (
    <Card className="space-y-3 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium text-foreground">学术站点分流测速</span>
            <span
              className={cn(
                "rounded px-1.5 py-0.5 text-[11px] font-medium",
                isCampus
                  ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                  : "bg-muted text-muted-foreground",
              )}
            >
              {isCampus ? "当前依据上方开关：校园网模式" : "当前依据上方开关：非校园网模式"}
            </span>
          </div>
          <p className="text-xs text-muted-foreground">
            同时测试直连与本地代理对常见出版商的连通性与延迟；请先在上方确认「已连接校园网」与代理地址后再测速，校园网下直连可用的订阅库会保留直连。
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={runBenchmark} disabled={running}>
          {running && <LoaderIcon className="mr-1.5 h-3.5 w-3.5 animate-spin" />}
          {running
            ? (progress ? `测速中 ${progress.done}/${progress.total}` : "测速中...")
            : report ? "重新测速" : "开始测速"}
        </Button>
      </div>

      {running && progress && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>正在测速：已完成 {progress.done} / {progress.total} 站</span>
            <span className="tabular-nums">{Math.round((progress.done / Math.max(1, progress.total)) * 100)}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary transition-[width]"
              style={{ width: `${(progress.done / Math.max(1, progress.total)) * 100}%` }}
            />
          </div>
        </div>
      )}

      {error && <p className="text-xs text-destructive">{error}</p>}

      {(report || liveSites.length > 0) && (
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span>{activeProxyUrl ? `代理地址：${activeProxyUrl}` : "未检测到本地代理"}</span>
            <span>·</span>
            <span>{activeCampus ? "按校园网模式推荐" : "按非校园网模式推荐"}</span>
          </div>

          <div className="max-h-72 divide-y overflow-y-auto rounded-md border text-xs">
            {shownSites.map((site) => (
              <SiteRow
                key={site.host}
                site={site}
                checked={report ? selectedHosts.includes(site.host) : site.recommendation === "proxy"}
                canCheck={Boolean(report && report.proxy_url)}
                onToggle={() => toggleHost(site.host)}
              />
            ))}
          </div>

          {report && (
            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span className="text-xs text-muted-foreground">
                已勾选 {selectedHosts.length} 个域名走代理
                {appliedMsg ? ` · ${appliedMsg}` : ""}
              </span>
              <Button size="sm" onClick={applySelection} disabled={applying}>
                {applying && <LoaderIcon className="mr-1.5 h-3.5 w-3.5 animate-spin" />}
                应用到分流清单
              </Button>
            </div>
          )}
        </div>
      )}
    </Card>
  )
}

export function SchoolAuthCard({
  fields,
  onFieldUpdated,
}: {
  fields: SettingField[]
  onFieldUpdated: (field: SettingField) => void
}) {
  const [query, setQuery] = React.useState("")
  const [schools, setSchools] = React.useState<SchoolItem[]>([])
  const [totalSchools, setTotalSchools] = React.useState(0)
  const [searching, setSearching] = React.useState(false)
  const [selecting, setSelecting] = React.useState<string | null>(null)
  const [status, setStatus] = React.useState<SchoolStatus | null>(null)
  const [checking, setChecking] = React.useState(false)
  const [savingCustom, setSavingCustom] = React.useState(false)
  const [loggingIn, setLoggingIn] = React.useState(false)
  const [feedback, setFeedback] = React.useState<{ tone: "info" | "ok" | "warn" | "error"; text: string } | null>(null)

  const currentSchool = String(fields.find((f) => f.key === "vpnsci_school")?.value ?? "").trim()
  const webvpnEnabled = Boolean(fields.find((f) => f.key === "vpnsci_enabled")?.value)

  const refreshStatus = React.useCallback((validate = false) => {
    setChecking(validate)
    if (validate) {
      setFeedback({ tone: "info", text: "正在连接学校网关检测登录状态…" })
    }
    settingsApi.schoolStatus(validate).then((res) => {
      setStatus(res)
      if (validate && res.message) {
        const tone = res.session_state === "valid"
          ? "ok"
          : res.session_state === "unreachable"
            ? "warn"
            : "error"
        setFeedback({ tone, text: res.message })
      }
    }).catch((e) => {
      if (validate) {
        setFeedback({ tone: "error", text: errorMessage(e) })
      }
    }).finally(() => setChecking(false))
  }, [])

  React.useEffect(() => {
    refreshStatus(false)
  }, [refreshStatus, currentSchool, webvpnEnabled])

  React.useEffect(() => {
    let cancelled = false
    const timer = window.setTimeout(() => {
      setSearching(true)
      settingsApi.schools(query.trim()).then((res) => {
        if (!cancelled) {
          setSchools(res.schools)
          setTotalSchools(res.total)
        }
      }).catch(() => {}).finally(() => {
        if (!cancelled) setSearching(false)
      })
    }, 150)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [query])

  const pickSchool = async (name: string) => {
    setSelecting(name)
    setFeedback(null)
    try {
      const res = await settingsApi.selectSchool(name)
      res.fields.forEach(onFieldUpdated)
      setFeedback({ tone: "ok", text: `已选择「${res.school}」（${res.host}）并开启 WebVPN` })
      refreshStatus(false)
    } catch (e) {
      setFeedback({ tone: "error", text: errorMessage(e) })
    } finally {
      setSelecting(null)
    }
  }

  const saveCustomSchool = async () => {
    const val = query.trim()
    if (!val) return
    setSavingCustom(true)
    setFeedback(null)
    try {
      const updated = await settingsApi.save("vpnsci_school", val)
      onFieldUpdated(updated)
      setFeedback({ tone: "ok", text: `已保存自定义学校名称 / 代号「${val}」` })
      refreshStatus(false)
    } catch (e) {
      setFeedback({ tone: "error", text: errorMessage(e) })
    } finally {
      setSavingCustom(false)
    }
  }

  const startLogin = async () => {
    setLoggingIn(true)
    setFeedback(null)
    try {
      const res = await settingsApi.schoolLogin()
      setFeedback({ tone: res.ok ? "ok" : "error", text: res.message })
      refreshStatus(res.ok)
    } catch (e) {
      setFeedback({ tone: "error", text: errorMessage(e) })
    } finally {
      setLoggingIn(false)
    }
  }

  const trimmedQuery = query.trim()
  const exactMatch = Boolean(trimmedQuery && schools.some((s) => s.name === trimmedQuery))

  return (
    <Card className="space-y-4 p-5">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-medium">
            <GraduationCapIcon className="size-4 text-primary" />
            <span>高校搜索与登录状态</span>
          </div>
          <span className="text-xs text-muted-foreground">已收录 {totalSchools || "100+"} 所支持 WebVPN 的高校</span>
        </div>
        <p className="text-xs text-muted-foreground">
          搜索并点击你的学校即可自动填好网关并开启 WebVPN（也可直接输入自定义学校名或代号保存）；若当前不在校园网，可点击「立即弹窗登录」提前保存登录 Cookie。
        </p>
      </div>

      <div className="space-y-2">
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="搜索学校名称/简称、省份或网关域名（如：北航、北京、清华大学），或输入自定义代号"
            className="h-9 pl-8"
          />
        </div>
        <div className="max-h-44 divide-y overflow-y-auto rounded-md border text-xs">
          {searching && schools.length === 0 ? (
            <div className="flex items-center gap-2 px-3 py-3 text-muted-foreground">
              <LoaderIcon className="size-3.5 animate-spin" />正在加载高校列表…
            </div>
          ) : schools.length === 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 text-muted-foreground">
              <span>未找到匹配高校</span>
              {trimmedQuery && (
                <Button type="button" size="sm" variant="outline" className="h-7 text-xs" disabled={savingCustom} onClick={() => void saveCustomSchool()}>
                  {savingCustom && <LoaderIcon className="mr-1.5 size-3 animate-spin" />}
                  使用「{trimmedQuery}」作为自定义学校名称 / 代号
                </Button>
              )}
            </div>
          ) : (
            <>
              {schools.map((s) => {
                const active = currentSchool === s.name
                const busy = selecting === s.name
                return (
                  <button
                    key={`${s.province}-${s.name}`}
                    type="button"
                    disabled={Boolean(selecting)}
                    onClick={() => void pickSchool(s.name)}
                    className={cn(
                      "flex w-full items-center justify-between gap-3 px-3 py-2 text-left hover:bg-accent/60",
                      active && "bg-primary/10 font-medium",
                    )}
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate text-foreground">{s.name}</span>
                      <span className="shrink-0 rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">{s.province}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-2 text-[11px] text-muted-foreground">
                      <span className="max-w-44 truncate font-mono">{s.host.replace(/^https?:\/\//, "")}</span>
                      {busy ? (
                        <LoaderIcon className="size-3.5 animate-spin" />
                      ) : active ? (
                        <span className="text-primary">当前已选</span>
                      ) : (
                        <span className="text-primary">选择</span>
                      )}
                    </div>
                  </button>
                )
              })}
              {trimmedQuery && !exactMatch && (
                <div className="flex flex-wrap items-center justify-between gap-2 bg-muted/20 px-3 py-2 text-muted-foreground">
                  <span>列表中没有你的学校？</span>
                  <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-xs text-primary" disabled={savingCustom} onClick={() => void saveCustomSchool()}>
                    使用「{trimmedQuery}」作为自定义学校名称 / 代号
                  </Button>
                </div>
              )}
            </>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-muted/30 px-4 py-3 text-xs">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-foreground">
              {status?.school || currentSchool || "尚未选择高校"}
            </span>
            {status?.session_state === "valid" || status?.session_valid === true ? (
              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-medium text-emerald-700 dark:text-emerald-400">
                会话有效
              </span>
            ) : status?.session_state === "expired" ? (
              <span className="rounded bg-destructive/15 px-1.5 py-0.5 font-medium text-destructive">
                登录已过期
              </span>
            ) : status?.session_state === "unreachable" ? (
              <span className="rounded bg-amber-500/15 px-1.5 py-0.5 font-medium text-amber-700 dark:text-amber-300">
                网关超时
              </span>
            ) : status?.has_cookies ? (
              <span className="rounded bg-primary/10 px-1.5 py-0.5 text-primary">
                已保存 {status.cookie_count} 条 Cookie
              </span>
            ) : (
              <span className="rounded bg-muted px-1.5 py-0.5 text-muted-foreground">尚未登录</span>
            )}
          </div>
          <div className="truncate font-mono text-[11px] text-muted-foreground">
            {status?.base_url || "请先在上方搜索选择高校或保存自定义代号"}
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={checking || loggingIn || !status?.base_url}
            onClick={() => refreshStatus(true)}
          >
            {checking ? <LoaderIcon className="mr-1.5 size-3.5 animate-spin" /> : <RefreshCwIcon className="mr-1.5 size-3.5" />}
            检查登录状态
          </Button>
          <Button
            type="button"
            size="sm"
            disabled={loggingIn || !webvpnEnabled || !status?.base_url}
            onClick={() => void startLogin()}
          >
            {loggingIn && <LoaderIcon className="mr-1.5 size-3.5 animate-spin" />}
            {loggingIn ? "请在浏览器窗口完成登录…" : "立即弹窗登录"}
          </Button>
        </div>
      </div>

      {feedback && (
        <p className={cn(
          "text-xs",
          feedback.tone === "ok"
            ? "text-emerald-600 dark:text-emerald-400"
            : feedback.tone === "warn"
              ? "text-amber-700 dark:text-amber-300"
              : feedback.tone === "info"
                ? "text-muted-foreground"
                : "text-destructive",
        )}>
          {feedback.text}
        </p>
      )}
    </Card>
  )
}

export function ZoteroSetupCard({ onInstalled }: { onInstalled?: () => void }) {
  const [overview, setOverview] = React.useState<ZoteroOverview | null>(null)
  const [mode, setMode] = React.useState<WriteMode | null | undefined>(undefined)
  const [loading, setLoading] = React.useState(true)
  const [installing, setInstalling] = React.useState(false)
  const [installStatus, setInstallStatus] = React.useState<ComponentStatus | null>(null)
  const [installError, setInstallError] = React.useState<string | null>(null)
  const [authorizing, setAuthorizing] = React.useState(false)
  const [authNote, setAuthNote] = React.useState<string | null>(null)

  const refresh = React.useCallback(async () => {
    setLoading(true)
    try {
      const ov = await zoteroApi.overview()
      setOverview(ov)
      if (ov.mcp) {
        const wm = await zoteroApi.writeMode().catch(() => ({ mode: null }))
        setMode(wm.mode)
      } else {
        setMode(null)
      }
    } catch {
      // ignore transient error
    } finally {
      setLoading(false)
    }
  }, [])

  React.useEffect(() => {
    void refresh()
  }, [refresh])

  React.useEffect(() => {
    if (!installing) return
    let cancelled = false
    const poll = () => {
      settingsApi.componentStatus("zotero_mcp").then((st) => {
        if (!cancelled) setInstallStatus(st)
      }).catch(() => {})
    }
    poll()
    const timer = window.setInterval(poll, 600)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [installing])

  const installMcp = async (useTunaMirror = false) => {
    setInstalling(true)
    setInstallError(null)
    setInstallStatus(null)
    try {
      if (useTunaMirror) {
        await settingsApi.save("package_index_url", "https://pypi.tuna.tsinghua.edu.cn/simple")
      }
      const res = await settingsApi.installComponent("zotero_mcp")
      if (res.ok) {
        await refresh()
        onInstalled?.()
      } else {
        setInstallError(res.log || "安装失败")
      }
    } catch (e) {
      setInstallError(errorMessage(e))
    } finally {
      setInstalling(false)
    }
  }

  const authorizeLocal = async () => {
    setAuthorizing(true)
    setAuthNote("请在 Zotero 7 弹出的对话框中选择「始终允许」")
    try {
      const res = await zoteroApi.authorize()
      setMode(res.mode)
      setAuthNote(res.ok ? "已授权本地写入，可直接高速推送文献" : (res.message ?? "未获得授权，请先确认 Zotero 7 已打开"))
      onInstalled?.()
    } catch (e) {
      setAuthNote(errorMessage(e))
    } finally {
      setAuthorizing(false)
    }
  }

  const checking = loading && overview === null
  const mcpReady = Boolean(overview?.mcp)
  const zoteroRunning = Boolean(overview?.running)

  return (
    <Card className="space-y-3 p-5">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-medium">Zotero 7 快速配置</div>
          <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => void refresh()} disabled={loading}>
            {loading ? <LoaderIcon className="mr-1 size-3 animate-spin" /> : <RefreshCwIcon className="mr-1 size-3" />}
            刷新状态
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">
          使用前请先打开本机 Zotero 7 客户端，再依次完成组件检测与本地写入授权。
        </p>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <div className="space-y-2 rounded-lg border bg-muted/25 p-3.5 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium text-foreground">1. 桥接组件（zotero-mcp）</span>
            {checking ? (
              <span className="inline-flex items-center gap-1 text-muted-foreground">
                <LoaderIcon className="size-3.5 animate-spin" />检测中…
              </span>
            ) : mcpReady ? (
              <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                <CheckCircle2Icon className="size-3.5" />已就绪
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-muted-foreground">
                <CircleDashedIcon className="size-3.5" />未安装
              </span>
            )}
          </div>
          <p className="leading-relaxed text-muted-foreground">
            {checking
              ? "正在检测本机 zotero-mcp 环境…"
              : mcpReady
                ? "已自动探测到可用的 zotero-mcp 环境，无需手动填写 Python 路径。"
                : "推送文献与读取分类需要 zotero-mcp；支持一键隔离安装，不影响系统环境。"}
          </p>
          {!checking && !mcpReady && (
            <Button type="button" size="sm" disabled={installing} onClick={() => void installMcp(false)}>
              {installing && <LoaderIcon className="mr-1.5 size-3.5 animate-spin" />}
              {installing ? "正在安装 zotero-mcp…" : "一键安装 zotero-mcp（约 20 MB）"}
            </Button>
          )}
          {installing && installStatus && (
            <div className="space-y-1 rounded border bg-background px-2.5 py-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">{installStatus.stage || "正在准备安装…"}</span>
                {installStatus.elapsed != null && (
                  <span className="tabular-nums text-muted-foreground">{Math.max(0, Math.round(installStatus.elapsed))} 秒</span>
                )}
              </div>
              {installStatus.line && <div className="truncate font-mono text-muted-foreground">{installStatus.line}</div>}
            </div>
          )}
          {installError && !installing && (
            <div className="space-y-1.5">
              <pre className="max-h-28 overflow-auto rounded bg-muted p-2 whitespace-pre-wrap text-destructive">{installError}</pre>
              <div className="flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="outline" className="h-7 text-xs" onClick={() => void installMcp(false)}>
                  重试
                </Button>
                <Button type="button" size="sm" variant="outline" className="h-7 text-xs" onClick={() => void installMcp(true)}>
                  切换清华镜像并重试
                </Button>
              </div>
            </div>
          )}
        </div>

        <div className="space-y-2 rounded-lg border bg-muted/25 p-3.5 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium text-foreground">2. 本地写入授权（免 API Key）</span>
            {checking ? (
              <span className="inline-flex items-center gap-1 text-muted-foreground">
                <LoaderIcon className="size-3.5 animate-spin" />检测中…
              </span>
            ) : mode === "local" ? (
              <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                <ShieldCheckIcon className="size-3.5" />已授权本地写入
              </span>
            ) : (
              <span className="text-muted-foreground">{zoteroRunning ? "Zotero 7 运行中" : "Zotero 7 未运行"}</span>
            )}
          </div>
          <p className="leading-relaxed text-muted-foreground">
            {checking
              ? "正在检测 Zotero 7 运行状态与本地写入权限…"
              : mode === "local"
                ? "已开启本地写入模式，无需申请 Zotero Web API Key 即可直接归档文献与 PDF。"
                : "推荐打开本机 Zotero 7 后点下方按钮授权，比 Web API 更快且免填 API Key。"}
          </p>
          {!checking && mode !== "local" && (
            <Button
              type="button"
              size="sm"
              variant={mcpReady && zoteroRunning ? "default" : "outline"}
              disabled={authorizing || !mcpReady || !zoteroRunning}
              onClick={() => void authorizeLocal()}
            >
              {authorizing && <LoaderIcon className="mr-1.5 size-3.5 animate-spin" />}
              {!mcpReady ? "请先安装 zotero-mcp" : !zoteroRunning ? "请先打开 Zotero 7" : "授权本地写入（免 API Key）"}
            </Button>
          )}
          {authNote && <p className="text-muted-foreground">{authNote}</p>}
        </div>
      </div>
    </Card>
  )
}
