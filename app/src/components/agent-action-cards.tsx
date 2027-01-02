import * as React from "react"
import {
  CheckCircle2Icon,
  LoaderIcon,
  XCircleIcon,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  agentChatApi,
  errorMessage,
  type AgentActionCard,
} from "@/lib/api"
import { cn } from "@/lib/utils"

const STATUS_META: Record<AgentActionCard["status"], { label: string; className: string }> = {
  pending: { label: "待确认", className: "bg-amber-500/15 text-amber-700 dark:text-amber-400" },
  running: { label: "执行中…", className: "bg-sky-500/15 text-sky-700 dark:text-sky-400" },
  confirmed: { label: "已确认", className: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400" },
  cancelled: { label: "已取消", className: "bg-muted text-muted-foreground" },
  failed: { label: "执行失败", className: "bg-destructive/15 text-destructive" },
}

function glossaryTextFromParams(params: Record<string, unknown>): string {
  if (Array.isArray(params.terms)) {
    return params.terms.map((t) => (typeof t === "string" ? t : JSON.stringify(t))).join("，")
  }
  if (Array.isArray(params.with)) {
    return params.with.map((t) => String(t)).join("，")
  }
  if (typeof params.term === "string") return params.term
  return ""
}

interface BatchScreenItem {
  n: number
  doi?: string
  title?: string
  cur_relevance?: string
  cur_decision?: "selected" | "rejected" | null
  relevance?: string
  decision?: "selected" | "rejected" | null
  reject_reason?: string
  note?: string
}

interface SynthesisSchemaCol {
  key: string
  label?: string
  unit?: string
  description?: string
}

function decisionLabel(d?: string | null): string {
  if (d === "selected") return "入选"
  if (d === "rejected") return "排除"
  return "未定"
}

export function ReasoningBlock({ text, streaming }: { text: string; streaming?: boolean }) {
  return (
    <details className="mb-1.5 max-w-[92%] rounded-lg border bg-muted/35 px-2.5 py-1.5 text-xs text-muted-foreground">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 select-none font-medium text-muted-foreground hover:text-foreground">
        {streaming && <LoaderIcon className="size-3 shrink-0 animate-spin" />}
        <span>思考过程（可选展开）</span>
      </summary>
      <div className="mt-1.5 max-h-56 overflow-y-auto whitespace-pre-wrap border-t pt-1.5 text-[11px] leading-relaxed">
        {text}
      </div>
    </details>
  )
}

export function ActionCardView({
  sessionId,
  messageId,
  action,
  onUpdated,
  onConfirmed,
}: {
  sessionId: string
  messageId: number
  action: AgentActionCard
  onUpdated: (messageId: number, nextAction: AgentActionCard) => void
  onConfirmed?: (action: AgentActionCard, result?: Record<string, unknown>) => void
}) {
  const batchItems = React.useMemo<BatchScreenItem[]>(
    () => (action.kind === "batch_screen" && Array.isArray(action.params.items)
      ? (action.params.items as BatchScreenItem[])
      : []),
    [action.kind, action.params.items],
  )
  const [params, setParams] = React.useState<Record<string, unknown>>(() => ({ ...action.params }))
  const [glossaryInput, setGlossaryInput] = React.useState(() => glossaryTextFromParams(action.params))
  const [selectedNos, setSelectedNos] = React.useState<Set<number>>(() => new Set(batchItems.map((it) => it.n)))
  const [busy, setBusy] = React.useState<"confirm" | "cancel" | null>(null)
  const [cardError, setCardError] = React.useState<string | null>(null)

  React.useEffect(() => {
    setParams({ ...action.params })
    setGlossaryInput(glossaryTextFromParams(action.params))
    setSelectedNos(new Set(batchItems.map((it) => it.n)))
  }, [action.id, action.params, batchItems])

  const isPending = action.status === "pending"
  const canAct = messageId > 0
  const meta = STATUS_META[action.status] ?? STATUS_META.pending

  const setField = (key: string, value: unknown) => {
    setParams((prev) => ({ ...prev, [key]: value }))
  }

  const buildSubmitParams = (): Record<string, unknown> => {
    if (action.kind === "batch_screen") {
      return { ...params, items: batchItems.filter((it) => selectedNos.has(it.n)) }
    }
    if (action.kind === "add_steering_note") {
      return { ...params, note: String(params.note ?? "").trim() }
    }
    if (action.kind !== "add_glossary") return params
    const items = glossaryInput
      .split(/[,，\n]+/)
      .map((s) => s.trim())
      .filter(Boolean)
    if (Array.isArray(action.params.with)) {
      return { ...params, with: items }
    }
    if (Array.isArray(action.params.terms) || items.length > 1) {
      return { ...params, terms: items }
    }
    return { ...params, term: items[0] ?? "" }
  }

  const handleConfirm = async () => {
    if (!canAct || busy) return
    setBusy("confirm")
    setCardError(null)
    try {
      const submitParams = buildSubmitParams()
      const res = await agentChatApi.confirmAction(sessionId, messageId, action.id, submitParams)
      onUpdated(messageId, res.action)
      if (res.ok) {
        onConfirmed?.(res.action, res.result ?? undefined)
      } else if (res.error) {
        setCardError(res.error)
      }
    } catch (e) {
      setCardError(errorMessage(e))
    } finally {
      setBusy(null)
    }
  }

  const handleCancel = async () => {
    if (!canAct || busy) return
    setBusy("cancel")
    setCardError(null)
    try {
      const res = await agentChatApi.cancelAction(sessionId, messageId, action.id)
      onUpdated(messageId, res.action)
    } catch (e) {
      setCardError(errorMessage(e))
    } finally {
      setBusy(null)
    }
  }

  const schemaCols = React.useMemo<SynthesisSchemaCol[]>(
    () => (action.kind === "start_synthesis" && Array.isArray(action.params.schema)
      ? (action.params.schema as SynthesisSchemaCol[]).filter((c) => c && typeof c === "object")
      : []),
    [action.kind, action.params.schema],
  )
  const synthesisPdfCount = typeof params.pdf_count === "number"
    ? params.pdf_count
    : Array.isArray(params.dois)
      ? params.dois.length
      : null
  const noteEmpty = action.kind === "add_steering_note" && !String(params.note ?? "").trim()

  const downloadCount = Array.isArray(params.dois)
    ? params.dois.length
    : Array.isArray(params.papers)
      ? params.papers.length
      : typeof params.count === "number"
        ? params.count
        : null

  return (
    <div className="mt-2 rounded-lg border bg-card p-3 text-card-foreground shadow-xs">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-xs font-medium leading-snug">{action.title}</div>
          {action.summary && (
            <p className="mt-0.5 text-xs text-muted-foreground leading-relaxed">{action.summary}</p>
          )}
        </div>
        <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium", meta.className)}>
          {meta.label}
        </span>
      </div>

      {isPending && (
        <div className="mt-2.5 space-y-2 border-t pt-2.5 text-xs">
          {action.kind === "start_search" && (
            <>
              <label className="block space-y-1">
                <span className="text-muted-foreground">检索课题</span>
                <textarea
                  rows={2}
                  value={String(params.question ?? "")}
                  onChange={(e) => setField("question", e.target.value)}
                  className="w-full resize-none rounded-md border bg-background px-2.5 py-1.5 text-xs outline-none focus-visible:ring-1 focus-visible:ring-ring"
                />
              </label>
              <label className="flex items-center justify-between gap-2">
                <span className="text-muted-foreground">批次数</span>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={Number(params.batches ?? 1)}
                  onChange={(e) => setField("batches", Math.max(1, Number(e.target.value) || 1))}
                  className="h-7 w-24 text-xs"
                />
              </label>
            </>
          )}

          {action.kind === "resume_search" && (
            <>
              <label className="flex items-center justify-between gap-2">
                <span className="text-muted-foreground">追加批次数</span>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={Number(params.batches ?? 1)}
                  onChange={(e) => setField("batches", Math.max(1, Number(e.target.value) || 1))}
                  className="h-7 w-24 text-xs"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-muted-foreground">补充筛选要求（可选）</span>
                <Input
                  value={String(params.steering_note ?? "")}
                  onChange={(e) => setField("steering_note", e.target.value)}
                  placeholder="可选，例如侧重实验验证"
                  className="h-7 text-xs"
                />
              </label>
            </>
          )}

          {action.kind === "add_glossary" && (
            <div className="space-y-1.5">
              {typeof params.term === "string" && Array.isArray(params.with) && (
                <label className="block space-y-1">
                  <span className="text-muted-foreground">主词条</span>
                  <Input
                    value={String(params.term ?? "")}
                    onChange={(e) => setField("term", e.target.value)}
                    className="h-7 text-xs"
                  />
                </label>
              )}
              <label className="block space-y-1">
                <span className="text-muted-foreground">
                  {Array.isArray(params.with) ? "同义/关联词（逗号分隔）" : "术语列表（逗号分隔）"}
                </span>
                <Input
                  value={glossaryInput}
                  onChange={(e) => setGlossaryInput(e.target.value)}
                  placeholder="输入术语，多个请用逗号分隔"
                  className="h-7 text-xs"
                />
              </label>
            </div>
          )}

          {action.kind === "zotero_push" && (
            <label className="block space-y-1">
              <span className="text-muted-foreground">目标分类</span>
              <Input
                value={String(params.collection ?? "")}
                onChange={(e) => setField("collection", e.target.value)}
                placeholder="输入 Zotero 分类名或路径"
                className="h-7 text-xs"
              />
            </label>
          )}

          {action.kind === "download" && (
            <div className="space-y-1.5">
              {downloadCount !== null && (
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>待下载文献</span>
                  <span className="font-medium text-foreground">{downloadCount} 篇</span>
                </div>
              )}
              {typeof params.skipped_downloaded === "number" && params.skipped_downloaded > 0 && (
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>跳过本机已有</span>
                  <span className="font-medium text-foreground">{params.skipped_downloaded} 篇</span>
                </div>
              )}
              {Array.isArray(params.preview_titles) && params.preview_titles.length > 0 && (
                <div className="space-y-1 rounded-md border bg-background/60 p-2">
                  <div className="text-[11px] text-muted-foreground">文献预览（前 {Math.min(5, params.preview_titles.length)} 篇）</div>
                  <ul className="space-y-0.5 text-[11px] text-foreground">
                    {params.preview_titles.slice(0, 5).map((t, ti) => (
                      <li key={ti} className="truncate" title={String(t)}>
                        · {String(t)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <label className="block space-y-1">
                <span className="text-muted-foreground">任务名称</span>
                <Input
                  value={String(params.title ?? "")}
                  onChange={(e) => setField("title", e.target.value)}
                  placeholder="下载任务名称"
                  className="h-7 text-xs"
                />
              </label>
            </div>
          )}

          {action.kind === "retry_download" && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-muted-foreground">
                <span>目标任务</span>
                <span className="font-mono font-medium text-foreground">{String(params.job ?? "")}</span>
              </div>
              <div className="flex items-center justify-between text-muted-foreground">
                <span>重试模式</span>
                <span className="font-medium text-foreground">
                  {params.mode === "publisher_queue"
                    ? `启动出版商队列：${String(params.publisher ?? "")}`
                    : "失败文献重试"}
                </span>
              </div>
              {typeof params.count === "number" && (
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>涉及文献</span>
                  <span className="font-medium text-foreground">{params.count} 篇</span>
                </div>
              )}
            </div>
          )}

          {action.kind === "batch_screen" && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                <span>已选 {selectedNos.size}/{batchItems.length} 篇</span>
                <button
                  type="button"
                  disabled={!canAct || busy !== null || batchItems.length === 0}
                  onClick={() => {
                    if (selectedNos.size === batchItems.length) {
                      setSelectedNos(new Set())
                    } else {
                      setSelectedNos(new Set(batchItems.map((it) => it.n)))
                    }
                  }}
                  className="text-primary hover:underline disabled:opacity-50"
                >
                  {selectedNos.size === batchItems.length ? "取消全选" : "全选"}
                </button>
              </div>
              <div className="max-h-52 space-y-1.5 overflow-y-auto pr-0.5">
                {batchItems.map((it) => {
                  const checked = selectedNos.has(it.n)
                  const targetRel = it.relevance ?? it.cur_relevance
                  const targetDec = it.decision !== undefined ? it.decision : it.cur_decision
                  const reasonText = it.reject_reason || it.note
                  return (
                    <label
                      key={it.n}
                      className="flex cursor-pointer items-start gap-2 rounded-md border bg-background/70 p-2 text-[11px] hover:bg-accent/40"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={!canAct || busy !== null}
                        onChange={(e) => {
                          setSelectedNos((prev) => {
                            const next = new Set(prev)
                            if (e.target.checked) next.add(it.n)
                            else next.delete(it.n)
                            return next
                          })
                        }}
                        className="mt-0.5 size-3.5 shrink-0 accent-primary"
                      />
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <div className="truncate font-medium text-foreground" title={it.title || it.doi || `文献 #${it.n}`}>
                          <span className="mr-1 font-mono text-muted-foreground">[#{it.n}]</span>
                          {it.title || it.doi || `文献 #${it.n}`}
                        </div>
                        <div className="flex flex-wrap items-center gap-1 text-[10px] text-muted-foreground">
                          <span>
                            {it.cur_relevance || "未评"}
                            {it.cur_decision ? ` (${decisionLabel(it.cur_decision)})` : ""}
                          </span>
                          <span>→</span>
                          <span className="rounded bg-primary/10 px-1 py-0.5 font-medium text-primary">
                            {targetRel || "未评"}
                            {targetDec ? ` · ${decisionLabel(targetDec)}` : ""}
                          </span>
                        </div>
                        {reasonText && (
                          <div className="line-clamp-2 text-[10px] text-muted-foreground">{reasonText}</div>
                        )}
                      </div>
                    </label>
                  )
                })}
              </div>
            </div>
          )}

          {action.kind === "start_synthesis" && (
            <div className="space-y-2">
              {synthesisPdfCount !== null && (
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>目标 PDF</span>
                  <span className="font-medium text-foreground">{synthesisPdfCount} 篇</span>
                </div>
              )}
              {schemaCols.length > 0 && (
                <div className="space-y-1">
                  <div className="text-muted-foreground">抽取列（{schemaCols.length}）</div>
                  <div className="flex flex-wrap gap-1.5">
                    {schemaCols.map((col, ci) => {
                      const label = col.label || col.key
                      const unit = typeof col.unit === "string" ? col.unit.trim() : ""
                      return (
                        <span
                          key={`${col.key || label}-${ci}`}
                          title={col.description || undefined}
                          className="rounded-md border bg-background/70 px-2 py-0.5 text-[11px] text-foreground"
                        >
                          {label}
                          {unit && <span className="ml-1 text-muted-foreground">{unit}</span>}
                        </span>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          )}

          {action.kind === "add_steering_note" && (
            <label className="block space-y-1">
              <span className="text-muted-foreground">筛选偏好备注</span>
              <textarea
                rows={3}
                value={String(params.note ?? "")}
                onChange={(e) => setField("note", e.target.value)}
                placeholder="例如：侧重实验验证，排除综述"
                className="w-full resize-y rounded-md border bg-background px-2.5 py-1.5 text-xs outline-none focus-visible:ring-1 focus-visible:ring-ring"
              />
            </label>
          )}
        </div>
      )}

      {cardError && (
        <p className="mt-2 rounded bg-destructive/10 px-2 py-1 text-[11px] text-destructive">{cardError}</p>
      )}

      {isPending && (
        <div className="mt-3 flex items-center justify-between gap-2">
          {!canAct ? (
            <span className="text-[11px] text-muted-foreground">正在生成，完成后可操作</span>
          ) : noteEmpty ? (
            <span className="text-[11px] text-muted-foreground">填写筛选偏好备注后确认</span>
          ) : (
            <span />
          )}
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="ghost"
              className="h-7 px-2.5 text-xs"
              disabled={!canAct || busy !== null}
              onClick={() => void handleCancel()}
            >
              {busy === "cancel" ? <LoaderIcon className="size-3 animate-spin" /> : "取消"}
            </Button>
            <Button
              size="sm"
              className="h-7 px-3 text-xs"
              disabled={!canAct || busy !== null || noteEmpty}
              title={noteEmpty ? "填写筛选偏好备注后确认" : undefined}
              onClick={() => void handleConfirm()}
            >
              {busy === "confirm" ? <LoaderIcon className="size-3 animate-spin" /> : "确认执行"}
            </Button>
          </div>
        </div>
      )}

      {action.status === "confirmed" && action.result && typeof action.result.message === "string" && (
        <div className="mt-2 flex items-center gap-1.5 text-[11px] text-emerald-700 dark:text-emerald-400">
          <CheckCircle2Icon className="size-3.5 shrink-0" />
          <span className="truncate">{action.result.message}</span>
        </div>
      )}
      {action.status === "failed" && action.result && typeof action.result.error === "string" && (
        <div className="mt-2 flex items-center gap-1.5 text-[11px] text-destructive">
          <XCircleIcon className="size-3.5 shrink-0" />
          <span className="truncate">{action.result.error}</span>
        </div>
      )}
    </div>
  )
}

