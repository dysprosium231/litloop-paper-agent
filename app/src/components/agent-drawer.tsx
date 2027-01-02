import * as React from "react"
import {
  BotIcon,
  BrainIcon,
  CheckIcon,
  ChevronDownIcon,
  CopyIcon,
  CpuIcon,
  LoaderIcon,
  Maximize2Icon,
  Minimize2Icon,
  PlusIcon,
  RotateCcwIcon,
  SendIcon,
  SparklesIcon,
  SquareIcon,
  Trash2Icon,
  Undo2Icon,
  XIcon,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ActionCardView, ReasoningBlock } from "@/components/agent-action-cards"
import { SimpleMarkdown } from "@/components/agent-markdown"
import { type Paper } from "@/components/detail-pane"
import {
  agentChatApi,
  errorMessage,
  rating,
  settingsApi,
  type AgentActionCard,
  type AgentMessage,
  type AgentModelInfo,
  type AgentViewContext,
  type ReasoningEffort,
  type RunUsage,
  type SteeringNote,
} from "@/lib/api"
import { cn } from "@/lib/utils"
function getQuickPrompts(currentPaper: Paper | null): string[] {
  if (currentPaper) {
    return [
      "帮我对比当前这篇文献与课题标准的匹配度",
      "查这篇原文的图注、表注和补充材料",
      "找这篇文献的施引文献和参考文献",
      "跨篇对比已下载全文的方法与关键参数",
    ]
  }
  return [
    "总结当前批次高相关文献的共性",
    "跨篇对比已下载全文的方法与关键参数",
    "帮我设计对比表字段并准备抽取",
    "把下一批重点转向实验验证类文献",
  ]
}


const EFFORT_OPTIONS: { value: ReasoningEffort; label: string }[] = [
  { value: "off", label: "关闭" },
  { value: "low", label: "低" },
  { value: "medium", label: "中" },
  { value: "high", label: "高" },
]

const FLOAT_SIZE_KEY = "litloop.agentFloatSize"
const DEFAULT_FLOAT_SIZE = { w: 420, h: 620 }

function readFloatSize(): { w: number; h: number } {
  try {
    const raw = localStorage.getItem(FLOAT_SIZE_KEY)
    if (!raw) return DEFAULT_FLOAT_SIZE
    const parsed = JSON.parse(raw) as { w?: number; h?: number }
    const w = Number(parsed?.w)
    const h = Number(parsed?.h)
    if (Number.isFinite(w) && Number.isFinite(h)) {
      return {
        w: Math.max(360, Math.min(760, Math.round(w))),
        h: Math.max(420, Math.min(860, Math.round(h))),
      }
    }
  } catch {
    /* ignore storage errors */
  }
  return DEFAULT_FLOAT_SIZE
}

async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    /* fall back to textarea */
  }
  try {
    const ta = document.createElement("textarea")
    ta.value = text
    ta.style.position = "fixed"
    ta.style.opacity = "0"
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand("copy")
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}

function formatUsage(usage?: RunUsage | null): string | null {
  if (!usage) return null
  const parts: string[] = []
  if (usage.total_tokens > 0) {
    parts.push(`${usage.total_tokens.toLocaleString()} tokens`)
  }
  if (usage.cache_read_tokens && usage.cache_read_tokens > 0) {
    parts.push(`缓存命中 ${usage.cache_read_tokens.toLocaleString()}`)
  }
  if (usage.cost_text) {
    parts.push(usage.cost_text)
  }
  return parts.length ? parts.join(" · ") : null
}


function buildViewContext(paper: Paper | null): AgentViewContext | undefined {
  if (!paper) return undefined
  const item = paper.item
  return {
    current_paper: {
      doi: paper.doi ?? null,
      title: paper.title,
      year: paper.year ?? null,
      journal: paper.journal ?? null,
      relevance: item ? item.relevance : null,
      user_relevance: item?.user_relevance ?? null,
      reason: item?.reason ?? null,
      abstract: paper.abstract ?? null,
    },
  }
}


export interface AgentDrawerProps {
  sessionId: string
  sessionTitle: string | null
  currentPaper: Paper | null
  onClose: () => void
  onActionConfirmed?: (action: AgentActionCard, result?: Record<string, unknown>) => void
  onSelectPaperByNumber?: (n: number) => void
}


export function AgentDrawer({
  sessionId,
  sessionTitle,
  currentPaper,
  onClose,
  onActionConfirmed,
  onSelectPaperByNumber,
}: AgentDrawerProps) {
  const [messages, setMessages] = React.useState<AgentMessage[]>([])
  const [steeringNotes, setSteeringNotes] = React.useState<SteeringNote[]>([])
  const [modelInfo, setModelInfo] = React.useState<AgentModelInfo | null>(null)
  const [modelMenuOpen, setModelMenuOpen] = React.useState(false)
  const [customModelInput, setCustomModelInput] = React.useState("")
  const [savingControl, setSavingControl] = React.useState(false)
  const [expanded, setExpanded] = React.useState(false)
  const [floatSize, setFloatSize] = React.useState<{ w: number; h: number }>(readFloatSize)
  const [copiedId, setCopiedId] = React.useState<number | null>(null)
  const [loading, setLoading] = React.useState(false)
  const [loadError, setLoadError] = React.useState<string | null>(null)
  const [input, setInput] = React.useState("")
  const [streaming, setStreaming] = React.useState(false)
  const [streamText, setStreamText] = React.useState("")
  const [streamReasoning, setStreamReasoning] = React.useState("")
  const [reasoningMap, setReasoningMap] = React.useState<Record<number, string>>({})
  const [streamActions, setStreamActions] = React.useState<AgentActionCard[]>([])
  const [toolLabel, setToolLabel] = React.useState<string | null>(null)
  const [streamError, setStreamError] = React.useState<string | null>(null)
  const [addingNote, setAddingNote] = React.useState(false)
  const [noteInput, setNoteInput] = React.useState("")
  const [noteBusy, setNoteBusy] = React.useState(false)

  const abortRef = React.useRef<AbortController | null>(null)
  const stoppedByUserRef = React.useRef(false)
  const streamTextRef = React.useRef("")
  const streamReasoningRef = React.useRef("")
  const streamActionsRef = React.useRef<AgentActionCard[]>([])
  const scrollRef = React.useRef<HTMLDivElement | null>(null)
  const inputRef = React.useRef<HTMLTextAreaElement | null>(null)

  React.useEffect(() => {
    stoppedByUserRef.current = false
    abortRef.current?.abort()
    abortRef.current = null
    setStreaming(false)
    streamTextRef.current = ""
    streamReasoningRef.current = ""
    streamActionsRef.current = []
    setStreamText("")
    setStreamReasoning("")
    setReasoningMap({})
    setStreamActions([])
    setToolLabel(null)
    setStreamError(null)
    setModelMenuOpen(false)
    setLoading(true)
    setLoadError(null)

    let cancelled = false
    agentChatApi
      .load(sessionId)
      .then((res) => {
        if (cancelled) return
        setMessages(res.messages)
        setSteeringNotes(res.steering_notes.filter((n) => n.active))
        if (res.model_info) {
          setModelInfo(res.model_info)
          setCustomModelInput(res.model_info.model || "")
        }
      })
      .catch((e) => {
        if (cancelled) return
        setLoadError(errorMessage(e))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [sessionId])

  React.useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    el.scrollTop = el.scrollHeight
  }, [messages, streamText, streamReasoning, streamActions, toolLabel])

  const sendMessage = React.useCallback(
    async (rawText?: string) => {
      const text = (rawText ?? input).trim()
      if (!text || streaming) return

      if (!rawText) setInput("")
      stoppedByUserRef.current = false
      streamTextRef.current = ""
      streamReasoningRef.current = ""
      streamActionsRef.current = []
      setStreamError(null)
      setStreamText("")
      setStreamReasoning("")
      setStreamActions([])
      setToolLabel(null)
      setStreaming(true)

      const tempId = -Date.now()
      const optimisticUser: AgentMessage = {
        id: tempId,
        session_id: sessionId,
        role: "user",
        content: text,
        actions: [],
        created: new Date().toISOString(),
      }
      setMessages((prev) => [...prev, optimisticUser])

      const controller = new AbortController()
      abortRef.current = controller

      try {
        await agentChatApi.stream(
          sessionId,
          text,
          buildViewContext(currentPaper),
          (ev) => {
            if (ev.type === "user_message") {
              setMessages((prev) => prev.map((m) => (m.id === tempId ? ev.message : m)))
            } else if (ev.type === "reasoning") {
              setToolLabel(null)
              streamReasoningRef.current += ev.text
              setStreamReasoning(streamReasoningRef.current)
            } else if (ev.type === "delta") {
              setToolLabel(null)
              streamTextRef.current += ev.text
              setStreamText(streamTextRef.current)
            } else if (ev.type === "tool") {
              setToolLabel(ev.label || `正在调用 ${ev.name}…`)
            } else if (ev.type === "action") {
              streamActionsRef.current = [...streamActionsRef.current, ev.action]
              setStreamActions(streamActionsRef.current)
            } else if (ev.type === "done") {
              const savedReasoning = streamReasoningRef.current.trim()
              if (savedReasoning) {
                setReasoningMap((prev) => ({ ...prev, [ev.message.id]: streamReasoningRef.current }))
              }
              setMessages((prev) => [...prev, ev.message])
              streamTextRef.current = ""
              streamReasoningRef.current = ""
              streamActionsRef.current = []
              setStreamText("")
              setStreamReasoning("")
              setStreamActions([])
              setToolLabel(null)
            } else if (ev.type === "error") {
              setStreamError(ev.error)
            }
          },
          controller.signal,
          {
            model: modelInfo?.model || undefined,
            reasoning_effort: modelInfo?.reasoning_effort,
          },
        )
      } catch (e) {
        if ((e as Error)?.name === "AbortError") {
          if (stoppedByUserRef.current) {
            const partialText = streamTextRef.current
            const partialReasoning = streamReasoningRef.current
            const partialActions = streamActionsRef.current
            const partialId = -Date.now() - 1
            const content = partialText.trim() ? `${partialText}\n\n（已停止生成）` : "（已停止生成）"
            setMessages((prev) => [
              ...prev,
              {
                id: partialId,
                session_id: sessionId,
                role: "assistant",
                content,
                actions: partialActions,
                created: new Date().toISOString(),
              },
            ])
            if (partialReasoning.trim()) {
              setReasoningMap((prev) => ({ ...prev, [partialId]: partialReasoning }))
            }
            streamTextRef.current = ""
            streamReasoningRef.current = ""
            streamActionsRef.current = []
            setStreamText("")
            setStreamReasoning("")
            setStreamActions([])
            const targetSession = sessionId
            window.setTimeout(() => {
              agentChatApi
                .load(targetSession)
                .then((res) => {
                  if (res.messages.length > 0) {
                    setMessages(res.messages)
                  }
                })
                .catch(() => {})
            }, 250)
          }
        } else {
          setStreamError(errorMessage(e))
        }
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null
        }
        stoppedByUserRef.current = false
        setStreaming(false)
        setToolLabel(null)
      }
    },
    [input, streaming, sessionId, currentPaper, modelInfo?.model, modelInfo?.reasoning_effort],
  )

  const handleSelectModel = async (nextModel: string) => {
    const trimmed = nextModel.trim()
    if (!trimmed || savingControl) return
    setSavingControl(true)
    setModelInfo((prev) => (prev ? {
      ...prev,
      model: trimmed,
      suggestions: prev.suggestions.includes(trimmed) ? prev.suggestions : [trimmed, ...prev.suggestions],
    } : prev))
    setCustomModelInput(trimmed)
    setModelMenuOpen(false)
    try {
      await settingsApi.save("builtin_agent_model", trimmed)
    } catch (e) {
      setStreamError(errorMessage(e))
    } finally {
      setSavingControl(false)
    }
  }

  const handleEffortChange = async (effort: ReasoningEffort) => {
    if (savingControl) return
    setSavingControl(true)
    setModelInfo((prev) => (prev ? { ...prev, reasoning_effort: effort } : prev))
    try {
      await settingsApi.save("builtin_agent_reasoning_effort", effort)
    } catch (e) {
      setStreamError(errorMessage(e))
    } finally {
      setSavingControl(false)
    }
  }

  const handleCopyMessage = async (id: number, text: string) => {
    const ok = await copyText(text)
    if (ok) {
      setCopiedId(id)
      setTimeout(() => {
        setCopiedId((cur) => (cur === id ? null : cur))
      }, 1500)
    }
  }

  const truncateFromIndex = async (idx: number): Promise<boolean> => {
    const target = messages[idx]
    if (!target) return false
    if (target.id > 0) {
      try {
        await agentChatApi.truncate(sessionId, target.id)
      } catch (e) {
        setStreamError(errorMessage(e))
        return false
      }
    }
    setMessages((prev) => prev.slice(0, idx))
    setStreamError(null)
    return true
  }

  const handleWithdrawUserMessage = async (idx: number) => {
    if (streaming) return
    const target = messages[idx]
    if (!target || target.role !== "user") return
    if (await truncateFromIndex(idx)) {
      setInput(target.content)
      requestAnimationFrame(() => inputRef.current?.focus())
    }
  }

  const handleResendFromIndex = async (userIdx: number) => {
    if (streaming) return
    const target = messages[userIdx]
    if (!target || target.role !== "user") return
    if (await truncateFromIndex(userIdx)) {
      void sendMessage(target.content)
    }
  }

  const startCornerResize = (e: React.PointerEvent<HTMLDivElement>) => {
    if (expanded) return
    e.preventDefault()
    const x0 = e.clientX
    const y0 = e.clientY
    const w0 = floatSize.w
    const h0 = floatSize.h
    let nextW = w0
    let nextH = h0
    const maxW = Math.min(760, Math.max(400, window.innerWidth - 32))
    const maxH = Math.min(860, Math.max(460, window.innerHeight - 80))
    const move = (ev: PointerEvent) => {
      nextW = Math.max(360, Math.min(maxW, Math.round(w0 + (x0 - ev.clientX))))
      nextH = Math.max(420, Math.min(maxH, Math.round(h0 + (y0 - ev.clientY))))
      setFloatSize({ w: nextW, h: nextH })
    }
    const up = () => {
      window.removeEventListener("pointermove", move)
      window.removeEventListener("pointerup", up)
      try {
        localStorage.setItem(FLOAT_SIZE_KEY, JSON.stringify({ w: nextW, h: nextH }))
      } catch {
        /* ignore */
      }
    }
    window.addEventListener("pointermove", move)
    window.addEventListener("pointerup", up)
  }

  const handleStop = () => {
    stoppedByUserRef.current = true
    abortRef.current?.abort()
  }

  const handleClear = async () => {
    if (streaming || messages.length === 0) return
    try {
      await agentChatApi.clear(sessionId)
      setMessages([])
      setReasoningMap({})
      setStreamError(null)
    } catch (e) {
      setStreamError(errorMessage(e))
    }
  }

  const handleAddNote = async () => {
    const note = noteInput.trim()
    if (!note || noteBusy) return
    setNoteBusy(true)
    try {
      const created = await agentChatApi.addSteering(sessionId, note)
      setSteeringNotes((prev) => [...prev, created])
      setNoteInput("")
      setAddingNote(false)
    } catch (e) {
      setStreamError(errorMessage(e))
    } finally {
      setNoteBusy(false)
    }
  }

  const handleRemoveNote = async (noteId: number) => {
    try {
      await agentChatApi.removeSteering(noteId)
      setSteeringNotes((prev) => prev.filter((n) => n.id !== noteId))
    } catch (e) {
      setStreamError(errorMessage(e))
    }
  }

  const handleActionUpdated = React.useCallback((messageId: number, nextAction: AgentActionCard) => {
    setMessages((prev) =>
      prev.map((m) =>
        m.id === messageId
          ? { ...m, actions: m.actions.map((a) => (a.id === nextAction.id ? nextAction : a)) }
          : m,
      ),
    )
  }, [])

  const scopeLabel = sessionId === "__draft__" || !sessionTitle ? "新检索草稿" : sessionTitle
  const floatingStyle = expanded
    ? undefined
    : {
        width: `min(${floatSize.w}px, calc(100vw - 2rem))`,
        height: `min(${floatSize.h}px, calc(100vh - 5rem))`,
      }

  const lastUserIndex = React.useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      if (messages[i].role === "user") return i
    }
    return -1
  }, [messages])

  return (
    <aside
      aria-label="内置 Agent 助手"
      style={floatingStyle}
      className={cn(
        "fixed right-4 bottom-4 z-40 flex flex-col overflow-hidden rounded-xl border bg-background shadow-2xl ring-1 ring-foreground/10",
        expanded && "h-[min(800px,calc(100vh-4.5rem))] w-[min(660px,calc(100vw-2.5rem))]",
      )}
    >
      {!expanded && (
        <div
          role="separator"
          aria-label="拖拽调节窗口大小"
          title="拖拽调整对话窗大小"
          onPointerDown={startCornerResize}
          className="absolute top-0 left-0 z-10 size-3.5 cursor-nwse-resize"
        />
      )}

      {/* 顶部栏 */}
      <div className="flex shrink-0 items-center justify-between gap-2 border-b px-3.5 py-2.5">
        <div className="flex min-w-0 items-center gap-2">
          <BotIcon className="size-4 shrink-0 text-primary" />
          <span className="shrink-0 text-sm font-medium">内置 Agent 助手</span>
          <Badge variant="secondary" className="max-w-[140px] truncate text-[11px] font-normal" title={scopeLabel}>
            {scopeLabel}
          </Badge>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            size="sm"
            variant="ghost"
            className="size-7 p-0 text-muted-foreground hover:text-foreground"
            onClick={() => setExpanded((v) => !v)}
            title={expanded ? "还原窗口大小" : "放大对话窗"}
            aria-label={expanded ? "还原窗口大小" : "放大对话窗"}
          >
            {expanded ? <Minimize2Icon className="size-3.5" /> : <Maximize2Icon className="size-3.5" />}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="size-7 p-0 text-muted-foreground hover:text-foreground"
            disabled={streaming || messages.length === 0}
            onClick={() => void handleClear()}
            title="清空对话"
            aria-label="清空对话"
          >
            <Trash2Icon className="size-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="size-7 p-0 text-muted-foreground hover:text-foreground"
            onClick={onClose}
            title="收起助手（Ctrl+L）"
            aria-label="收起助手"
          >
            <XIcon className="size-4" />
          </Button>
        </div>
      </div>

      {/* 模型与思考等级控制条 */}
      {modelInfo && (
        <div className="relative shrink-0 border-b bg-muted/15 px-3.5 py-1.5">
          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              disabled={streaming || savingControl}
              onClick={() => setModelMenuOpen((o) => !o)}
              title="切换当前对话使用的模型"
              className="flex min-w-0 items-center gap-1 rounded-md border bg-background px-2 py-0.5 text-[11px] text-foreground transition-colors hover:bg-accent disabled:opacity-60"
            >
              <CpuIcon className="size-3 shrink-0 text-muted-foreground" />
              <span className="max-w-[140px] truncate font-mono">{modelInfo.model || "未配置模型"}</span>
              <ChevronDownIcon className="size-3 shrink-0 text-muted-foreground" />
            </button>

            <div className="flex shrink-0 items-center gap-1" title="调节模型思考深度（关闭时响应最快）">
              <BrainIcon className="size-3 text-muted-foreground" />
              <span className="text-[11px] text-muted-foreground">思考</span>
              <div className="inline-flex rounded-md border bg-background p-0.5">
                {EFFORT_OPTIONS.map((opt) => {
                  const active = modelInfo.reasoning_effort === opt.value
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      disabled={streaming || savingControl}
                      onClick={() => void handleEffortChange(opt.value)}
                      className={cn(
                        "rounded px-1.5 py-0.5 text-[10px] leading-none transition-colors",
                        active ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground",
                      )}
                    >
                      {opt.label}
                    </button>
                  )
                })}
              </div>
            </div>
          </div>

          {modelMenuOpen && (
            <div className="mt-2 space-y-1.5 rounded-lg border bg-popover p-2 text-xs shadow-md">
              {modelInfo.suggestions.length > 0 && (
                <div className="space-y-0.5">
                  <div className="px-1 text-[10px] text-muted-foreground">快捷切换模型（同步保存到设置）</div>
                  <div className="flex flex-wrap gap-1">
                    {modelInfo.suggestions.map((m) => {
                      const active = m === modelInfo.model
                      return (
                        <button
                          key={m}
                          type="button"
                          onClick={() => void handleSelectModel(m)}
                          className={cn(
                            "rounded-md border px-2 py-1 font-mono text-[11px] transition-colors",
                            active
                              ? "border-primary bg-primary/10 font-medium text-primary"
                              : "bg-background hover:bg-accent",
                          )}
                        >
                          {m}
                        </button>
                      )
                    })}
                  </div>
                </div>
              )}
              <div className="flex items-center gap-1.5 pt-0.5">
                <Input
                  value={customModelInput}
                  onChange={(e) => setCustomModelInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault()
                      void handleSelectModel(customModelInput)
                    } else if (e.key === "Escape") {
                      setModelMenuOpen(false)
                    }
                  }}
                  placeholder="或输入其他模型名…"
                  className="h-7 font-mono text-[11px]"
                />
                <Button
                  size="sm"
                  className="h-7 shrink-0 px-2.5 text-[11px]"
                  disabled={!customModelInput.trim() || savingControl}
                  onClick={() => void handleSelectModel(customModelInput)}
                >
                  应用
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 补充筛选要求区 */}
      <div className="shrink-0 border-b bg-muted/25 px-3.5 py-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium text-muted-foreground">补充筛选要求</span>
          {!addingNote && (
            <button
              type="button"
              onClick={() => setAddingNote(true)}
              className="flex items-center gap-0.5 text-[11px] text-muted-foreground hover:text-foreground"
            >
              <PlusIcon className="size-3" />添加
            </button>
          )}
        </div>
        {steeringNotes.length === 0 && !addingNote && (
          <p className="mt-0.5 text-[11px] text-muted-foreground/80">
            写下后续评分和续跑要遵守的规则（如「不要纯综述」）
          </p>
        )}
        {steeringNotes.length > 0 && (
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {steeringNotes.map((n) => (
              <span
                key={n.id}
                className="inline-flex max-w-full items-center gap-1 rounded-md border bg-background px-2 py-0.5 text-[11px]"
              >
                <span className="truncate">{n.note}</span>
                <button
                  type="button"
                  aria-label="删除补充筛选要求"
                  onClick={() => void handleRemoveNote(n.id)}
                  className="shrink-0 text-muted-foreground hover:text-foreground"
                >
                  <XIcon className="size-3" />
                </button>
              </span>
            ))}
          </div>
        )}
        {addingNote && (
          <div className="mt-1.5 flex items-center gap-1.5">
            <Input
              autoFocus
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault()
                  void handleAddNote()
                } else if (e.key === "Escape") {
                  setAddingNote(false)
                  setNoteInput("")
                }
              }}
              placeholder="例如：只保留实验验证文献、排除纯综述…"
              className="h-7 text-xs"
            />
            <Button size="sm" className="h-7 px-2.5 text-xs" disabled={noteBusy} onClick={() => void handleAddNote()}>
              确定
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="h-7 px-2 text-xs"
              onClick={() => {
                setAddingNote(false)
                setNoteInput("")
              }}
            >
              取消
            </Button>
          </div>
        )}
      </div>

      {/* 消息流 */}
      <div ref={scrollRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto px-3.5 py-3">
        {loading && (
          <div className="flex items-center justify-center py-8 text-xs text-muted-foreground">
            <LoaderIcon className="mr-1.5 size-3.5 animate-spin" />正在加载对话…
          </div>
        )}

        {loadError && (
          <div className="rounded-md bg-destructive/10 p-2.5 text-xs text-destructive">{loadError}</div>
        )}

        {!loading && !loadError && messages.length === 0 && !streaming && (
          <div className="space-y-3 py-4">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <SparklesIcon className="size-3.5 text-primary" />
              <span>你可以随时针对当前课题、批次或选中文献提问：</span>
            </div>
            <div className="flex flex-col gap-1.5">
              {getQuickPrompts(currentPaper).map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void sendMessage(q)}
                  className="rounded-lg border bg-card px-3 py-2 text-left text-xs text-foreground transition-colors hover:bg-accent"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, idx) => {
          const isUser = m.role === "user"
          const usageText = !isUser ? formatUsage(m.usage) : null
          const reasoningText = !isUser ? reasoningMap[m.id] : undefined
          let prevUserIdx = -1
          if (!isUser) {
            for (let j = idx - 1; j >= 0; j -= 1) {
              if (messages[j].role === "user") {
                prevUserIdx = j
                break
              }
            }
          }
          const isCopied = copiedId === m.id
          return (
            <div key={m.id} className={cn("group flex flex-col", isUser ? "items-end" : "items-start")}>
              {reasoningText && <ReasoningBlock text={reasoningText} />}
              <div
                className={cn(
                  "max-w-[92%] break-words rounded-xl px-3 py-2 text-[13px] leading-relaxed",
                  isUser ? "whitespace-pre-wrap bg-primary text-primary-foreground" : "bg-muted/65 text-foreground",
                )}
              >
                {isUser ? m.content : <SimpleMarkdown content={m.content} onSelectPaperByNumber={onSelectPaperByNumber} />}
              </div>
              {!isUser && m.actions?.length > 0 && (
                <div className="w-full max-w-[96%]">
                  {m.actions.map((act) => (
                    <ActionCardView
                      key={act.id}
                      sessionId={sessionId}
                      messageId={m.id}
                      action={act}
                      onUpdated={handleActionUpdated}
                      onConfirmed={onActionConfirmed}
                    />
                  ))}
                </div>
              )}
              <div className="mt-1 flex items-center gap-2 px-1 text-[11px] text-muted-foreground">
                {usageText && <span>{usageText}</span>}
                {!streaming && (
                  <div className="flex items-center gap-1.5 opacity-70 transition-opacity group-hover:opacity-100">
                    <button
                      type="button"
                      onClick={() => void handleCopyMessage(m.id, m.content)}
                      className="inline-flex items-center gap-0.5 hover:text-foreground"
                      title="复制内容"
                    >
                      {isCopied ? <CheckIcon className="size-3 text-emerald-600" /> : <CopyIcon className="size-3" />}
                      <span>{isCopied ? "已复制" : "复制"}</span>
                    </button>
                    {isUser && (
                      <>
                        <button
                          type="button"
                          onClick={() => void handleWithdrawUserMessage(idx)}
                          className="inline-flex items-center gap-0.5 hover:text-foreground"
                          title="撤回此消息及后续对话并放回输入框"
                        >
                          <Undo2Icon className="size-3" />
                          <span>撤回编辑</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleResendFromIndex(idx)}
                          className="inline-flex items-center gap-0.5 hover:text-foreground"
                          title="从此处重新发送"
                        >
                          <RotateCcwIcon className="size-3" />
                          <span>重发</span>
                        </button>
                      </>
                    )}
                    {!isUser && prevUserIdx >= 0 && (
                      <button
                        type="button"
                        onClick={() => void handleResendFromIndex(prevUserIdx)}
                        className="inline-flex items-center gap-0.5 hover:text-foreground"
                        title="重新生成回复"
                      >
                        <RotateCcwIcon className="size-3" />
                        <span>重试</span>
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          )
        })}

        {streaming && (
          <div className="flex flex-col items-start">
            {toolLabel && (
              <div className="mb-1.5 flex items-center gap-1.5 rounded-md bg-muted/50 px-2.5 py-1 text-xs text-muted-foreground">
                <LoaderIcon className="size-3 animate-spin" />
                <span>{toolLabel}</span>
              </div>
            )}
            {streamReasoning && <ReasoningBlock text={streamReasoning} streaming={!streamText} />}
            {streamText && (
              <div className="max-w-[92%] break-words rounded-xl bg-muted/65 px-3 py-2 text-[13px] leading-relaxed text-foreground">
                <SimpleMarkdown content={streamText} onSelectPaperByNumber={onSelectPaperByNumber} />
              </div>
            )}
            {streamActions.length > 0 && (
              <div className="w-full max-w-[96%]">
                {streamActions.map((act) => (
                  <ActionCardView
                    key={act.id}
                    sessionId={sessionId}
                    messageId={0}
                    action={act}
                    onUpdated={handleActionUpdated}
                    onConfirmed={onActionConfirmed}
                  />
                ))}
              </div>
            )}
            {!toolLabel && !streamReasoning && !streamText && streamActions.length === 0 && (
              <div className="flex items-center gap-1.5 rounded-xl bg-muted/65 px-3 py-2 text-xs text-muted-foreground">
                <LoaderIcon className="size-3 animate-spin" />
                <span>正在思考…</span>
              </div>
            )}
          </div>
        )}

        {streamError && (
          <div className="flex items-center justify-between gap-2 rounded-md bg-destructive/10 px-3 py-2 text-xs text-destructive">
            <span className="min-w-0 break-words">{streamError}</span>
            {!streaming && lastUserIndex >= 0 && (
              <Button
                size="sm"
                variant="outline"
                className="h-6 shrink-0 px-2 text-[11px]"
                onClick={() => void handleResendFromIndex(lastUserIndex)}
              >
                重试
              </Button>
            )}
          </div>
        )}
      </div>

      {/* 底部输入区 */}
      <div className="shrink-0 border-t bg-background p-3">
        {currentPaper && (
          <div className="mb-2 flex items-center gap-1.5 rounded-md bg-muted/50 px-2.5 py-1 text-[11px] text-muted-foreground">
            <span className="shrink-0">已附带当前文献：</span>
            <span className="min-w-0 truncate font-medium text-foreground" title={currentPaper.title}>
              {currentPaper.title}
            </span>
            {currentPaper.item && (
              <span className="shrink-0 text-[10px]">（{rating(currentPaper.item)}）</span>
            )}
          </div>
        )}
        <div className="flex items-end gap-2">
          <textarea
            ref={inputRef}
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault()
                void sendMessage()
              }
            }}
            placeholder="向内置 Agent 提问或下达指令（Enter 发送）…"
            className="min-h-[56px] max-h-32 flex-1 resize-none rounded-lg border bg-background px-3 py-2 text-[13px] leading-snug outline-none focus-visible:ring-1 focus-visible:ring-ring"
          />
          {streaming ? (
            <Button
              size="sm"
              variant="outline"
              className="h-9 shrink-0 px-2.5"
              onClick={handleStop}
              title="停止生成"
              aria-label="停止生成"
            >
              <SquareIcon className="size-3.5" />
            </Button>
          ) : (
            <Button
              size="sm"
              className="h-9 shrink-0 px-3"
              disabled={!input.trim()}
              onClick={() => void sendMessage()}
              title="发送（Enter）"
              aria-label="发送"
            >
              <SendIcon className="size-3.5" />
            </Button>
          )}
        </div>
      </div>
    </aside>
  )
}
