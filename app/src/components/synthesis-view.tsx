import * as React from "react"
import {
  ArrowUpDownIcon,
  CheckCircle2Icon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CopyIcon,
  DownloadIcon,
  ExternalLinkIcon,
  FileTextIcon,
  LoaderIcon,
  PlusIcon,
  RotateCcwIcon,
  SlidersHorizontalIcon,
  SparklesIcon,
  Trash2Icon,
  XIcon,
} from "lucide-react"

import { CitationCheckerPanel } from "@/components/citation-checker-panel"
import { Card, PageBody, PageHeader } from "@/components/page"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import {
  downloadsApi,
  errorMessage,
  synthesisApi,
  type PageEvidence,
  type SessionListEntry,
  type SynthesisCellProvenance,
  type SynthesisColumn,
  type SynthesisDraft,
  type SynthesisOverview,
  type SynthesisRow,
} from "@/lib/api"
import { cn } from "@/lib/utils"

function triggerDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement("a")
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

function HighlightedPageText({ text, start, end }: { text: string; start: number; end: number }) {
  const markRef = React.useRef<HTMLElement | null>(null)
  React.useEffect(() => {
    markRef.current?.scrollIntoView({ block: "center", behavior: "smooth" })
  }, [text, start, end])

  if (!text) {
    return <p className="text-xs text-muted-foreground">这一页没有可提取的文本内容。</p>
  }
  if (start < 0 || end <= start || end > text.length) {
    return <pre className="font-sans text-xs leading-relaxed whitespace-pre-wrap text-foreground/90">{text}</pre>
  }
  const before = text.slice(0, start)
  const hit = text.slice(start, end)
  const after = text.slice(end)
  return (
    <pre className="font-sans text-xs leading-relaxed whitespace-pre-wrap text-foreground/90">
      {before}
      <mark ref={markRef} className="rounded bg-amber-300/60 px-0.5 text-foreground dark:bg-amber-500/35">
        {hit}
      </mark>
      {after}
    </pre>
  )
}

export function SynthesisPage({
  sessions,
  initialSession,
  onGoDownload,
}: {
  sessions: SessionListEntry[]
  initialSession: string | null
  onGoDownload: () => void
}) {
  const [sessionId, setSessionId] = React.useState<string>(() => initialSession || sessions[0]?.session || "")
  const [tab, setTab] = React.useState<"matrix" | "citations">("matrix")
  const [overview, setOverview] = React.useState<SynthesisOverview | null>(null)
  const [loading, setLoading] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  const [schema, setSchema] = React.useState<SynthesisColumn[]>([])
  const [showSchema, setShowSchema] = React.useState(false)
  const [showPapers, setShowPapers] = React.useState(false)
  const [selectedDois, setSelectedDois] = React.useState<string[]>([])
  const [newColKey, setNewColKey] = React.useState("")
  const [newColUnit, setNewColUnit] = React.useState("")
  const [newColDesc, setNewColDesc] = React.useState("")

  const [activeCell, setActiveCell] = React.useState<{
    row: SynthesisRow
    col: string
    prov?: SynthesisCellProvenance
  } | null>(null)
  const [evidence, setEvidence] = React.useState<PageEvidence | null>(null)
  const [evidenceLoading, setEvidenceLoading] = React.useState(false)
  const [evidenceError, setEvidenceError] = React.useState<string | null>(null)
  const [exportNotice, setExportNotice] = React.useState<string | null>(null)
  const [tableQuery, setTableQuery] = React.useState("")
  const [sortCol, setSortCol] = React.useState<string | null>(null)
  const [sortDir, setSortDir] = React.useState<"asc" | "desc">("asc")
  const [copiedMd, setCopiedMd] = React.useState(false)
  const copyMdTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null)
  const [draftOpen, setDraftOpen] = React.useState(false)
  const [draftFocus, setDraftFocus] = React.useState("")
  const [draftStyle, setDraftStyle] = React.useState<"comparison" | "related_work">("comparison")
  const [draftLang, setDraftLang] = React.useState<"zh" | "en">("zh")
  const [draftBusy, setDraftBusy] = React.useState(false)
  const [draftError, setDraftError] = React.useState<string | null>(null)
  const [draftData, setDraftData] = React.useState<SynthesisDraft | null>(null)
  const [copiedDraft, setCopiedDraft] = React.useState(false)
  const [incomingDraft, setIncomingDraft] = React.useState<{ text: string; nonce: number } | null>(null)
  const copyDraftTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null)

  React.useEffect(() => () => {
    if (copyMdTimer.current) clearTimeout(copyMdTimer.current)
    if (copyDraftTimer.current) clearTimeout(copyDraftTimer.current)
  }, [])

  React.useEffect(() => {
    if (!sessionId && sessions.length > 0) {
      setSessionId(initialSession || sessions[0].session)
    }
  }, [sessions, initialSession, sessionId])

  const loadOverview = React.useCallback(async (sid: string, keepSelection = false) => {
    if (!sid) return
    setLoading(true)
    setError(null)
    try {
      const data = await synthesisApi.get(sid)
      setOverview(data)
      if (!keepSelection) {
        const savedSchema = data.saved?.schema_def
        setSchema(savedSchema && savedSchema.length > 0 ? savedSchema : data.default_schema)
        const avail = data.papers.filter((p) => p.pdf_exists)
        const preferred = avail.filter((p) => p.decision === "selected" || p.relevance === "高" || p.relevance === "中")
        setSelectedDois((preferred.length > 0 ? preferred : avail).map((p) => p.doi).filter(Boolean))
        setDraftData(data.saved?.draft ?? null)
        setDraftError(null)
      }
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setLoading(false)
    }
  }, [])

  React.useEffect(() => {
    if (sessionId) {
      setActiveCell(null)
      setEvidence(null)
      void loadOverview(sessionId, false)
    }
  }, [sessionId, loadOverview])

  const isRunning = overview?.running?.state === "running" || overview?.running?.state === "cancelling"

  React.useEffect(() => {
    if (!sessionId || !isRunning) return
    const timer = window.setInterval(() => {
      void loadOverview(sessionId, true)
    }, 1000)
    return () => window.clearInterval(timer)
  }, [sessionId, isRunning, loadOverview])

  const loadEvidencePage = React.useCallback(async (pdfPath: string, page: number, quote: string) => {
    if (!pdfPath) return
    setEvidenceLoading(true)
    setEvidenceError(null)
    try {
      const res = await synthesisApi.pageEvidence({ pdf_path: pdfPath, page, quote })
      setEvidence(res)
    } catch (e) {
      setEvidenceError(errorMessage(e))
    } finally {
      setEvidenceLoading(false)
    }
  }, [])

  const openCellEvidence = (row: SynthesisRow, col: string) => {
    const prov = row.provenance?.[col]
    setActiveCell({ row, col, prov })
    if (!row.pdf_path) {
      setEvidence(null)
      setEvidenceError("无法定位原文：此文献没有本地 PDF。")
      return
    }
    const targetPage = prov?.pages?.[0] || row.cited_pages?.[0] || 1
    void loadEvidencePage(row.pdf_path, targetPage, prov?.quote || "")
  }

  const startRun = async () => {
    if (!sessionId) return
    setError(null)
    try {
      const st = await synthesisApi.start(sessionId, {
        schema,
        dois: selectedDois.length > 0 ? selectedDois : undefined,
      })
      setOverview((prev) => (prev ? { ...prev, running: st } : prev))
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  const cancelRun = async () => {
    if (!sessionId) return
    try {
      const st = await synthesisApi.cancel(sessionId)
      setOverview((prev) => (prev ? { ...prev, running: st } : prev))
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  const addSchemaColumn = () => {
    const key = newColKey.trim()
    if (!key) return
    if (schema.some((c) => c.key === key)) {
      setError(`字段「${key}」已存在`)
      return
    }
    const next = [...schema]
    const notesIdx = next.findIndex((c) => c.key === "备注")
    const col: SynthesisColumn = {
      key,
      label: key,
      unit: newColUnit.trim(),
      description: newColDesc.trim(),
    }
    if (notesIdx >= 0) {
      next.splice(notesIdx, 0, col)
    } else {
      next.push(col)
    }
    setSchema(next)
    setNewColKey("")
    setNewColUnit("")
    setNewColDesc("")
  }

  const removeSchemaColumn = (key: string) => {
    if (key === "文献（作者年份）" || key === "备注") return
    setSchema((prev) => prev.filter((c) => c.key !== key))
  }

  const handleExport = async (fmt: "markdown" | "csv" | "json") => {
    if (!sessionId) return
    setExportNotice(null)
    try {
      const res = await synthesisApi.exportTable(sessionId, fmt)
      const mime = fmt === "csv"
        ? "text/csv;charset=utf-8"
        : fmt === "json"
          ? "application/json;charset=utf-8"
          : "text/markdown;charset=utf-8"
      triggerDownload(res.filename, res.content, mime)
      setExportNotice(`已导出 ${res.filename}`)
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  const handleCopyMarkdown = async () => {
    if (!sessionId) return
    setExportNotice(null)
    try {
      const res = await synthesisApi.exportTable(sessionId, "markdown")
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(res.content)
      } else {
        const ta = document.createElement("textarea")
        ta.value = res.content
        ta.style.position = "fixed"
        ta.style.opacity = "0"
        document.body.appendChild(ta)
        ta.select()
        document.execCommand("copy")
        document.body.removeChild(ta)
      }
      setCopiedMd(true)
      if (copyMdTimer.current) clearTimeout(copyMdTimer.current)
      copyMdTimer.current = setTimeout(() => setCopiedMd(false), 1800)
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  // Keyboard support for the evidence drawer: Esc closes it, ← / → flips PDF pages.
  React.useEffect(() => {
    if (!activeCell) return
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (t.closest("input, textarea, select, [contenteditable=true]")) return
      if (e.key === "Escape") {
        e.preventDefault()
        setActiveCell(null)
      } else if (e.key === "ArrowLeft" && evidence && evidence.page > 1 && !evidenceLoading) {
        e.preventDefault()
        void loadEvidencePage(evidence.pdf_path, evidence.page - 1, activeCell.prov?.quote || "")
      } else if (e.key === "ArrowRight" && evidence && evidence.page < evidence.total_pages && !evidenceLoading) {
        e.preventDefault()
        void loadEvidencePage(evidence.pdf_path, evidence.page + 1, activeCell.prov?.quote || "")
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [activeCell, evidence, evidenceLoading, loadEvidencePage])

  const handleGenerateDraft = async () => {
    if (!sessionId || draftBusy) return
    setDraftBusy(true)
    setDraftError(null)
    try {
      const res = await synthesisApi.draft(sessionId, {
        focus: draftFocus.trim() || undefined,
        style: draftStyle,
        language: draftLang,
      })
      setDraftData(res)
      setDraftOpen(true)
    } catch (e) {
      setDraftError(errorMessage(e))
    } finally {
      setDraftBusy(false)
    }
  }

  const handleCopyDraft = async () => {
    if (!draftData?.draft) return
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(draftData.draft)
      } else {
        const ta = document.createElement("textarea")
        ta.value = draftData.draft
        ta.style.position = "fixed"
        ta.style.opacity = "0"
        document.body.appendChild(ta)
        ta.select()
        document.execCommand("copy")
        document.body.removeChild(ta)
      }
      setCopiedDraft(true)
      if (copyDraftTimer.current) clearTimeout(copyDraftTimer.current)
      copyDraftTimer.current = setTimeout(() => setCopiedDraft(false), 1800)
    } catch (e) {
      setDraftError(errorMessage(e))
    }
  }

  const handleSendDraftToCitations = () => {
    if (!draftData?.draft) return
    setIncomingDraft({ text: draftData.draft, nonce: Date.now() })
    setTab("citations")
  }

  const saved = overview?.saved
  const availablePapers = overview?.papers.filter((p) => p.pdf_exists) ?? []
  const columns = saved?.columns ?? schema.map((c) => c.key)

  const toggleSort = (col: string) => {
    if (sortCol !== col) {
      setSortCol(col)
      setSortDir("asc")
    } else if (sortDir === "asc") {
      setSortDir("desc")
    } else {
      setSortCol(null)
    }
  }

  const displayedRows = React.useMemo(() => {
    const rows = saved?.rows ?? []
    const q = tableQuery.trim().toLowerCase()
    const filtered = q
      ? rows.filter((r) =>
          (r.doi || "").toLowerCase().includes(q) ||
          columns.some((c) => String(r.cells[c] ?? "").toLowerCase().includes(q)),
        )
      : rows
    if (!sortCol) return filtered
    const numOf = (raw: string): number | null => {
      const m = /-?\d+(?:\.\d+)?/.exec(raw)
      return m ? Number(m[0]) : null
    }
    const copy = [...filtered]
    copy.sort((a, b) => {
      const av = String(a.cells[sortCol] ?? "")
      const bv = String(b.cells[sortCol] ?? "")
      const aMissing = !av || av === "文中未见"
      const bMissing = !bv || bv === "文中未见"
      if (aMissing !== bMissing) return aMissing ? 1 : -1
      const an = numOf(av)
      const bn = numOf(bv)
      const cmp = an !== null && bn !== null ? an - bn : av.localeCompare(bv, "zh-CN")
      return sortDir === "asc" ? cmp : -cmp
    })
    return copy
  }, [saved, tableQuery, columns, sortCol, sortDir])

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <PageHeader title="分析归纳">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-md border border-border bg-muted/40 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setTab("matrix")}
              className={`rounded-sm px-2.5 py-1 font-medium transition-colors ${
                tab === "matrix" ? "bg-background text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground"
              }`}
            >
              文献对比表
            </button>
            <button
              type="button"
              onClick={() => setTab("citations")}
              className={`rounded-sm px-2.5 py-1 font-medium transition-colors ${
                tab === "citations" ? "bg-background text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground"
              }`}
            >
              引用核查
            </button>
          </div>
          {sessions.length > 0 && (
            <Select value={sessionId} onValueChange={setSessionId}>
              <SelectTrigger className="h-8 w-64 text-xs">
                <SelectValue placeholder="选择检索会话" />
              </SelectTrigger>
              <SelectContent>
                {sessions.map((s) => (
                  <SelectItem key={s.session} value={s.session}>
                    {s.question || s.session}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          {tab === "matrix" && (
            <>
              <Button type="button" size="sm" variant="outline" onClick={() => setShowSchema((v) => !v)}>
                <SlidersHorizontalIcon className="mr-1.5 size-3.5" />
                自定义列（{schema.length}）
              </Button>
              <Button type="button" size="sm" variant="outline" onClick={() => setShowPapers((v) => !v)}>
                <FileTextIcon className="mr-1.5 size-3.5" />
                待抽文献（{selectedDois.length}/{availablePapers.length}）
              </Button>
              {isRunning ? (
                <Button type="button" size="sm" variant="destructive" onClick={() => void cancelRun()}>
                  <LoaderIcon className="mr-1.5 size-3.5 animate-spin" />
                  取消抽取（{overview?.running?.done ?? 0}/{overview?.running?.total ?? 0}）
                </Button>
              ) : (
                <Button type="button" size="sm" disabled={!sessionId || availablePapers.length === 0} onClick={() => void startRun()}>
                  <SparklesIcon className="mr-1.5 size-3.5" />
                  {saved ? "重新抽取" : "开始抽取"}
                </Button>
              )}
            </>
          )}
        </div>
      </PageHeader>

      <PageBody wide className="max-w-7xl space-y-4">
        {tab === "citations" ? (
          <CitationCheckerPanel
            sessionId={sessionId}
            availablePdfCount={availablePapers.length}
            incomingDraft={incomingDraft}
          />
        ) : (
          <>
        {error && (
          <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-2.5 text-xs text-destructive">
            {error}
          </div>
        )}

        {exportNotice && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-700 dark:text-emerald-300">
            {exportNotice}
          </div>
        )}

        {overview?.running && (isRunning || overview.running.state === "error") && (
          <Card className="space-y-2 p-4 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium text-foreground">
                {overview.running.state === "error"
                  ? `抽取失败：${overview.running.error || "未知错误"}`
                  : `正在并发抽取：已完成 ${overview.running.done} / ${overview.running.total} 篇${overview.running.current ? `（最近：${overview.running.current}）` : ""}`}
              </span>
              <span className="tabular-nums text-muted-foreground">
                成功 {overview.running.succeeded} · 失败 {overview.running.failed}
              </span>
            </div>
            {isRunning && (
              <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary transition-[width]"
                  style={{ width: `${(overview.running.done / Math.max(1, overview.running.total)) * 100}%` }}
                />
              </div>
            )}
          </Card>
        )}

        {showSchema && (
          <Card className="space-y-3 p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-sm font-medium text-foreground">对比表 Schema（先对齐列与单位，再批量抽取）</div>
                <p className="text-muted-foreground">文中无依据的字段会统一标注「文中未见」，并自动附带原文逐字摘录与页码。</p>
              </div>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 text-xs"
                onClick={() => overview && setSchema(overview.default_schema)}
              >
                <RotateCcwIcon className="mr-1 size-3" />恢复默认 6 列模板
              </Button>
            </div>
            <div className="flex flex-wrap gap-2">
              {schema.map((col) => {
                const locked = col.key === "文献（作者年份）" || col.key === "备注"
                return (
                  <div key={col.key} className="inline-flex items-center gap-1.5 rounded-md border bg-muted/30 px-2.5 py-1">
                    <span className="font-medium text-foreground">{col.key}</span>
                    {col.unit && <span className="text-muted-foreground">[{col.unit}]</span>}
                    {!locked && (
                      <button
                        type="button"
                        aria-label={`移除 ${col.key}`}
                        onClick={() => removeSchemaColumn(col.key)}
                        className="text-muted-foreground hover:text-destructive"
                      >
                        <Trash2Icon className="size-3" />
                      </button>
                    )}
                  </div>
                )
              })}
            </div>
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Input
                value={newColKey}
                onChange={(e) => setNewColKey(e.target.value)}
                placeholder="新增列名（如：循环稳定性）"
                className="h-8 w-48 text-xs"
              />
              <Input
                value={newColUnit}
                onChange={(e) => setNewColUnit(e.target.value)}
                placeholder="单位要求（可选，如：%）"
                className="h-8 w-40 text-xs"
              />
              <Input
                value={newColDesc}
                onChange={(e) => setNewColDesc(e.target.value)}
                placeholder="抽取说明（可选）"
                className="h-8 min-w-52 flex-1 text-xs"
              />
              <Button type="button" size="sm" variant="outline" onClick={addSchemaColumn}>
                <PlusIcon className="mr-1 size-3.5" />添加列
              </Button>
            </div>
          </Card>
        )}

        {showPapers && overview && (
          <Card className="space-y-2.5 p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-medium text-foreground">
                选择待抽取文献（共 {overview.papers.length} 篇，已下载 PDF {availablePapers.length} 篇）
              </span>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 text-xs"
                  onClick={() => setSelectedDois(availablePapers.map((p) => p.doi).filter(Boolean))}
                >
                  全选已下载
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 text-xs"
                  onClick={() =>
                    setSelectedDois(
                      availablePapers.filter((p) => p.relevance === "高").map((p) => p.doi).filter(Boolean),
                    )
                  }
                >
                  仅选「高」相关
                </Button>
              </div>
            </div>
            <div className="max-h-56 divide-y overflow-y-auto rounded-md border">
              {overview.papers.map((p) => {
                const checked = Boolean(p.doi && selectedDois.includes(p.doi))
                return (
                  <label
                    key={`${p.doi}-${p.title}`}
                    className={cn(
                      "flex items-center gap-3 px-3 py-2",
                      p.pdf_exists ? "cursor-pointer hover:bg-accent/40" : "opacity-55",
                    )}
                  >
                    <input
                      type="checkbox"
                      disabled={!p.pdf_exists || !p.doi}
                      checked={checked}
                      onChange={() =>
                        setSelectedDois((prev) =>
                          checked ? prev.filter((d) => d !== p.doi) : [...prev, p.doi],
                        )
                      }
                    />
                    <span className="shrink-0 rounded bg-muted px-1.5 py-0.5 text-[11px]">{p.relevance || "未评"}</span>
                    <span className="min-w-0 flex-1 truncate font-medium text-foreground">{p.title || p.label}</span>
                    <span className="shrink-0 text-[11px] text-muted-foreground">
                      {p.pdf_exists ? "已下载 PDF" : "未下载"}
                    </span>
                  </label>
                )
              })}
            </div>
          </Card>
        )}

        {!loading && overview && availablePapers.length === 0 && !saved && (
          <Card className="flex flex-col items-start gap-3 p-6 text-sm">
            <div className="font-medium text-foreground">当前会话还没有已下载的 PDF</div>
            <p className="text-xs text-muted-foreground">
              分析归纳基于本地已下载的文献 PDF 提取数据并定位页码。可先在「下载」中获取高相关文献全文。
            </p>
            <Button type="button" size="sm" onClick={onGoDownload}>前往下载</Button>
          </Card>
        )}

        {saved && (
          <div className={cn("grid gap-4", activeCell ? "lg:grid-cols-[minmax(0,1.45fr)_minmax(340px,1fr)]" : "grid-cols-1")}>
            <Card className="min-w-0 overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3 text-xs">
                <div className="flex flex-wrap items-center gap-2 text-muted-foreground">
                  <span className="font-medium text-foreground">结构化对比表</span>
                  <span>·</span>
                  <span>
                    {tableQuery.trim()
                      ? `显示 ${displayedRows.length} / ${saved.rows.length} 篇`
                      : `成功 ${saved.stats.succeeded} / ${saved.stats.total} 篇`}
                  </span>
                  {saved.stats.irrelevant > 0 && <span>· 无关 {saved.stats.irrelevant} 篇</span>}
                  {saved.updated && <span>· 更新于 {saved.updated}</span>}
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <div className="relative">
                    <Input
                      value={tableQuery}
                      onChange={(e) => setTableQuery(e.target.value)}
                      placeholder="搜索表内内容"
                      aria-label="搜索对比表"
                      className={cn("h-7 w-40 text-xs", tableQuery && "pr-6")}
                    />
                    {tableQuery && (
                      <button
                        type="button"
                        aria-label="清空表内搜索"
                        onClick={() => setTableQuery("")}
                        className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                      >
                        <XIcon className="size-3" />
                      </button>
                    )}
                  </div>
                  <Button type="button" size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => void handleCopyMarkdown()}>
                    {copiedMd ? <><CheckIcon className="mr-1 size-3 text-emerald-600 dark:text-emerald-400" />已复制</> : <><CopyIcon className="mr-1 size-3" />复制 Markdown</>}
                  </Button>
                  <Button type="button" size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => void handleExport("markdown")}>
                    <DownloadIcon className="mr-1 size-3" />Markdown
                  </Button>
                  <Button type="button" size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => void handleExport("csv")}>
                    <DownloadIcon className="mr-1 size-3" />CSV
                  </Button>
                  <Button type="button" size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => void handleExport("json")}>
                    <DownloadIcon className="mr-1 size-3" />JSON
                  </Button>
                  {saved.stats.succeeded > 0 && (
                    <Button
                      type="button"
                      size="sm"
                      variant={draftOpen ? "default" : "outline"}
                      className="h-7 px-2.5 text-xs"
                      onClick={() => setDraftOpen((v) => !v)}
                    >
                      <SparklesIcon className="mr-1 size-3" />
                      {draftData ? "对比小结" : "生成对比小结"}
                    </Button>
                  )}
                </div>
              </div>
              {draftOpen && saved.stats.succeeded > 0 && (
                <div className="space-y-3 border-b bg-muted/20 px-4 py-3 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <Select value={draftStyle} onValueChange={(v) => setDraftStyle(v as "comparison" | "related_work")}>
                      <SelectTrigger className="h-7 w-36 text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="comparison">对比小结</SelectItem>
                        <SelectItem value="related_work">Related Work 段落</SelectItem>
                      </SelectContent>
                    </Select>
                    <Select value={draftLang} onValueChange={(v) => setDraftLang(v as "zh" | "en")}>
                      <SelectTrigger className="h-7 w-24 text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="zh">中文</SelectItem>
                        <SelectItem value="en">English</SelectItem>
                      </SelectContent>
                    </Select>
                    <Input
                      value={draftFocus}
                      onChange={(e) => setDraftFocus(e.target.value)}
                      placeholder="聚焦方向（可选），如：工艺参数差异与研究空白"
                      className="h-7 min-w-52 flex-1 text-xs"
                    />
                    <Button
                      type="button"
                      size="sm"
                      className="h-7 px-3 text-xs"
                      disabled={draftBusy}
                      onClick={() => void handleGenerateDraft()}
                    >
                      {draftBusy
                        ? <><LoaderIcon className="mr-1 size-3 animate-spin" />正在生成…</>
                        : draftData ? "重新生成" : "生成草稿"}
                    </Button>
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="ghost"
                      aria-label="收起对比小结"
                      onClick={() => setDraftOpen(false)}
                      className="size-7 text-muted-foreground hover:text-foreground"
                    >
                      <XIcon className="size-3.5" />
                    </Button>
                  </div>
                  {draftError && (
                    <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-destructive">
                      {draftError}
                    </div>
                  )}
                  {draftData && (
                    <div className="space-y-2 rounded-md border bg-background p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground">
                        <span>
                          基于 {draftData.papers_used} 篇文献 · {draftData.references_count} 条参考文献
                          {draftData.usage?.cost_text ? ` · ${draftData.usage.cost_text}` : ""}
                          {draftData.updated ? ` · ${draftData.updated}` : ""}
                        </span>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Button type="button" size="sm" variant="outline" className="h-6 px-2 text-xs" onClick={() => void handleCopyDraft()}>
                            {copiedDraft ? <><CheckIcon className="mr-1 size-3 text-emerald-600 dark:text-emerald-400" />已复制</> : <><CopyIcon className="mr-1 size-3" />复制 Markdown</>}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            className="h-6 px-2 text-xs"
                            onClick={() => triggerDownload(`${sessionId}-draft.md`, draftData.draft, "text/markdown;charset=utf-8")}
                          >
                            <DownloadIcon className="mr-1 size-3" />导出 .md
                          </Button>
                          <Button type="button" size="sm" className="h-6 px-2.5 text-xs" onClick={handleSendDraftToCitations}>
                            送入引用核查
                          </Button>
                        </div>
                      </div>
                      <pre className="max-h-72 overflow-y-auto font-sans text-xs leading-relaxed whitespace-pre-wrap text-foreground/90">
                        {draftData.draft}
                      </pre>
                    </div>
                  )}
                </div>
              )}

              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b bg-muted/40 text-muted-foreground">
                      {columns.map((col) => (
                        <th key={col} className="px-3 py-2.5 font-medium whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => toggleSort(col)}
                            className={cn(
                              "inline-flex items-center gap-1 hover:text-foreground",
                              sortCol === col && "text-primary",
                            )}
                            title={sortCol === col ? `当前按此列${sortDir === "asc" ? "升序" : "降序"}排列，选择切换` : "按此列排序"}
                          >
                            <span>{col}</span>
                            <ArrowUpDownIcon className="size-3 opacity-60" />
                          </button>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {displayedRows.map((row, idx) => (
                      <tr key={`${row.doi}-${idx}`} className={cn(!row.relevant && "bg-amber-500/5")}>
                        {columns.map((col) => {
                          const val = row.cells[col] ?? "文中未见"
                          const prov = row.provenance?.[col]
                          const isSelected = activeCell?.row === row && activeCell?.col === col
                          const isClickable = col !== "文献（作者年份）" && Boolean(row.pdf_path)
                          return (
                            <td
                              key={col}
                              onClick={() => {
                                if (isClickable) openCellEvidence(row, col)
                              }}
                              className={cn(
                                "max-w-xs px-3 py-2.5 align-top leading-relaxed",
                                isClickable && "cursor-pointer hover:bg-primary/5",
                                isSelected && "bg-primary/10 ring-1 ring-inset ring-primary/40",
                              )}
                            >
                              <div className="space-y-1">
                                <div className={cn(val === "文中未见" ? "text-muted-foreground" : "text-foreground")}>
                                  {val}
                                </div>
                                {col === "文献（作者年份）" &&
                                  ((row.si_files && row.si_files.length > 0) ||
                                    (row.captions_count !== undefined && row.captions_count > 0)) && (
                                    <div className="flex flex-wrap items-center gap-1 pt-0.5">
                                      {row.si_files && row.si_files.length > 0 && (
                                        <span
                                          title={`已关联补充材料：${row.si_files.join("、")}`}
                                          className="inline-flex items-center rounded border border-border bg-muted/60 px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground"
                                        >
                                          SI {row.si_files.length}
                                        </span>
                                      )}
                                      {row.captions_count !== undefined && row.captions_count > 0 && (
                                        <span
                                          title={`已提取 ${row.captions_count} 条图注或表注`}
                                          className="inline-flex items-center rounded border border-border bg-muted/60 px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground"
                                        >
                                          图表 {row.captions_count}
                                        </span>
                                      )}
                                    </div>
                                  )}
                                {prov && (prov.coord || prov.verified) && (
                                  <div className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
                                    {prov.verified && (
                                      <CheckCircle2Icon className="size-3 text-emerald-600 dark:text-emerald-400" />
                                    )}
                                    {prov.coord && <span className="font-mono text-primary">{prov.coord}</span>}
                                  </div>
                                )}
                              </div>
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {saved.failures.length > 0 && (
                <div className="border-t bg-muted/20 px-4 py-3 text-xs">
                  <div className="mb-1 font-medium text-foreground">未能抽取的文献（{saved.failures.length}）</div>
                  <ul className="space-y-0.5 text-muted-foreground">
                    {saved.failures.map((f, i) => (
                      <li key={i}>{f.label || f.doi || "未知文献"}：{f.error}</li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>

            {activeCell && (
              <Card className="flex max-h-[72vh] flex-col overflow-hidden">
                <div className="flex items-start justify-between gap-2 border-b px-4 py-3">
                  <div className="min-w-0 space-y-0.5">
                    <div className="text-xs font-medium text-primary">{activeCell.col} · 原文溯源</div>
                    <div className="truncate text-sm font-semibold text-foreground">
                      {activeCell.row.cells["文献（作者年份）"] || activeCell.row.doi}
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-label="关闭溯源面板"
                    title="关闭（Esc） · 翻页（← / →）"
                    onClick={() => setActiveCell(null)}
                    className="rounded p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
                  >
                    <XIcon className="size-4" />
                  </button>
                </div>

                <div className="space-y-2 border-b bg-muted/25 px-4 py-3 text-xs">
                  {activeCell.prov?.quote ? (
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 text-muted-foreground">
                        <span>原文摘录</span>
                        {activeCell.prov.verified && (
                          <span className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-400">
                            <CheckCircle2Icon className="size-3" />原文精确匹配
                          </span>
                        )}
                        {activeCell.prov.si_source && (
                          <span
                            title={`摘录自补充材料：${activeCell.prov.si_source}`}
                            className="inline-flex max-w-[180px] items-center truncate rounded border border-border bg-background px-1.5 py-0.5 text-[11px] text-foreground/80"
                          >
                            补充材料：{activeCell.prov.si_source}
                          </span>
                        )}
                      </div>
                      <blockquote className="rounded border-l-2 border-primary/60 bg-background px-2.5 py-1.5 text-foreground/90">
                        {activeCell.prov.quote}
                      </blockquote>
                    </div>
                  ) : (
                    <p className="text-muted-foreground">此格未附带逐字摘录，可在下方翻页核对 PDF 原文。</p>
                  )}

                  {activeCell.row.si_files && activeCell.row.si_files.length > 0 && (
                    <p
                      title={`已关联补充材料：${activeCell.row.si_files.join("、")}`}
                      className="truncate text-[11px] text-muted-foreground"
                    >
                      已关联补充材料：{activeCell.row.si_files.join("、")}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex items-center gap-1.5">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="h-7 px-2 text-xs"
                        disabled={!evidence || evidence.page <= 1 || evidenceLoading}
                        onClick={() =>
                          evidence && void loadEvidencePage(evidence.pdf_path, evidence.page - 1, activeCell.prov?.quote || "")
                        }
                      >
                        <ChevronLeftIcon className="size-3.5" />上一页
                      </Button>
                      <span className="px-1 font-mono text-muted-foreground tabular-nums">
                        {evidence ? `第 ${evidence.page} / ${evidence.total_pages} 页` : "—"}
                      </span>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="h-7 px-2 text-xs"
                        disabled={!evidence || evidence.page >= evidence.total_pages || evidenceLoading}
                        onClick={() =>
                          evidence && void loadEvidencePage(evidence.pdf_path, evidence.page + 1, activeCell.prov?.quote || "")
                        }
                      >
                        下一页<ChevronRightIcon className="size-3.5" />
                      </Button>
                    </div>
                    {activeCell.row.pdf_path && (
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        className="h-7 px-2 text-xs"
                        onClick={() => void downloadsApi.open(activeCell.row.pdf_path)}
                      >
                        <ExternalLinkIcon className="mr-1 size-3" />打开 PDF
                      </Button>
                    )}
                  </div>
                </div>

                <div className="scrollable min-h-0 flex-1 overflow-y-auto p-4">
                  {evidenceLoading ? (
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <LoaderIcon className="size-3.5 animate-spin" />正在读取原文页…
                    </div>
                  ) : evidenceError ? (
                    <p className="text-xs text-destructive">{evidenceError}</p>
                  ) : evidence ? (
                    <HighlightedPageText
                      text={evidence.text}
                      start={evidence.match_start}
                      end={evidence.match_end}
                    />
                  ) : null}
                </div>
              </Card>
            )}
          </div>
        )}
          </>
        )}
      </PageBody>
    </div>
  )
}
