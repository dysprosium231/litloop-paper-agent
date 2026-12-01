import * as React from "react"
import { ArrowRightIcon, CheckIcon, ChevronDownIcon, ChevronRightIcon, FolderOpenIcon, HelpCircleIcon, LoaderIcon } from "lucide-react"

import { Card, Empty, PageBody, PageHeader } from "@/components/page"
import { Button } from "@/components/ui/button"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { api, downloadsApi, errorMessage, historyApi, watchesApi, type DualReviewReport, type HistoryEntry, type PrismaSummary, type Watch, type WatchProgress } from "@/lib/api"
import { cn } from "@/lib/utils"

const MODE = { quick: "快速检索", deep: "深度检索" } as Record<string, string>
const dirOf = (file: string) => file.replace(/[\\/][^\\/]+$/, "")

/**
 * Screening history: every session, grouped by its question, with how far it
 * got and the final picks; the picks can be exported or sent to the downloads.
 */
export function HistoryPage({ onBack, onOpen, onDownloaded }: {
  onBack: () => void; onOpen: (session: string) => void; onDownloaded: (job: string) => void
}) {
  const [entries, setEntries] = React.useState<HistoryEntry[] | null>(null)
  const [watches, setWatches] = React.useState<Watch[] | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const loadHistory = React.useCallback(() => {
    historyApi.list().then(setEntries).catch((e) => setError(errorMessage(e)))
  }, [])
  const loadWatches = React.useCallback(() => {
    watchesApi.list().then(setWatches).catch((e) => setError(errorMessage(e)))
  }, [])
  React.useEffect(() => {
    loadHistory()
    loadWatches()
  }, [loadHistory, loadWatches])
  const watchedSessions = React.useMemo(
    () => new Set((watches ?? []).map((w) => w.session).filter(Boolean)),
    [watches],
  )
  const groups = React.useMemo(() => {
    const m = new Map<string, HistoryEntry[]>()
    for (const e of entries ?? []) m.set(e.question || e.session, [...(m.get(e.question || e.session) ?? []), e])
    return [...m.entries()]
  }, [entries])
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <PageHeader title="筛选历史" onBack={onBack} />
      <PageBody wide>
        {error && <p className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
        <WatchesCard items={watches} onReload={loadWatches} onOpen={onOpen} onMerged={() => { loadHistory(); loadWatches() }} />
        {entries && groups.length === 0 && <Card><Empty title="暂无检索记录" /></Card>}
        {!entries && !error && <p className="text-sm text-muted-foreground">正在读取…</p>}
        {groups.map(([question, sessions]) => (
          <Card key={question}>
            <div className="border-b px-5 py-3">
              <h2 className="line-clamp-2 text-[15px] font-semibold">{question}</h2>
              <div className="mt-0.5 text-xs text-muted-foreground">{sessions.length} 个检索会话</div>
            </div>
            <ul className="divide-y">
              {sessions.map((s) => (
                <SessionRow
                  key={s.session}
                  entry={s}
                  watched={watchedSessions.has(s.session)}
                  onWatched={loadWatches}
                  onOpen={onOpen}
                  onDownloaded={onDownloaded}
                />
              ))}
            </ul>
          </Card>
        ))}
      </PageBody>
    </div>
  )
}

function SessionRow({ entry: s, watched, onWatched, onOpen, onDownloaded }: {
  entry: HistoryEntry; watched: boolean; onWatched: () => void; onOpen: (session: string) => void; onDownloaded: (job: string) => void
}) {
  const [open, setOpen] = React.useState(false)
  const [note, setNote] = React.useState<{ text: string; folder?: string; bad?: boolean } | null>(null)
  const exportAs = (format: "bibtex" | "ris" | "doi") =>
    historyApi.export(s.session, format).then((r) => {
      const folder = dirOf(r.file)
      setNote({ text: `已导出 ${r.count} 篇：${r.file}`, folder })
    }).catch((e) => setNote({ text: errorMessage(e), bad: true }))
  const watch = () =>
    watchesApi.add(s.session).then((w) => {
      onWatched()
      setNote({
        text: w.already_exists
          ? "该会话已在「定期追踪」中，请直接在上方卡片检查更新"
          : "已开启定期追踪，可在页面上方「定期追踪」卡片中检查新增文献",
      })
    }).catch((e) => setNote({ text: errorMessage(e), bad: true }))
  const download = () =>
    downloadsApi.start(s.selected.flatMap((p) => (p.doi ? [{ ...p, doi: p.doi }] : [])), s.question || s.session, s.session)
      .then((j) => onDownloaded(j.job)).catch((e) => setNote({ text: errorMessage(e), bad: true }))
  return (
    <li>
      <div className="flex items-center gap-4 px-5 py-3">
        <button type="button" onClick={() => setOpen((o) => !o)} disabled={!s.selected.length}
          className="flex min-w-0 flex-1 items-center gap-2 text-left disabled:cursor-default">
          {s.selected.length
            ? (open ? <ChevronDownIcon className="size-4 shrink-0 text-muted-foreground" /> : <ChevronRightIcon className="size-4 shrink-0 text-muted-foreground" />)
            : <span className="size-4 shrink-0" />}
          <span className="shrink-0 text-sm tabular-nums">{(s.created || s.updated).slice(0, 16)}</span>
          <span className="shrink-0 rounded border px-1.5 text-xs text-muted-foreground">{MODE[s.mode] ?? s.mode}</span>
          <span className="truncate text-xs text-muted-foreground">
            已评分 {s.items} · 高 {s.by_relevance["高"] ?? 0} · 中 {s.by_relevance["中"] ?? 0}
          </span>
        </button>
        <span className={cn("shrink-0 text-sm tabular-nums", s.selected.length ? "font-medium" : "text-muted-foreground")}>
          待下载 {s.selected.length} 篇
        </span>
        <Button size="sm" variant="ghost" onClick={() => onOpen(s.session)}>打开</Button>
      </div>
      {open && (
        <div className="space-y-3 border-t bg-canvas/60 px-5 py-3">
          <PrismaLine session={s.session} onNote={setNote} />
          <ol className="space-y-1.5">
            {s.selected.map((p, i) => (
              <li key={p.doi ?? p.title} className="flex gap-3 text-sm">
                <span className="w-6 shrink-0 pt-px text-right text-xs text-muted-foreground tabular-nums">{i + 1}</span>
                <div className="min-w-0">
                  <div className="line-clamp-2">{p.title}</div>
                  <div className="text-xs text-muted-foreground">
                    {[p.year, p.journal, p.journal_rank].filter(Boolean).join(" · ")}{p.doi ? ` · ${p.doi}` : ""}
                  </div>
                </div>
              </li>
            ))}
          </ol>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">导出</span>
            <Button size="sm" variant="outline" onClick={() => exportAs("bibtex")}>BibTeX</Button>
            <Button size="sm" variant="outline" onClick={() => exportAs("ris")}>RIS</Button>
            <Button size="sm" variant="outline" onClick={() => exportAs("doi")}>DOI 列表</Button>
            <Button size="sm" variant="outline" className="ml-auto" disabled={watched} onClick={watch}>
              {watched ? <><CheckIcon className="size-3.5" />已开启追踪</> : "开启定期追踪"}
            </Button>
            <Button size="sm" onClick={download}>加入下载</Button>
          </div>
          {note && (
            <p className={cn("flex items-center gap-2 text-xs", note.bad ? "text-destructive" : "text-muted-foreground")}>
              <span className="min-w-0 truncate" title={note.text}>{note.text}</span>
              {note.folder && (
                <button type="button" className="flex shrink-0 items-center gap-1 text-primary hover:underline"
                  onClick={() => downloadsApi.open(note.folder!).catch((e) => setNote({ text: `无法打开文件夹：${errorMessage(e)}`, bad: true }))}>
                  <FolderOpenIcon className="size-3.5" />打开文件夹
                </button>
              )}
            </p>
          )}
        </div>
      )}
    </li>
  )
}

function formatWatchQuery(raw: string): string {
  const parts = raw.split("|").map((p) => p.trim()).filter(Boolean)
  if (parts.length <= 1) return raw
  return `${parts.length} 组检索式 · ${parts.slice(0, 2).join(" | ")}${parts.length > 2 ? " …" : ""}`
}

/**
 * Saved searches (定期追踪): check for newly published papers and merge them
 * into the screening view for scoring and full abstract inspection.
 */
function WatchesCard({ items, onReload, onOpen, onMerged }: {
  items: Watch[] | null; onReload: () => void; onOpen: (session: string) => void; onMerged: () => void
}) {
  const [busy, setBusy] = React.useState<string | null>(null)
  const [progress, setProgress] = React.useState<WatchProgress | null>(null)
  const [elapsed, setElapsed] = React.useState(0)
  const [merging, setMerging] = React.useState<string | null>(null)
  const [previewOpen, setPreviewOpen] = React.useState<Record<string, boolean>>({})
  const [note, setNote] = React.useState<{ text: string; bad?: boolean; session?: string } | null>(null)

  React.useEffect(() => {
    if (!busy) {
      setProgress(null)
      setElapsed(0)
      return
    }
    const t0 = Date.now()
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - t0) / 1000)), 1000)
    const poll = () => watchesApi.progress(busy).then((p) => { if (p) setProgress(p) }).catch(() => {})
    poll()
    const poller = setInterval(poll, 800)
    return () => {
      clearInterval(timer)
      clearInterval(poller)
    }
  }, [busy])

  const check = (w: Watch) => {
    setBusy(w.id)
    setNote(null)
    watchesApi.check(w.id)
      .then((r) => {
        setNote({
          text: r.new.length
            ? `「${w.question || w.query}」新增 ${r.new.length} 篇文献，请点击「评分并前往筛选查看」`
            : "本次检查未发现新文献",
        })
        onReload()
      })
      .catch((e) => setNote({ text: errorMessage(e), bad: true }))
      .finally(() => setBusy(null))
  }
  const remove = (w: Watch) => {
    watchesApi.remove(w.id).then(onReload).catch((e) => setNote({ text: errorMessage(e), bad: true }))
  }
  const dismiss = (w: Watch) => {
    watchesApi.dismiss(w.id).then(onReload).catch((e) => setNote({ text: errorMessage(e), bad: true }))
  }
  const download = (w: Watch) => {
    const papers = (w.pending_new ?? []).filter((p) => p.doi).map((p) => ({ doi: p.doi as string, title: p.title, year: p.year, journal: p.journal }))
    if (!papers.length) return setNote({ text: "这些新文献没有 DOI，无法加入下载", bad: true })
    downloadsApi.start(papers, `追踪 · ${w.question || w.query}`)
      .then(() => setNote({ text: `${papers.length} 篇新文献已加入下载队列` }))
      .catch((e) => setNote({ text: errorMessage(e), bad: true }))
  }
  const merge = (w: Watch) => {
    const papers = w.pending_new ?? []
    if (!papers.length) return
    setMerging(w.id)
    watchesApi.merge(w.id, papers, true)
      .then((r) => {
        const msg = r.added > 0
          ? `已将 ${r.added} 篇新文献${r.scored ? "评分并" : ""}并入筛选会话${r.note ? `（${r.note}）` : ""}`
          : (r.note || "这些文献已在原筛选会话中")
        setNote({ text: msg, session: r.session || undefined })
        onMerged()
        if (r.session) onOpen(r.session)
      })
      .catch((e) => setNote({ text: errorMessage(e), bad: true }))
      .finally(() => setMerging(null))
  }
  if (!items?.length) return null
  return (
    <Card>
      <div className="flex items-center justify-between border-b px-5 py-3">
        <span className="text-sm font-medium">定期追踪</span>
        <span className="text-xs text-muted-foreground">发现新增文献后可一键评分并跳回筛选界面逐篇查看</span>
      </div>
      <ul className="divide-y">
        {items.map((w) => {
          const papers = w.pending_new ?? []
          const isChecking = busy === w.id
          const isPreview = Boolean(previewOpen[w.id])
          return (
            <li key={w.id} className="px-5 py-3">
              <div className="flex items-center gap-4">
                <div className="min-w-0 flex-1">
                  <div className="line-clamp-1 text-sm font-medium">{w.question || w.query}</div>
                  <div className="truncate text-xs text-muted-foreground" title={w.query}>
                    {formatWatchQuery(w.query)} · 已收录 {w.seen_count} 篇 · {w.checked ? `上次检查 ${w.checked.slice(0, 16)}` : "尚未检查"}
                    {w.checked && ` · 上次新增 ${w.last_new}`}
                  </div>
                </div>
                <Button size="sm" variant="outline" disabled={Boolean(busy)} onClick={() => check(w)}>
                  {isChecking ? <><LoaderIcon className="size-3.5 animate-spin" />检查中…</> : "检查更新"}
                </Button>
                <Button size="sm" variant="ghost" disabled={isChecking} onClick={() => remove(w)}>删除</Button>
              </div>
              {isChecking && (
                <div className="mt-2 flex items-center gap-2 text-xs text-primary">
                  <LoaderIcon className="size-3 animate-spin" />
                  <span>{progress?.text || "正在检索最新文献…"}</span>
                  <span className="tabular-nums text-muted-foreground">· 已耗时 {progress ? Math.round(progress.elapsed_s) : elapsed} s</span>
                </div>
              )}
              {papers.length > 0 && (
                <div className="mt-2.5 space-y-2 rounded-md border border-primary/25 bg-primary/5 px-3.5 py-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-xs font-medium text-foreground">
                      待处理新增文献 <span className="tabular-nums text-primary">{papers.length}</span> 篇
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => setPreviewOpen((prev) => ({ ...prev, [w.id]: !prev[w.id] }))}
                        className="px-1.5 text-xs text-muted-foreground hover:text-foreground hover:underline"
                      >
                        {isPreview ? "收起预览" : `预览前 ${Math.min(5, papers.length)} 篇`}
                      </button>
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => dismiss(w)}>忽略</Button>
                      <Button size="sm" variant="outline" className="h-7 px-2.5 text-xs" onClick={() => download(w)}>加入下载</Button>
                      <Button size="sm" className="h-7 px-3 text-xs" disabled={merging === w.id} onClick={() => merge(w)}>
                        {merging === w.id
                          ? <><LoaderIcon className="size-3 animate-spin" />正在评分并入…</>
                          : <>评分并前往筛选查看<ArrowRightIcon className="size-3" /></>}
                      </Button>
                    </div>
                  </div>
                  {isPreview && (
                    <ul className="space-y-1 border-t border-primary/15 pt-2">
                      {papers.slice(0, 5).map((p, i) => (
                        <li key={`${w.id}-${i}`} className="line-clamp-1 text-xs text-foreground">
                          · {p.title}
                          <span className="ml-2 text-muted-foreground">{[p.year, p.journal].filter(Boolean).join(" · ")}</span>
                        </li>
                      ))}
                      {papers.length > 5 && (
                        <li className="text-[11px] text-muted-foreground">其余 {papers.length - 5} 篇将在并入筛选后逐篇查看完整摘要与评分</li>
                      )}
                    </ul>
                  )}
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {note && (
        <p className={cn("flex items-center gap-2 border-t px-5 py-2 text-xs", note.bad ? "text-destructive" : "text-muted-foreground")}>
          <span>{note.text}</span>
          {note.session && (
            <button type="button" className="text-primary hover:underline" onClick={() => onOpen(note.session!)}>
              打开筛选页
            </button>
          )}
        </p>
      )}
    </Card>
  )
}

/** How the papers moved from search hits to picks, for the review's record. */
function PrismaLine({ session, onNote }: {
  session: string; onNote: (note: { text: string; folder?: string; bad?: boolean }) => void
}) {
  const [d, setD] = React.useState<PrismaSummary | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [guideOpen, setGuideOpen] = React.useState(false)
  const [dual, setDual] = React.useState<DualReviewReport | null>(null)
  const [arbitrating, setArbitrating] = React.useState<string | null>(null)
  const fileRef = React.useRef<HTMLInputElement | null>(null)

  React.useEffect(() => {
    historyApi.prisma(session).then(setD).catch((e) => setError(errorMessage(e)))
  }, [session])
  if (error) return <p className="text-xs text-destructive">{error}</p>
  if (!d) return <p className="text-xs text-muted-foreground">正在统计检索流程…</p>
  const counts: [string, number][] = [
    ["检索命中", d.identified],
    ["去重后", d.screened],
    ["纳入", d.included],
    ["排除", d.excluded],
    ["低相关未定", d.low_without_decision],
  ]
  const exportFlow = () =>
    historyApi.prismaExport(session).then((r) => {
      onNote({ text: `已导出检索流程：${r.file}`, folder: dirOf(r.file) })
    }).catch((e) => onNote({ text: errorMessage(e), bad: true }))
  const exportRepro = () =>
    historyApi.reproExport(session).then((r) => {
      onNote({ text: `已导出复现存档：${r.file}`, folder: dirOf(r.file) })
    }).catch((e) => onNote({ text: errorMessage(e), bad: true }))
  const exportBlind = () =>
    historyApi.blindReviewExport(session).then((r) => {
      onNote({ text: `已导出盲评包（${r.count} 篇）：${r.file}`, folder: dirOf(r.file) })
    }).catch((e) => onNote({ text: errorMessage(e), bad: true }))
  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ""
    if (!file) return
    try {
      const raw = await file.text()
      const res = await historyApi.compareDualReview(session, raw)
      setDual(res)
    } catch (err) {
      onNote({ text: errorMessage(err), bad: true })
    }
  }
  const arbitrate = async (item: DualReviewReport["disagreements"][number], decision: "selected" | "rejected") => {
    const key = item.doi || item.title
    setArbitrating(key)
    try {
      await api.decide(session, { doi: item.doi ?? undefined, title: item.title }, decision)
      setDual((prev) => prev ? {
        ...prev,
        disagreements: prev.disagreements.filter((x) => (x.doi || x.title) !== key),
      } : prev)
      onNote({ text: `已仲裁「${item.title.slice(0, 40)}」为${decision === "selected" ? "纳入" : "排除"}` })
    } catch (err) {
      onNote({ text: errorMessage(err), bad: true })
    } finally {
      setArbitrating(null)
    }
  }
  return (
    <div className="rounded-md border bg-background px-3 py-2 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="text-xs font-medium text-muted-foreground">检索流程</div>
          <button
            type="button"
            onClick={() => setGuideOpen((o) => !o)}
            className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground"
          >
            <HelpCircleIcon className="size-3" />
            <span>{guideOpen ? "收起说明" : "系统综述工具说明"}</span>
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={exportFlow}>导出流程</Button>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-xs">
              导出 PRISMA 检索筛选统计表（Markdown），写论文方法部分或流程图用
            </TooltipContent>
          </Tooltip>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={exportRepro}>复现存档</Button>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-xs">
              导出含检索式、日期、数据源、过滤条件与标准的 JSON 存档，作投稿补充材料或复现用
            </TooltipContent>
          </Tooltip>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={exportBlind}>导出盲评包</Button>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-xs">
              导出隐藏个人评分与结论的空白 JSON 包，发给合作者独立筛选
            </TooltipContent>
          </Tooltip>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" size="sm" className="h-6 px-2 text-xs" onClick={() => fileRef.current?.click()}>导入双人对比</Button>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-xs">
              导入合作者填好 decision 的盲评包 JSON，自动算一致率、Cohen&apos;s κ 并仲裁分歧
            </TooltipContent>
          </Tooltip>
          <input ref={fileRef} type="file" accept=".json" className="hidden" onChange={handleFile} />
        </div>
      </div>
      {guideOpen && (
        <div className="rounded-md border bg-muted/35 px-3 py-2 text-[11px] leading-relaxed text-muted-foreground">
          <div><strong className="text-foreground">1. 导出流程</strong>：生成 PRISMA 统计表（.md），可直接用于论文 Methods 与流程图。</div>
          <div><strong className="text-foreground">2. 复现存档</strong>：保存完整检索参数快照（.json），可作为投稿补充材料。</div>
          <div><strong className="text-foreground">3. 导出盲评包 → 4. 导入双人对比</strong>：导出无结论的盲评包发给第二位合作者填写 <code className="rounded bg-background px-1">&quot;decision&quot;: &quot;selected&quot;/&quot;rejected&quot;</code> 后再导回，自动计算一致率与 Cohen&apos;s κ 并逐条仲裁分歧。</div>
        </div>
      )}
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm tabular-nums">
        {counts.map(([label, n]) => (
          <span key={label} className="whitespace-nowrap">
            <span className="text-muted-foreground">{label}</span> {n}
          </span>
        ))}
      </div>
      {d.reasons.length > 0 && (
        <ul className="space-y-0.5 text-xs text-muted-foreground">
          {d.reasons.slice(0, 3).map((r) => (
            <li key={r.reason} className="truncate" title={r.reason}>{r.reason} × {r.count}</li>
          ))}
        </ul>
      )}
      {dual && (
        <div className="space-y-2 border-t pt-2 text-xs">
          <div className="flex flex-wrap items-center gap-3 tabular-nums">
            <span className="font-medium text-foreground">双人一致性</span>
            <span>对比 {dual.compared} 篇</span>
            <span>一致率 {dual.agreement_rate != null ? `${(dual.agreement_rate * 100).toFixed(1)}%` : "—"}</span>
            <span>Cohen&apos;s κ = {dual.kappa != null ? dual.kappa.toFixed(3) : "—"} ({dual.kappa_label})</span>
            <span className="text-muted-foreground">
              同纳 {dual.both_include} · 同排 {dual.both_exclude} · 分歧 {dual.disagreements.length}
            </span>
          </div>
          {dual.disagreements.length > 0 && (
            <ul className="max-h-48 space-y-1.5 overflow-y-auto">
              {dual.disagreements.map((it) => {
                const k = it.doi || it.title
                return (
                  <li key={k} className="flex items-center justify-between gap-2 rounded border px-2 py-1.5">
                    <div className="min-w-0">
                      <div className="truncate font-medium text-foreground">{it.title}</div>
                      <div className="text-[11px] text-muted-foreground">
                        评审 1：{it.r1_decision === "selected" ? "纳入" : "排除"} · 评审 2：{it.r2_decision === "selected" ? "纳入" : "排除"}
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-1">
                      <Button size="sm" variant="outline" className="h-6 px-2 text-[11px]"
                        disabled={arbitrating === k} onClick={() => arbitrate(it, "selected")}>保留纳入</Button>
                      <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]"
                        disabled={arbitrating === k} onClick={() => arbitrate(it, "rejected")}>最终排除</Button>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
