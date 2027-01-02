import * as React from "react"
import { AlertTriangleIcon, CheckCircle2Icon, CheckIcon, ChevronRightIcon, CircleDashedIcon, ClipboardPasteIcon, CopyIcon, FileTextIcon, FolderOpenIcon, LoaderIcon, SkipForwardIcon, XCircleIcon } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { Card, Empty, PageBody, PageHeader, SectionTitle } from "@/components/page"
import {
  downloadsApi,
  type DownloadItem,
  type DownloadJob,
  type DownloadJobEntry,
  type DownloadStep,
  type ErrorAction,
  type JobState,
  type LiveDownload,
  type PastedList,
  type ResolvedLine,
  type PendingGroup,
  type ZoteroCollection,
  errorMessage,
} from "@/lib/api"
import { cn, duration } from "@/lib/utils"

export const OVERVIEW = "overview"

const STATE: Record<JobState, string> = {
  running: "进行中", queued: "待继续", done: "已完成", cancelled: "已取消", failed: "失败", interrupted: "已中断",
}

/** Jobs, papers waiting to be downloaded and the live report; polls faster while a job runs. */
export function useDownloads(active: boolean) {
  const [jobs, setJobs] = React.useState<DownloadJobEntry[]>([])
  const [running, setRunning] = React.useState<string | null>(null)
  const [live, setLive] = React.useState<LiveDownload | null>(null)
  const [external, setExternal] = React.useState<LiveDownload | null>(null)
  const [pending, setPending] = React.useState<PendingGroup[]>([])
  const [outputDir, setOutputDir] = React.useState("")
  const [error, setError] = React.useState<string | null>(null)
  const refresh = React.useCallback(async () => {
    try {
      const [l, p] = await Promise.all([downloadsApi.list(), downloadsApi.pending()])
      setJobs(l.jobs)
      setRunning(l.running)
      setLive(l.live)
      setExternal(l.external)
      setOutputDir(l.output_dir)
      setPending(p)
      setError(null)
    } catch (e) {
      setError(errorMessage(e))
    }
  }, [])
  React.useEffect(() => {
    if (!active) return
    refresh()
    const t = setInterval(refresh, running || external ? 1500 : 5000)
    return () => clearInterval(t)
  }, [active, running, external, refresh])
  return { jobs, running, live, external, pending, outputDir, error, refresh }
}

/** Second column of the download section: what waits, then the jobs, newest first. */
/** "下载 › <job>" in the page header; the first part goes back to the overview. */
function Crumb({ onBack, title }: { onBack: () => void; title?: string }) {
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <button type="button" onClick={onBack} className="shrink-0 text-muted-foreground hover:text-foreground">下载</button>
      {title && <><ChevronRightIcon className="size-4 shrink-0 text-muted-foreground" /><span className="truncate">{title}</span></>}
    </span>
  )
}

function Stat({ label, value, tone }: { label: string; value: number; tone?: "bad" }) {
  return (
    <Card className="px-5 py-4">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className={cn("mt-1 text-2xl font-semibold tabular-nums", tone === "bad" && value > 0 && "text-destructive")}>
        {value.toLocaleString()}<span className="ml-1 text-sm font-normal text-muted-foreground">篇</span>
      </div>
    </Card>
  )
}

const metaLine = (p: { journal?: string | null; year?: number | null }) => [p.year, p.journal].filter(Boolean).join(" · ")

type Filter = "all" | "failed" | "unfinished"
const FILTERS: { id: Filter; label: string; keep: (j: DownloadJobEntry) => boolean }[] = [
  { id: "all", label: "全部", keep: () => true },
  { id: "failed", label: "有失败", keep: (j) => j.failed > 0 },
  { id: "unfinished", label: "未完成", keep: (j) => j.state !== "done" },
]

/**
 * A download another process runs (the agent through MCP, the command line).
 * The app only shows it: skipping or cancelling works in that process alone.
 */
function ExternalDownload({ task }: { task: LiveDownload }) {
  const notices = Object.values(task.attention ?? {})
  const finished = task.done
  return (
    <Card className="space-y-2 border-primary/30 bg-primary/5 px-5 py-3">
      <div className="flex items-center gap-3 text-sm">
        <LoaderIcon className="size-4 shrink-0 animate-spin text-primary" />
        <span className="min-w-0 flex-1 truncate">
          Agent 或命令行正在下载：{task.task || "文献下载"}
          <span className="ml-2 text-muted-foreground tabular-nums">
            {finished}/{task.total}{task.started_at ? ` · 用时 ${duration((Date.now() - new Date(task.started_at).getTime()) / 1000)}` : ""}
          </span>
        </span>
      </div>
      {task.current && <p className="truncate pl-7 text-xs text-muted-foreground">正在处理：{task.current}</p>}
      {notices.map((a, i) => (
        <p key={i} className="rounded-md bg-warning px-3 py-2 text-sm text-warning-foreground">{a.message}</p>
      ))}
    </Card>
  )
}

/**
 * A list pasted by hand (DOIs, doi.org links, arXiv ids, mixed with other text):
 * the backend says what it found as the user types, the user names the job and
 * starts it. For papers that come from outside a screening session.
 */
function PasteList({ busy, onStart, onClose }: {
  busy: boolean
  onStart: (papers: PendingGroup["papers"], title: string) => void
  onClose: () => void
}) {
  const [text, setText] = React.useState("")
  const [title, setTitle] = React.useState(() => `粘贴的清单 · ${new Date().toLocaleDateString("zh-CN")}`)
  const [parsed, setParsed] = React.useState<PastedList | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [resolved, setResolved] = React.useState<ResolvedLine[] | null>(null)
  const [resolving, setResolving] = React.useState(false)
  const [dragging, setDragging] = React.useState(false)
  const handleDropFile = (e: React.DragEvent<HTMLTextAreaElement>) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files?.[0]
    if (!file) return
    const lower = file.name.toLowerCase()
    if (![".txt", ".csv", ".bib", ".ris"].some((ext) => lower.endsWith(ext))) {
      setError("请拖入 .txt、.csv、.bib 或 .ris 清单文件。")
      return
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("清单文件过大（上限 5 MB），请拆分后再导入。")
      return
    }
    file.text().then((content) => {
      setText(content)
      setError(null)
      const base = file.name.replace(/\.[^.]+$/, "").trim()
      if (base) setTitle(base)
    }).catch(() => setError("无法读取拖入的清单文件。"))
  }
  React.useEffect(() => {
    setResolved(null)
    if (!text.trim()) { setParsed(null); return }
    const t = setTimeout(() => {
      downloadsApi.parse(text).then((p) => { setParsed(p); setError(null) }).catch((e) => setError(errorMessage(e)))
    }, 300)
    return () => clearTimeout(t)
  }, [text])
  const found = (resolved ?? []).filter((r) => r.doi)
  const notFound = (resolved ?? []).filter((r) => !r.doi)
  const papers = React.useMemo(() => {
    const seen = new Set((parsed?.papers ?? []).map((p) => p.doi))
    return [...(parsed?.papers ?? []), ...found.filter((r) => !seen.has(r.doi!)).map((r) => ({ doi: r.doi!, title: r.title, year: r.year }))]
  }, [parsed, found])
  const n = papers.length
  const resolve = () => {
    if (!parsed) return
    setResolving(true)
    downloadsApi.resolve(parsed.unrecognized)
      .then((r) => { setResolved(r.results); setError(null) })
      .catch((e) => setError(errorMessage(e)))
      .finally(() => setResolving(false))
  }
  return (
    <Card className="mb-4 space-y-3 px-5 py-4">
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={6} autoFocus
        onDragOver={(e) => { e.preventDefault(); if (!dragging) setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDropFile}
        placeholder="粘贴或拖入 .txt / .csv / .bib / .ris 文件；每行一个 DOI、doi.org 链接或 arXiv 编号，也可以夹在其他文字里"
        className={cn(
          "w-full resize-y rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-[13px] outline-none placeholder:font-sans placeholder:text-muted-foreground focus-visible:border-foreground/30 dark:bg-input/30",
          dragging && "border-primary bg-primary/5",
        )} />
      {error && <p className="text-sm text-destructive">{error}</p>}
      {parsed && (
        <div className="space-y-1 text-xs text-muted-foreground">
          <p>
            识别到 {n} 篇
            {parsed.downloaded.length > 0 && `，其中 ${parsed.downloaded.length} 篇已在保存位置中，不会重复下载`}
            {parsed.too_many && "，一次最多 2000 篇，其余未加入"}
          </p>
          {parsed.unrecognized_count > 0 && !resolved && (
            <div className="flex items-center gap-2">
              <details className="min-w-0 flex-1">
                <summary className="cursor-pointer">{parsed.unrecognized_count} 行没有找到 DOI 或 arXiv 编号</summary>
                <ul className="mt-1 space-y-0.5 pl-4">
                  {parsed.unrecognized.map((l, i) => <li key={i} className="truncate">{l}</li>)}
                </ul>
              </details>
              <Button size="sm" variant="outline" disabled={resolving} onClick={resolve}>
                {resolving ? <><LoaderIcon className="animate-spin" />正在查找…</> : `按参考文献查找 DOI（${Math.min(parsed.unrecognized_count, 100)} 行）`}
              </Button>
            </div>
          )}
          {resolved && (
            <>
              {found.length > 0 && (
                <details open>
                  <summary className="cursor-pointer">按参考文献找到 {found.length} 篇，已加入，请核对标题</summary>
                  <ul className="mt-1 space-y-1 pl-4">
                    {found.map((r, i) => (
                      <li key={i} className="truncate" title={r.line}>
                        <span className="text-foreground">{r.title}</span>
                        <span className="ml-2">{[r.year, r.doi].filter(Boolean).join(" · ")}{r.downloaded ? " · 已在保存位置中" : ""}</span>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
              {notFound.length > 0 && (
                <details>
                  <summary className="cursor-pointer">{notFound.length} 行仍没有找到</summary>
                  <ul className="mt-1 space-y-0.5 pl-4">
                    {notFound.map((r, i) => <li key={i} className="truncate">{r.line}</li>)}
                  </ul>
                </details>
              )}
            </>
          )}
        </div>
      )}
      <div className="flex items-center gap-2">
        <Input value={title} onChange={(e) => setTitle(e.target.value)} className="max-w-sm" aria-label="下载任务名" />
        <div className="flex-1" />
        <Button size="sm" variant="ghost" onClick={onClose}>取消</Button>
        <Button size="sm" disabled={busy || n === 0 || !title.trim()}
          onClick={() => n > 0 && onStart(papers, title.trim())}>
          开始下载{n > 0 ? `（${n}）` : ""}
        </Button>
      </div>
    </Card>
  )
}

/**
 * The downloads page: totals and the save folder, the papers picked 选中下载 in
 * screening (grouped by session, one click from a job), a pasted list, then the
 * job history.
 */
export function DownloadsOverview({ jobs, pending, outputDir, external, busy, running, onStarted, onOpen, onChanged }: {
  jobs: DownloadJobEntry[]; pending: PendingGroup[]; outputDir: string; external?: LiveDownload | null; busy: boolean; running: string | null
  onStarted: (job: string) => void; onOpen: (job: string) => void; onChanged: () => void
}) {
  const [error, setError] = React.useState<string | null>(null)
  const [filter, setFilter] = React.useState<Filter>("all")
  const [pasting, setPasting] = React.useState(false)
  const start = async (papers: PendingGroup["papers"], title: string, session?: string) => {
    try {
      onStarted((await downloadsApi.start(papers, title, session)).job)
      setPasting(false)
    } catch (e) {
      setError(errorMessage(e))
    }
  }
  const openFolder = () => {
    setError(null)
    downloadsApi.open(outputDir).catch((e) => setError(errorMessage(e)))
  }
  const all = pending.flatMap((g) => g.papers)
  const done = jobs.reduce((n, j) => n + j.done, 0)
  const failed = jobs.reduce((n, j) => n + j.failed, 0)
  const shown = jobs.filter(FILTERS.find((f) => f.id === filter)!.keep)
  const current = running ? jobs.find((j) => j.job === running) : undefined
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <PageHeader title="下载">
        {outputDir && (
          <Button size="sm" variant="outline" onClick={openFolder} title={outputDir}>
            <FolderOpenIcon />打开保存位置
          </Button>
        )}
      </PageHeader>
      <PageBody wide>
        {error && <p className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
        {current && (
          <Card className="flex items-center gap-3 border-primary/30 bg-primary/5 px-5 py-3">
            <LoaderIcon className="size-4 shrink-0 animate-spin text-primary" />
            <span className="min-w-0 flex-1 truncate text-sm">
              正在下载：{current.title}
              <span className="ml-2 text-muted-foreground tabular-nums">{current.done + current.failed} / {current.total}</span>
            </span>
            <Button size="sm" variant="ghost" onClick={() => onOpen(current.job)}>查看</Button>
            <Button size="sm" variant="outline" onClick={() => downloadsApi.cancel().then(onChanged).catch((e) => setError(errorMessage(e)))}>取消下载</Button>
          </Card>
        )}
        {external && <ExternalDownload task={external} />}
        <div className="grid grid-cols-3 gap-4">
          <Stat label="已下载" value={done} />
          <Stat label="失败" value={failed} tone="bad" />
          <Stat label="待下载" value={all.length} />
        </div>

        <section>
          <SectionTitle title="下载队列" note={all.length ? `${all.length} 篇 · ${pending.length} 个检索会话` : undefined}>
            {!pasting && (
              <Button size="sm" variant="outline" onClick={() => setPasting(true)}>
                <ClipboardPasteIcon />粘贴 DOI
              </Button>
            )}
            {pending.length > 1 && (
              <Button size="sm" disabled={busy} onClick={() => start(all, `${pending.length} 个检索会话 · ${all.length} 篇`)}>全部下载</Button>
            )}
          </SectionTitle>
          {busy && <p className="mb-3 text-sm text-muted-foreground">当前有下载任务进行中。</p>}
          {pasting && <PasteList busy={busy} onStart={(papers, title) => start(papers, title)} onClose={() => setPasting(false)} />}
          <Card className="divide-y">
            {pending.length === 0 && <Empty title="暂无待下载文献" note="在筛选中加入下载的文献将显示在此处，也可以选择「粘贴 DOI」" />}
            {pending.map((g) => (
              <div key={g.session} className="px-5 py-4">
                <div className="mb-2 flex items-center justify-between gap-4">
                  <h3 className="min-w-0 truncate text-sm font-medium">{g.question || g.session}</h3>
                  <Button size="sm" variant={pending.length > 1 ? "outline" : "default"} disabled={busy}
                    onClick={() => start(g.papers, g.question || g.session, g.session)}>开始下载</Button>
                </div>
                <ul className="space-y-1.5">
                  {g.papers.map((p, i) => (
                    <li key={p.doi} className="flex gap-3 text-sm">
                      <span className="w-6 shrink-0 pt-px text-right text-xs text-muted-foreground tabular-nums">{i + 1}</span>
                      <div className="min-w-0">
                        <div className="line-clamp-2">{p.title || p.doi}</div>
                        <div className="text-xs text-muted-foreground">{metaLine(p) || p.doi}</div>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </Card>
        </section>

        <section>
          <SectionTitle title="历史记录">
            {jobs.length > 0 && FILTERS.map((f) => (
              <button key={f.id} type="button" onClick={() => setFilter(f.id)}
                className={cn("rounded-md px-2.5 py-1 text-xs text-muted-foreground hover:text-foreground",
                  filter === f.id && "bg-background font-medium text-foreground shadow-xs ring-1 ring-border")}>
                {f.label}
              </button>
            ))}
          </SectionTitle>
          <Card>
            {jobs.length === 0 && <Empty title="暂无历史记录" />}
            {jobs.length > 0 && shown.length === 0 && <Empty title="没有匹配的下载任务" />}
            {shown.length > 0 && (
              <ul className="divide-y">
                {shown.map((j) => (
                  <li key={j.job}>
                    <button type="button" onClick={() => onOpen(j.job)}
                      className="flex w-full items-center gap-4 px-5 py-3 text-left hover:bg-accent/60">
                      <span className="min-w-0 flex-1 truncate text-sm">{j.title}</span>
                      <span className="flex shrink-0 items-center gap-1.5 text-xs text-muted-foreground">
                        {j.state === "running" && <LoaderIcon className="size-3 animate-spin" />}
                        {STATE[j.state]}
                      </span>
                      <span className="w-36 shrink-0 text-right text-xs text-muted-foreground tabular-nums">
                        {j.done}/{j.total}
                        {j.failed ? <span className="text-destructive"> · 失败 {j.failed}</span> : null}
                        {j.queued ? <span> · 排队 {j.queued}</span> : null}
                      </span>
                      <span className="w-24 shrink-0 text-right text-xs text-muted-foreground tabular-nums">{j.created.slice(5, 16)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </section>
      </PageBody>
    </div>
  )
}

const ZOTERO: Record<NonNullable<DownloadItem["zotero"]>["status"], string> = {
  pushing: "Zotero：正在推送", added: "Zotero：已添加", reused: "Zotero：已存在", no_pdf: "Zotero：附件缺失", failed: "Zotero：推送失败",
}

/** Push the job's downloaded papers to a Zotero collection (an existing one or a new path). */
function ZoteroPanel({ job, onPushed, onErrorAction }: {
  job: DownloadJob; onPushed: () => void; onErrorAction?: (action: ErrorAction) => void
}) {
  const [open, setOpen] = React.useState(false)
  const [target, setTarget] = React.useState(job.zotero_default)
  const [collections, setCollections] = React.useState<ZoteroCollection[] | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const z = job.zotero
  const waiting = job.items.filter((i) => i.status === "done" && i.file && !["added", "reused"].includes(i.zotero?.status ?? "")).length
  const pushed = job.items.filter((i) => ["added", "reused"].includes(i.zotero?.status ?? "")).length
  const show = () => {
    setOpen(true)
    setError(null)
    downloadsApi.collections().then(setCollections).catch(() => setCollections([]))
  }
  const push = () => downloadsApi.push(job.job, target).then(() => { setOpen(false); onPushed() })
    .catch((e) => setError(errorMessage(e)))
  if (z?.state === "running") {
    const doneNow = job.items.filter((i) => i.zotero && i.zotero.status !== "pushing").length
    return <p className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderIcon className="size-3.5 animate-spin" />正在推送到「{z.collection}」 · 已处理 {doneNow}</p>
  }
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-4 text-sm">
        <span className="min-w-0 truncate text-muted-foreground">
          {pushed > 0 ? `已推送到「${z?.collection ?? ""}」 · ${pushed} 篇` : "未推送到 Zotero"}
          {waiting > 0 && pushed > 0 ? ` · 待推送 ${waiting}` : ""}
        </span>
        {waiting > 0 && !open && <Button size="sm" variant="outline" onClick={show}>推送到 Zotero</Button>}
      </div>
      {(z?.state === "failed" || z?.state === "interrupted") && z.error && (
        <div className="flex flex-wrap items-center gap-2 text-sm text-destructive">
          <span title={z.error}>{z.error_text ?? z.error}</span>
          {z.error_action && z.error_action.kind !== "retry" && onErrorAction && (
            <Button size="sm" variant="outline" className="h-6 px-2 text-xs text-foreground"
              onClick={() => onErrorAction(z.error_action!)}>
              {z.error_action.label}
            </Button>
          )}
        </div>
      )}
      {open && (
        <form className="flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); push() }}>
          <Input list="zotero-collections" value={target} onChange={(e) => setTarget(e.target.value)} aria-label="目标分类"
            placeholder="目标分类，以 / 分隔层级" className="flex-1" />
          <datalist id="zotero-collections">{collections?.map((c) => <option key={c.key} value={c.path} />)}</datalist>
          <Button type="submit" size="sm" disabled={!target.trim()}>推送</Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setOpen(false)}>取消</Button>
        </form>
      )}
      {open && collections?.length === 0 && <p className="text-xs text-muted-foreground">无法读取 Zotero 分类：Zotero 未运行。启动 Zotero 后重试，或直接输入分类路径，不存在的分类会自动创建。</p>}
      {open && !!collections?.length && <p className="text-xs text-muted-foreground">选择已有分类，或输入新路径，不存在的分类会自动创建。</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}
    </div>
  )
}

function StatusIcon({ item, running }: { item: DownloadItem; running: boolean }) {
  if (item.status === "done") {
    if (item.pdf_verify_warning) {
      return <AlertTriangleIcon className="size-4 text-amber-600 dark:text-amber-400" />
    }
    return <CheckCircle2Icon className="size-4 text-emerald-600 dark:text-emerald-400" />
  }
  if (item.status === "failed") return <XCircleIcon className="size-4 text-destructive" />
  if (item.status === "queued") return <CircleDashedIcon className="size-4 text-muted-foreground" />
  return running ? <LoaderIcon className="size-4 animate-spin text-muted-foreground" /> : <CircleDashedIcon className="size-4 text-muted-foreground" />
}

/** One job: progress, what needs the user (captcha, sign-in), and every paper's result. */
export function JobPane({ id, live, busy, onChanged, onStarted, onBack, onErrorAction }: {
  id: string; live: LiveDownload | null; busy: boolean; onChanged: () => void; onStarted: (job: string) => void
  onBack: () => void; onErrorAction?: (action: ErrorAction) => void
}) {
  const [job, setJob] = React.useState<DownloadJob | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [pollEpoch, setPollEpoch] = React.useState(0)
  const wake = React.useCallback(() => setPollEpoch((n) => n + 1), [])
  const running = job?.state === "running"
  React.useEffect(() => {
    let alive = true
    let timer: ReturnType<typeof setTimeout> | null = null
    const isActiveJob = (j: DownloadJob | null) =>
      !j || j.state === "running" || j.state === "queued" || j.zotero?.state === "running"
    const schedule = (ms: number) => {
      if (!alive) return
      if (timer !== null) clearTimeout(timer)
      timer = setTimeout(load, ms)
    }
    const load = () => {
      if (!alive) return
      if (document.hidden) {
        schedule(5000)
        return
      }
      downloadsApi.job(id).then((j) => {
        if (!alive) return
        setJob(j)
        setError(null)
        if (isActiveJob(j)) {
          schedule(j.state === "running" || j.zotero?.state === "running" ? 1500 : 5000)
        }
      }).catch((e) => {
        if (!alive) return
        setError(errorMessage(e))
        schedule(5000)
      })
    }
    const onVisibility = () => {
      if (!document.hidden) load()
    }
    document.addEventListener("visibilitychange", onVisibility)
    load()
    return () => {
      alive = false
      if (timer !== null) clearTimeout(timer)
      document.removeEventListener("visibilitychange", onVisibility)
    }
  }, [id, pollEpoch, live !== null])
  const act = (f: () => Promise<unknown>) => f().then(() => { wake(); onChanged() }).catch((e) => setError(errorMessage(e)))
  // Skips and the cancel take a few seconds to land (the sources wind down): say so at once.
  const [skipping, setSkipping] = React.useState<Set<string>>(() => new Set())
  const [cancelling, setCancelling] = React.useState(false)
  const [copiedFailed, setCopiedFailed] = React.useState(false)
  const copyFailedTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null)
  React.useEffect(() => () => {
    if (copyFailedTimer.current) clearTimeout(copyFailedTimer.current)
  }, [])
  const copyFailedDois = (dois: string[]) => {
    const text = dois.join("\n")
    if (!text) return
    const done = () => {
      setCopiedFailed(true)
      if (copyFailedTimer.current) clearTimeout(copyFailedTimer.current)
      copyFailedTimer.current = setTimeout(() => setCopiedFailed(false), 1800)
    }
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => {})
      return
    }
    try {
      const ta = document.createElement("textarea")
      ta.value = text
      ta.style.position = "fixed"
      ta.style.opacity = "0"
      document.body.appendChild(ta)
      ta.select()
      if (document.execCommand("copy")) done()
      document.body.removeChild(ta)
    } catch {
      /* ignore clipboard error */
    }
  }
  const skip = (doi: string) => {
    setSkipping((s) => new Set(s).add(doi.toLowerCase()))
    act(() => downloadsApi.skip(doi)).catch(() => undefined)
  }
  const cancel = () => {
    setCancelling(true)
    act(downloadsApi.cancel)
  }
  React.useEffect(() => { if (!running) setCancelling(false) }, [running])

  if (!job) {
    return (
      <div className="flex min-h-0 flex-1 flex-col">
        <PageHeader title={<Crumb onBack={onBack} />} />
        <div className="flex flex-1 items-center justify-center bg-canvas text-sm text-muted-foreground">{error ?? "正在加载…"}</div>
      </div>
    )
  }
  const done = job.items.filter((i) => i.status === "done").length
  const failed = job.items.filter((i) => i.status === "failed")
  const finished = done + failed.length
  const missing = job.items.filter((i) => i.status !== "done" && i.status !== "queued")  // failed, or never reached (cancelled, interrupted)
  const queued = job.items.filter((i) => i.status === "queued").length
  const attention = running ? Object.entries(live?.attention ?? {}) : []
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <PageHeader title={<Crumb onBack={onBack} title={job.title} />}>
        {running && (
          <Button size="sm" variant="outline" disabled={cancelling} onClick={cancel}>
            {cancelling ? <><LoaderIcon className="animate-spin" />正在停止…</> : "取消下载"}
          </Button>
        )}
        {!running && failed.length > 0 && (
          <Button size="sm" variant="outline" onClick={() => copyFailedDois(failed.map((i) => i.doi))}>
            {copiedFailed ? <><CheckIcon className="text-emerald-600 dark:text-emerald-400" />已复制</> : <><CopyIcon />复制失败 DOI</>}
          </Button>
        )}
        {!running && missing.length > 0 && (
          <Button size="sm" variant="outline" onClick={() => act(async () => onStarted((await downloadsApi.start(missing, `重试 · ${job.title}`, job.session ?? undefined)).job))}>
            重试未完成项（{missing.length}）
          </Button>
        )}
        {job.output_dir && done > 0 && (
          <Button size="sm" variant="outline" onClick={() => act(() => downloadsApi.open(job.output_dir))}><FolderOpenIcon />打开文件夹</Button>
        )}
      </PageHeader>
      <PageBody wide>
      <Card className="space-y-3 p-5">
        <div className="flex items-baseline justify-between gap-4 text-sm">
          <span>
            <span className="font-medium">{STATE[job.state]}</span>
            <span className="text-muted-foreground"> · 已完成 {done}{failed.length ? ` · 失败 ${failed.length}` : ""} · 共 {job.items.length}</span>
          </span>
          {running && live?.current
            ? <span className="max-w-[50%] truncate text-xs text-muted-foreground" title={live.current}>
                正在处理：{job.items.find((i) => i.doi === live.current?.toLowerCase())?.title ?? live.current}
              </span>
            : <span className="text-xs text-muted-foreground tabular-nums">{job.created}{job.finished ? `–${job.finished.slice(11)}` : ""}</span>}
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-muted">
          <div className="h-full rounded-full bg-primary transition-[width]" style={{ width: `${(finished / Math.max(1, job.items.length)) * 100}%` }} />
        </div>
        {attention.map(([key, a]) => (
          <div key={key} className="flex items-center gap-3 rounded-md bg-warning px-3 py-2 text-sm text-warning-foreground">
            <span className="min-w-0 flex-1">{a.message}</span>
            {/* A paper waiting for the user's login or check: the user may decline it. */}
            {key.startsWith("wait:") && (
              <Button size="sm" variant="outline" className="shrink-0" disabled={skipping.has(key.slice(5).toLowerCase())}
                onClick={() => skip(key.slice(5))}>
                {skipping.has(key.slice(5).toLowerCase()) ? "正在跳过…" : "跳过这篇"}
              </Button>
            )}
          </div>
        ))}
        {job.error && (
          <div className="flex flex-wrap items-center gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive">
            <span className="min-w-0 flex-1" title={job.error}>{job.error_text ?? job.error}</span>
            {job.error_action && job.error_action.kind !== "retry" && onErrorAction && (
              <Button size="sm" variant="outline" className="h-7 shrink-0 px-2.5 text-xs text-foreground"
                onClick={() => onErrorAction(job.error_action!)}>
                {job.error_action.label}
              </Button>
            )}
          </div>
        )}
        {job.state === "interrupted" && <p className="text-sm text-muted-foreground">下载任务未完成时应用已退出，可重试未完成项。</p>}
        {error && <p className="text-sm text-destructive">{error}</p>}
        {done > 0 && <ZoteroPanel job={job} onPushed={() => { wake(); onChanged() }} onErrorAction={onErrorAction} />}
      </Card>
      {job.queues && job.queues.length > 0 && (
        <Card className="space-y-3 p-5">
          <div>
            <div className="text-sm font-medium">需要学校权限的文献 · {queued} 篇</div>
            <p className="mt-1 text-xs text-muted-foreground">
              开放获取和 Sci-Hub 没有下到。按出版商分组，逐篇打开出版商官网，未获取到时改走学校认证，可能需要登录学校账号或完成人机验证。有空时逐个开始，同一出版商的登录和验证会集中在一起。
            </p>
          </div>
          <ul className="divide-y rounded-md border">
            {job.queues.map((q) => (
              <li key={q.publisher} className="flex items-center gap-3 px-4 py-2 text-sm">
                <span className="min-w-0 flex-1 truncate">{q.publisher}</span>
                <span className="text-xs text-muted-foreground tabular-nums">{q.count} 篇</span>
                <Button size="sm" variant="outline" disabled={running || busy}
                  onClick={() => act(() => downloadsApi.startQueue(job.job, q.publisher))}>开始下载</Button>
              </li>
            ))}
          </ul>
          {busy && !running && <p className="text-xs text-muted-foreground">另一个下载任务完成后才能开始。</p>}
        </Card>
      )}
      <Card>
      <ul className="divide-y">
        {job.items.map((it, i) => (
          <li key={it.doi} className="group flex items-start gap-3 px-5 py-3">
            <span className="w-6 shrink-0 pt-0.5 text-right text-xs text-muted-foreground tabular-nums">{i + 1}</span>
            <span className="mt-0.5"><StatusIcon item={it} running={running} /></span>
            <div className="min-w-0 flex-1">
              <div className="line-clamp-2 text-sm">{it.title}</div>
              <div className="text-xs text-muted-foreground">
                {[metaLine(it), it.source && it.status === "done" ? `来源：${stepName(it.source)}` : null].filter(Boolean).join(" · ") || it.doi}
              </div>
              {it.status === "waiting" && running && (skipping.has(it.doi.toLowerCase()) || cancelling) && (
                <div className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                  <LoaderIcon className="size-3 animate-spin" />{cancelling ? "正在停止…" : "正在跳过，等待进行中的来源结束…"}
                </div>
              )}
              {it.status === "waiting" && running && !skipping.has(it.doi.toLowerCase()) && !cancelling && (it.stage || it.retrying) && (
                <div className="mt-0.5 flex items-center gap-1.5 text-xs text-primary">
                  <LoaderIcon className="size-3 animate-spin" />{it.stage ?? "正在换一个来源重试"}
                </div>
              )}
              {it.status === "done" && it.note && <div className="mt-0.5 text-xs text-muted-foreground">{it.note}</div>}
              {it.status === "done" && it.pdf_verify_warning && (
                <div className="mt-1 flex flex-wrap items-center gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-800 dark:text-amber-300">
                  <AlertTriangleIcon className="size-3.5 shrink-0" />
                  <span className="min-w-0 flex-1">PDF 核验异常：{it.pdf_verify_warning}</span>
                  {!running && (
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-6 border-amber-500/40 bg-background/80 px-2 text-xs text-foreground"
                      disabled={busy}
                      title="忽略本机缓存并重新下载此文献"
                      onClick={() => act(async () => onStarted((await downloadsApi.start([it], `${(it.title || it.doi).slice(0, 24)}（重下）`, job.session ?? undefined, undefined, { force: true })).job))}
                    >
                      重新下载
                    </Button>
                  )}
                </div>
              )}
              {it.status === "failed" && it.error && (
                <div className="mt-0.5 space-y-1">
                  <div className="line-clamp-2 text-xs text-destructive/90" title={it.error}>{it.error_text ?? it.error}</div>
                  {it.error_hint && <div className="text-xs text-muted-foreground">下一步：{it.error_hint}</div>}
                  {((it.error_action && it.error_action.kind !== "retry" && onErrorAction) || !running) && (
                    <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                      {it.error_action && it.error_action.kind !== "retry" && onErrorAction && (
                        <Button size="sm" variant="outline" className="h-6 px-2 text-xs"
                          onClick={() => onErrorAction(it.error_action!)}>
                          {it.error_action.label}
                        </Button>
                      )}
                      {!running && (
                        <Button size="sm" variant="outline" className="h-6 px-2 text-xs" disabled={busy}
                          title={busy ? "另一个下载任务完成后才能重试" : "重新下载此文献"}
                          onClick={() => act(async () => onStarted((await downloadsApi.start([it], `重试 · ${it.title.slice(0, 24)}`, job.session ?? undefined)).job))}>
                          重试此篇
                        </Button>
                      )}
                    </div>
                  )}
                </div>
              )}
              {it.status === "failed" && it.attempts && it.attempts.length > 0 && <Attempts steps={it.attempts} />}
              {it.status === "queued" && <div className="mt-0.5 text-xs text-muted-foreground">等待下载 · {it.publisher || "其他出版商"}</div>}
              {it.zotero && (
                <div className={cn("mt-0.5 flex flex-wrap items-center gap-2 text-xs", it.zotero.status === "failed" ? "text-destructive/90" : it.zotero.status === "no_pdf" ? "text-warning-foreground" : "text-muted-foreground")}
                  title={it.zotero.error ?? undefined}>
                  <span>{ZOTERO[it.zotero.status]}{it.zotero.status === "failed" && it.zotero.error ? `：${it.zotero.error_text ?? it.zotero.error}` : ""}</span>
                  {it.zotero.error_action && it.zotero.error_action.kind !== "retry" && onErrorAction && (
                    <Button size="sm" variant="outline" className="h-5 px-2 text-[11px] text-foreground"
                      onClick={() => onErrorAction(it.zotero!.error_action!)}>
                      {it.zotero.error_action.label}
                    </Button>
                  )}
                </div>
              )}
            </div>
            {it.file && (
              <RowAction label="打开 PDF" onClick={() => act(() => downloadsApi.open(it.file!))}><FileTextIcon /></RowAction>
            )}
            {running && it.status === "waiting" && !skipping.has(it.doi.toLowerCase()) && !cancelling && (
              <RowAction label="跳过这篇" hover onClick={() => skip(it.doi)}><SkipForwardIcon /></RowAction>
            )}
          </li>
        ))}
      </ul>
      </Card>
      </PageBody>
    </div>
  )
}

/** A small icon button at the end of a paper's row, named by its tooltip; `hover` shows it only on the row's hover. */
function RowAction({ label, hover, onClick, children }: {
  label: string; hover?: boolean; onClick: () => void; children: React.ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button size="icon-sm" variant="ghost" aria-label={label} onClick={onClick}
          className={cn("-my-1 shrink-0 text-muted-foreground hover:text-foreground",
            hover && "opacity-0 group-hover:opacity-100 focus-visible:opacity-100")}>
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}


/** What a source is called in the app ("ElsevierBrowser" -> "Elsevier 官网"). */
function stepName(source: string): string {
  const named: Record<string, string> = {
    "WebVPN-HTTP": "WebVPN 直接下载", WebVPN: "WebVPN 浏览器", CARSI: "CARSI", EZProxy: "EZProxy",
    GenericBrowser: "出版商官网", "Sci-Hub": "Sci-Hub", OpenAlexContent: "OpenAlex 全文", LibGen: "LibGen",
    local_cache: "之前已下载", late_capture: "超时后捕获", late_file: "超时后落盘",
    oa_url: "开放获取链接", oa_browser: "开放获取（浏览器）", elsevier_api: "Elsevier API",
    springer_tdm: "Springer", mdpi_cdn: "MDPI",
  }
  if (named[source]) return named[source]
  const m = /^(.+)Browser$/.exec(source)
  return m ? `${m[1]} 官网` : source
}

/** A failed paper's route: which ways were tried, how long each took, why it failed. */
function Attempts({ steps }: { steps: DownloadStep[] }) {
  const [open, setOpen] = React.useState(false)
  return (
    <div className="mt-0.5 text-xs">
      <button type="button" className="inline-flex items-center gap-0.5 text-muted-foreground hover:text-foreground" onClick={() => setOpen((v) => !v)}>
        <ChevronRightIcon className={cn("size-3 transition-transform", open && "rotate-90")} />
        尝试记录（{steps.length} 步）
      </button>
      {open && (
        <ol className="mt-1 space-y-0.5 border-l pl-3 text-muted-foreground">
          {steps.map((s, i) => (
            <li key={i}>
              {s.route === "school" ? "学校认证 · " : ""}{stepName(s.source)} · {Math.round(s.seconds)} 秒 · {s.ok ? "成功" : s.why ?? "未取得"}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
