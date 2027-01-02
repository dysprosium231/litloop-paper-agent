import * as React from "react"
import { CheckIcon, ChevronDownIcon, ChevronUpIcon, CopyIcon, ExternalLinkIcon, KeyboardIcon, LanguagesIcon, LoaderIcon, RotateCcwIcon } from "lucide-react"

import { Card } from "@/components/page"
import { RelevanceBadge } from "@/components/relevance-badge"
import { Button } from "@/components/ui/button"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { RELEVANCE, REJECT_REASONS, errorMessage, rating, type BatchPaper, type Item, type Relevance, type TranslationInfo } from "@/lib/api"
import { cn } from "@/lib/utils"

/** A paper as shown: what the batch or record says about it, plus its rating if it has one. */
export type Paper = (BatchPaper | Item) & { item: Item | null }

/**
 * The paper on a gray canvas at a readable width: details and abstract (the
 * agent's Chinese translation when it made one), the agent's rating, then the
 * user's controls, which stay in view at the bottom while the text scrolls.
 */
export function DetailPane({
  paper,
  emptyHint,
  emptyAction,
  position,
  onPrev,
  onNext,
  onRate,
  onSelect,
  onExclude,
  translation,
  onTranslate,
  onOpenShortcuts,
}: {
  paper: Paper | null
  emptyHint?: string
  emptyAction?: {
    label: string
    onClick: () => void
    secondaryLabel?: string
    onSecondaryClick?: () => void
  }
  position?: { index: number; total: number }
  onPrev?: () => void
  onNext?: () => void
  onRate: (rel: Relevance) => void
  onSelect: () => void
  onExclude: (reason?: string) => void
  translation: TranslationInfo | null
  onTranslate: () => Promise<void>
  onOpenShortcuts?: () => void
}) {
  // Kept across papers: whoever prefers the original keeps seeing it.
  const [original, setOriginal] = React.useState(false)
  const [copiedDoi, setCopiedDoi] = React.useState(false)
  const [translating, setTranslating] = React.useState<{ key: string; error?: string } | null>(null)
  const tried = React.useRef(new Set<string>())  // auto-translate a paper once, even if that failed
  const copyTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null)
  const key = paper ? paper.doi || paper.title : ""
  const item = paper?.item ?? null
  const canTranslate = Boolean(paper?.abstract && item && !item.abstract_zh && translation?.provider !== "agent")
  const run = React.useCallback(() => {
    setTranslating({ key })
    onTranslate().then(() => setTranslating(null)).catch((e) => setTranslating({ key, error: errorMessage(e) }))
  }, [key, onTranslate])
  React.useEffect(() => {
    setCopiedDoi(false)
    if (copyTimer.current) {
      clearTimeout(copyTimer.current)
      copyTimer.current = null
    }
  }, [key])
  React.useEffect(() => () => {
    if (copyTimer.current) clearTimeout(copyTimer.current)
  }, [])
  React.useEffect(() => {
    if (!canTranslate || !translation?.ready || !item || tried.current.has(key)) return
    if (!translation.auto.includes(rating(item))) return
    tried.current.add(key)
    run()
  }, [canTranslate, translation, item, key, run])

  const copyDoi = React.useCallback((doi: string) => {
    const done = () => {
      setCopiedDoi(true)
      if (copyTimer.current) clearTimeout(copyTimer.current)
      copyTimer.current = setTimeout(() => setCopiedDoi(false), 1800)
    }
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(doi).then(done).catch(() => {})
      return
    }
    try {
      const ta = document.createElement("textarea")
      ta.value = doi
      ta.style.position = "fixed"
      ta.style.opacity = "0"
      document.body.appendChild(ta)
      ta.select()
      if (document.execCommand("copy")) done()
      document.body.removeChild(ta)
    } catch {
      /* ignore clipboard error */
    }
  }, [])

  if (!paper) {
    return (
      <div className="flex flex-1 items-center justify-center bg-canvas px-6">
        {emptyAction ? (
          <Card className="flex max-w-md flex-col items-center gap-3 px-8 py-7 text-center">
            <p className="text-sm text-muted-foreground">{emptyHint ?? "选择文献以查看详情"}</p>
            <div className="flex flex-wrap items-center justify-center gap-2">
              <Button size="sm" onClick={emptyAction.onClick}>{emptyAction.label}</Button>
              {emptyAction.secondaryLabel && emptyAction.onSecondaryClick && (
                <Button size="sm" variant="outline" onClick={emptyAction.onSecondaryClick}>{emptyAction.secondaryLabel}</Button>
              )}
            </div>
          </Card>
        ) : (
          <div className="text-sm text-muted-foreground">{emptyHint ?? "选择文献以查看详情"}</div>
        )}
      </div>
    )
  }
  const rel = item ? rating(item) : null
  const busy = translating?.key === key && !translating.error
  const failed = translating?.key === key ? translating.error : undefined
  const zh = item?.abstract_zh
  const abstract = zh && !original ? zh : paper.abstract
  const hasPrev = Boolean(onPrev && position && position.index > 1)
  const hasNext = Boolean(onNext && position && position.index < position.total)
  return (
    <div className="scrollable min-h-0 flex-1 overflow-y-auto bg-canvas">
      <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col gap-4 px-8 py-6">
        <Card className="space-y-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <RelevanceBadge rel={rel} />
              {paper.journal_rank && <span className="rounded-full border px-2 py-0.5 text-xs text-muted-foreground">{paper.journal_rank}</span>}
              {paper.cited_by_count != null && <span className="rounded-full border px-2 py-0.5 text-xs text-muted-foreground">被引 {paper.cited_by_count}</span>}
              {paper.retracted && <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-xs text-destructive">已撤稿</span>}
            </div>
            {position && position.total > 0 && (
              <div className="flex shrink-0 items-center gap-1 text-xs text-muted-foreground">
                <span className="mr-1 tabular-nums">第 {position.index} / {position.total} 篇</span>
                <Button size="icon" variant="ghost" className="size-7" disabled={!hasPrev} onClick={onPrev} aria-label="上一篇" title="上一篇（↑ / K）">
                  <ChevronUpIcon className="size-4" />
                </Button>
                <Button size="icon" variant="ghost" className="size-7" disabled={!hasNext} onClick={onNext} aria-label="下一篇" title="下一篇（↓ / J）">
                  <ChevronDownIcon className="size-4" />
                </Button>
              </div>
            )}
          </div>
          <h1 className="text-xl leading-snug font-semibold">{paper.title}</h1>
          <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-sm text-muted-foreground">
            <span>{[paper.authors?.join(", "), paper.year, paper.journal].filter(Boolean).join(" · ")}</span>
            {paper.doi && (
              <span className="inline-flex flex-wrap items-center gap-1">
                <span>·</span>
                <span className="font-mono text-xs">{paper.doi}</span>
                <button
                  type="button"
                  onClick={() => copyDoi(paper.doi!)}
                  aria-label="复制 DOI"
                  title={copiedDoi ? "已复制" : "复制 DOI"}
                  className="inline-flex items-center gap-0.5 rounded px-1 py-0.5 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
                >
                  {copiedDoi ? <><CheckIcon className="size-3 text-emerald-600 dark:text-emerald-400" /><span className="text-emerald-600 dark:text-emerald-400">已复制</span></> : <CopyIcon className="size-3" />}
                </button>
                <a
                  href={`https://doi.org/${encodeURIComponent(paper.doi)}`}
                  target="_blank"
                  rel="noreferrer"
                  aria-label="打开原文链接"
                  title="打开原文链接"
                  className="inline-flex items-center rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                >
                  <ExternalLinkIcon className="size-3" />
                </a>
              </span>
            )}
          </div>
          <section className="space-y-2 border-t pt-4">
            <div className="flex items-center justify-between gap-4">
              <h2 className="text-sm font-semibold">摘要</h2>
              {zh && (
                <div role="group" aria-label="摘要语言" className="inline-flex rounded-md bg-muted p-0.5 text-xs">
                  {[[false, "译文"], [true, "原文"]].map(([o, label]) => (
                    <button key={String(o)} type="button" aria-pressed={original === o} onClick={() => setOriginal(o as boolean)}
                      className={cn("rounded px-2.5 py-1 text-muted-foreground",
                        original === o && "bg-background font-medium text-foreground shadow-xs")}>
                      {label}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <p className="text-[15px] leading-7">{abstract || "暂无摘要，仅依据标题评分。"}</p>
            {busy && <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><LoaderIcon className="size-3 animate-spin" />正在翻译…</p>}
            {failed && <p className="text-xs text-destructive">{failed}</p>}
            {canTranslate && !busy && (
              translation?.ready ? (
                <Button size="sm" variant="outline" onClick={run}><LanguagesIcon />{failed ? "重新翻译" : "翻译摘要"}</Button>
              ) : (
                <p className="text-xs text-muted-foreground">在「设置 → 内置 Agent」配置模型，或在「设置 → 筛选」填写 DeepL Key 后可翻译摘要</p>
              )
            )}
          </section>
        </Card>

        {item?.reason ? (
          <Card className="space-y-1.5 px-6 py-4">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">Agent 的评分 <RelevanceBadge rel={item.relevance} /></div>
            <p className="text-sm leading-relaxed">{item.reason}</p>
          </Card>
        ) : (
          <Card className="px-6 py-4 text-sm text-muted-foreground">Agent 尚未评分。可以先自己评分，回到对话后 Agent 会补上它的评分。</Card>
        )}

        <div className="flex-1" />
        <Card className="sticky bottom-4 space-y-3 px-5 py-4 shadow-sm">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <span className="text-sm text-muted-foreground">我的评分</span>
              <div role="group" aria-label="我的评分" className="inline-flex rounded-lg bg-muted p-0.5">
                {RELEVANCE.map((r) => (
                  <button key={r} type="button" aria-pressed={rel === r} onClick={() => onRate(r)}
                    className={cn("flex h-8 items-center gap-1.5 rounded-md px-3 text-sm text-muted-foreground hover:text-foreground",
                      rel === r && "bg-background font-medium text-primary shadow-xs")}>
                    {r}
                  </button>
                ))}
              </div>
              {item?.reason && item.user_relevance && (
                <button type="button" onClick={() => onRate(item.relevance)}
                  className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
                  <RotateCcwIcon className="size-3" />恢复 Agent 的评分
                </button>
              )}
              <div className="ml-auto flex gap-2">
                {item?.decision === "rejected" ? (
                  <Button variant="outline" onClick={() => onExclude()}>取消排除</Button>
                ) : (
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="outline" disabled={!item}>排除</Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="w-44">
                      {REJECT_REASONS.map((r) => (
                        <DropdownMenuItem key={r} onSelect={() => onExclude(r)}>{r}</DropdownMenuItem>
                      ))}
                      <DropdownMenuSeparator />
                      <DropdownMenuItem onSelect={() => onExclude()}>不写理由</DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                )}
                <Button className="min-w-28" disabled={!item} variant={item?.decision === "selected" ? "outline" : "default"} onClick={onSelect}>
                  {item?.decision === "selected" ? "移出下载" : "加入下载"}
                </Button>
              </div>
            </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>快捷键：↑↓ / JK 切换 · 1–4 评分 · 空格 加入下载 · X 排除 · / 搜索 · Ctrl+L AI 助手 · Ctrl+Z 撤销</span>
            {onOpenShortcuts && (
              <button
                type="button"
                onClick={onOpenShortcuts}
                className="inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                aria-label="查看快捷键说明"
                title="查看快捷键说明（?）"
              >
                <KeyboardIcon className="size-3.5" />
                <span>说明（?）</span>
              </button>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
