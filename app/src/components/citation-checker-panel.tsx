import * as React from "react"
import {
  AlertTriangleIcon,
  CheckCircle2Icon,
  CopyIcon,
  DownloadIcon,
  LoaderIcon,
  ShieldAlertIcon,
  ShieldCheckIcon,
  UploadIcon,
  XIcon,
} from "lucide-react"

import { Card } from "@/components/page"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { citationsApi, errorMessage, type CitationCheckReport } from "@/lib/api"

const MAX_DOCX_BYTES = 18 * 1024 * 1024
const SAMPLE_DRAFT = [
  "AlphaFold demonstrated atomic-level accuracy in protein structure prediction across challenging targets [1].",
  "A hypothetical follow-up claimed room-temperature superconductivity in porous SiOC aerogels [2].",
  "",
  "References",
  "[1] Jumper J, Evans R, Pritzel A, et al. Highly accurate protein structure prediction with AlphaFold. Nature (2021). doi:10.1038/s41586-021-03819-2",
  "[2] Example A, Demo B. Room-temperature superconductivity in porous SiOC aerogels. Journal of Example Results (2025). doi:10.1000/nonexistent-example-2025",
].join("\n")

function triggerDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement("a")
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

function refBadge(status: string) {
  if (status === "verified") {
    return (
      <Badge variant="outline" className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
        已验证
      </Badge>
    )
  }
  if (status === "metadata_mismatch") {
    return (
      <Badge variant="outline" className="border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300">
        元数据偏差
      </Badge>
    )
  }
  return (
    <Badge variant="outline" className="border-destructive/40 bg-destructive/10 text-destructive">
      疑似幻觉 / 未找到
    </Badge>
  )
}

function verdictBadge(verdict: string) {
  if (verdict === "supported") {
    return (
      <Badge variant="outline" className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
        完全支持
      </Badge>
    )
  }
  if (verdict === "partial") {
    return (
      <Badge variant="outline" className="border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300">
        部分支持
      </Badge>
    )
  }
  if (verdict === "unsupported") {
    return (
      <Badge variant="outline" className="border-destructive/40 bg-destructive/10 text-destructive">
        不支持 / 曲解
      </Badge>
    )
  }
  return (
    <Badge variant="outline" className="text-muted-foreground">
      证据不足
    </Badge>
  )
}

export function CitationCheckerPanel({
  sessionId,
  availablePdfCount,
  incomingDraft,
}: {
  sessionId: string
  availablePdfCount: number
  incomingDraft?: { text: string; nonce: number } | null
}) {
  const [text, setText] = React.useState("")
  const [docxFile, setDocxFile] = React.useState<{ name: string; base64: string } | null>(null)
  const [dragging, setDragging] = React.useState(false)
  const [onlyIssues, setOnlyIssues] = React.useState(false)
  const fileInputRef = React.useRef<HTMLInputElement | null>(null)
  const [bibText, setBibText] = React.useState("")
  const [showBib, setShowBib] = React.useState(false)
  const [bindSession, setBindSession] = React.useState(true)
  const [verifyClaims, setVerifyClaims] = React.useState(true)
  const [running, setRunning] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const [notice, setNotice] = React.useState<string | null>(null)
  const [report, setReport] = React.useState<CitationCheckReport | null>(null)

  React.useEffect(() => {
    if (!incomingDraft?.text) return
    setDocxFile(null)
    setText(incomingDraft.text)
    setReport(null)
    setError(null)
    setNotice("已载入对比小结草稿，选择下方「开始核查」校验引文与论断支撑度。")
  }, [incomingDraft?.nonce, incomingDraft?.text])

  const handleFile = (file: File) => {
    const lower = file.name.toLowerCase()
    if (lower.endsWith(".docx")) {
      if (file.size > MAX_DOCX_BYTES) {
        setError("Word 文件过大（上限 18 MB），请精简内嵌图片后重试。")
        return
      }
      const reader = new FileReader()
      reader.onload = () => {
        const result = typeof reader.result === "string" ? reader.result : ""
        const b64 = result.includes(",") ? result.split(",", 2)[1] : result
        if (!b64) {
          setError("读取 Word 文件失败，请重试。")
          return
        }
        setDocxFile({ name: file.name, base64: b64 })
        setError(null)
        setNotice(`已载入 Word 手稿：${file.name}`)
      }
      reader.onerror = () => {
        setError("读取 Word 文件失败。")
      }
      reader.readAsDataURL(file)
      return
    }
    if (lower.endsWith(".bib")) {
      file.text().then((content) => {
        setBibText(content)
        setShowBib(true)
        setError(null)
        setNotice(`已载入 BibTeX 文件：${file.name}`)
      }).catch(() => setError("读取 BibTeX 文件失败。"))
      return
    }
    if (lower.endsWith(".md") || lower.endsWith(".tex") || lower.endsWith(".txt")) {
      file.text().then((content) => {
        setDocxFile(null)
        setText(content)
        setError(null)
        setNotice(`已载入草稿文件：${file.name}`)
      }).catch(() => setError("读取草稿文件失败。"))
      return
    }
    setError("请选择或拖入 .docx、.md、.tex、.txt 或 .bib 文件。")
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ""
    if (!file) return
    handleFile(file)
  }

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files?.[0]
    if (file) handleFile(file)
  }

  const handleCheck = async () => {
    if (!docxFile && !text.trim()) {
      setError("请先粘贴需要核查的手稿正文，或导入 Word（.docx）文件。")
      return
    }
    setRunning(true)
    setError(null)
    setNotice(null)
    try {
      const res = docxFile
        ? await citationsApi.checkDocx({
            filename: docxFile.name,
            content_base64: docxFile.base64,
            bib_text: bibText.trim() ? bibText : undefined,
            session_id: bindSession && sessionId ? sessionId : undefined,
            verify_claims: verifyClaims,
          })
        : await citationsApi.check({
            text,
            bib_text: bibText.trim() ? bibText : undefined,
            session_id: bindSession && sessionId ? sessionId : undefined,
            verify_claims: verifyClaims,
          })
      setReport(res)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setRunning(false)
    }
  }

  const handleFillSample = () => {
    setDocxFile(null)
    setError(null)
    setText(SAMPLE_DRAFT)
    setNotice("已填入示例草稿，选择「开始核查」即可体验。")
  }

  const handleCopyMarkdown = async () => {
    if (!report?.markdown) return
    try {
      await navigator.clipboard.writeText(report.markdown)
      setNotice("已复制 Markdown 核查报告到剪贴板。")
    } catch (e) {
      setError(errorMessage(e))
    }
  }

  const issueRefs = report ? report.references.filter((r) => r.status !== "verified") : []
  const issueClaims = report
    ? report.claims.filter((c) => c.verdict !== "supported" || (Boolean(c.quote) && !c.quote_verified))
    : []
  const totalIssues = issueRefs.length + issueClaims.length
  const shownRefs = report ? (onlyIssues ? issueRefs : report.references) : []
  const shownClaims = report ? (onlyIssues ? issueClaims : report.claims) : []

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => { e.preventDefault(); if (!dragging) setDragging(true) }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false)
        }}
        onDrop={handleDrop}
      >
      <Card className={dragging ? "space-y-3 border-primary bg-primary/5 p-4 transition-colors" : "space-y-3 p-4 transition-colors"}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-medium text-foreground">两层引用核查（题录真伪 + 原文支撑度）</h2>
            <p className="text-xs text-muted-foreground">
              支持 Markdown、LaTeX（\cite&#123;...&#125;）与编号引用（[1]），可直接拖入 .docx、.md、.tex 或 .bib 文件；可绑定当前会话已下载的 {availablePdfCount} 篇 PDF 核验原文。
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept=".docx,.md,.tex,.txt,.bib"
              onChange={handleFileChange}
              className="hidden"
            />
            <Button type="button" size="sm" variant="outline" onClick={() => fileInputRef.current?.click()}>
              <UploadIcon className="mr-1.5 size-3.5" />
              导入 Word（.docx）
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={handleFillSample}>
              填入示例草稿
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setShowBib((v) => !v)}>
              {showBib ? "收起 .bib" : "附加 .bib（可选）"}
            </Button>
            <Button type="button" size="sm" disabled={running || (!docxFile && !text.trim())} onClick={() => void handleCheck()}>
              {running ? (
                <>
                  <LoaderIcon className="mr-1.5 size-3.5 animate-spin" />
                  正在核查
                </>
              ) : (
                <>
                  <ShieldCheckIcon className="mr-1.5 size-3.5" />
                  开始核查
                </>
              )}
            </Button>
          </div>
        </div>

        {docxFile && (
          <div className="flex items-center justify-between gap-2 rounded-md border border-border bg-muted/40 px-3 py-2 text-xs">
            <span className="truncate font-medium text-foreground">
              已选择 Word 手稿：{docxFile.name}（将直接提取正文与参考文献进行核查）
            </span>
            <button
              type="button"
              onClick={() => setDocxFile(null)}
              className="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground"
            >
              <XIcon className="size-3.5" />
              清除
            </button>
          </div>
        )}

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={8}
          placeholder={"粘贴论文草稿正文与参考文献列表，例如：\nSiOC aerogels achieved 0.029 W/mK [1].\n\nReferences\n[1] Wei Lin. SiOC Aerogel Study. 2025. doi:10.1000/lin2025"}
          className="w-full rounded-md border border-border bg-background p-3 font-mono text-xs leading-relaxed text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
        />

        {showBib && (
          <textarea
            value={bibText}
            onChange={(e) => setBibText(e.target.value)}
            rows={5}
            placeholder="可选：粘贴对应的 BibTeX（.bib）内容，用于解析 \\cite{key}。"
            className="w-full rounded-md border border-border bg-background p-3 font-mono text-xs leading-relaxed text-foreground focus:outline-none focus:ring-1 focus:ring-ring"
          />
        )}

        <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
          <label className="flex cursor-pointer items-center gap-1.5">
            <input
              type="checkbox"
              checked={bindSession}
              onChange={(e) => setBindSession(e.target.checked)}
              disabled={!sessionId}
            />
            <span>绑定当前会话本地 PDF（可用 {availablePdfCount} 篇）</span>
          </label>
          <label className="flex cursor-pointer items-center gap-1.5">
            <input
              type="checkbox"
              checked={verifyClaims}
              onChange={(e) => setVerifyClaims(e.target.checked)}
            />
            <span>启用第 2 层：模型审查论断与逐字摘录核验</span>
          </label>
        </div>
      </Card>
      </div>

      {error && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-2.5 text-xs text-destructive">
          {error}
        </div>
      )}

      {notice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {report && (
        <div className="space-y-4">
          <Card className="flex flex-wrap items-center justify-between gap-3 p-4 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-medium text-foreground">
                参考文献：共 {report.stats.total_refs} 条（已验证 {report.stats.verified} · 偏差 {report.stats.mismatch} · 未找到 {report.stats.not_found}）
              </span>
              <span className="text-muted-foreground">
                论断：共 {report.stats.total_claims} 条（支持 {report.stats.supported} · 部分 {report.stats.partial} · 不支持 {report.stats.unsupported} · 证据不足 {report.stats.insufficient_evidence}）
              </span>
              <div role="group" aria-label="结果筛选" className="inline-flex rounded-md bg-muted p-0.5 text-xs">
                <button
                  type="button"
                  aria-pressed={!onlyIssues}
                  onClick={() => setOnlyIssues(false)}
                  className={!onlyIssues ? "rounded bg-background px-2.5 py-0.5 font-medium text-foreground shadow-xs" : "rounded px-2.5 py-0.5 text-muted-foreground hover:text-foreground"}
                >
                  全部
                </button>
                <button
                  type="button"
                  aria-pressed={onlyIssues}
                  onClick={() => setOnlyIssues(true)}
                  className={onlyIssues ? "rounded bg-background px-2.5 py-0.5 font-medium text-foreground shadow-xs" : "rounded px-2.5 py-0.5 text-muted-foreground hover:text-foreground"}
                >
                  仅看异常项（{totalIssues}）
                </button>
              </div>
            </div>
            <div className="flex items-center gap-1.5">
              <Button type="button" size="sm" variant="outline" onClick={() => void handleCopyMarkdown()}>
                <CopyIcon className="mr-1 size-3.5" />
                复制 Markdown
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => triggerDownload("citation-check.md", report.markdown, "text/markdown;charset=utf-8")}
              >
                <DownloadIcon className="mr-1 size-3.5" />
                Markdown
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => triggerDownload("citation-check.json", report.json_text, "application/json;charset=utf-8")}
              >
                <DownloadIcon className="mr-1 size-3.5" />
                JSON
              </Button>
            </div>
          </Card>

          <Card className="overflow-hidden">
            <div className="border-b border-border px-4 py-2.5 text-xs font-medium text-foreground">
              第 1 层：参考文献题录真伪核验（{shownRefs.length}{onlyIssues ? ` / ${report.references.length}` : ""}）
            </div>
            {report.references.length === 0 ? (
              <div className="p-4 text-xs text-muted-foreground">未在文本中识别到参考文献条目。</div>
            ) : shownRefs.length === 0 ? (
              <div className="p-4 text-xs text-emerald-700 dark:text-emerald-300">未发现异常参考文献。</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-border bg-muted/40">
                      <th className="px-3 py-2 font-medium text-foreground">编号 / Key</th>
                      <th className="px-3 py-2 font-medium text-foreground">核验状态</th>
                      <th className="px-3 py-2 font-medium text-foreground">偏差与说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shownRefs.map((r) => (
                      <tr key={r.key} className="border-b border-border/60 last:border-b-0">
                        <td className="px-3 py-2 font-mono font-medium text-foreground">{r.key}</td>
                        <td className="px-3 py-2">{refBadge(r.status)}</td>
                        <td className="px-3 py-2 text-muted-foreground">
                          {r.discrepancies?.length ? r.discrepancies.join("；") : r.error || "与 Crossref / OpenAlex 元数据一致"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="space-y-3 p-4">
            <div className="flex items-center justify-between text-xs font-medium text-foreground">
              <span>第 2 层：正文论断支撑度审查（{shownClaims.length}{onlyIssues ? ` / ${report.claims.length}` : ""}）</span>
              {!report.layer2_enabled && (
                <span className="text-muted-foreground">（未启用模型审查或未配置内置 Agent 模型，仅作第 1 层核验）</span>
              )}
            </div>
            {report.claims.length === 0 ? (
              <div className="text-xs text-muted-foreground">未识别到带引用的正文句子。</div>
            ) : shownClaims.length === 0 ? (
              <div className="text-xs text-emerald-700 dark:text-emerald-300">未发现异常论断。</div>
            ) : (
              <div className="space-y-2.5">
                {shownClaims.map((c, idx) => (
                  <div key={`${c.id}-${c.ref_key}-${idx}`} className="space-y-1.5 rounded-md border border-border/80 bg-muted/20 p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-medium text-foreground">
                          {c.id} [{c.ref_key}]
                        </span>
                        {verdictBadge(c.verdict)}
                      </div>
                      {c.quote && (
                        c.quote_verified ? (
                          <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-300">
                            <CheckCircle2Icon className="size-3.5" />
                            原文逐字命中 {c.coord || ""}
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-amber-700 dark:text-amber-300">
                            <AlertTriangleIcon className="size-3.5" />
                            摘录未通过逐字校验
                          </span>
                        )
                      )}
                    </div>
                    <p className="text-foreground">{c.sentence}</p>
                    {c.reason && (
                      <p className="text-muted-foreground">
                        <ShieldAlertIcon className="mr-1 inline size-3.5 align-text-bottom" />
                        {c.reason}
                      </p>
                    )}
                    {c.quote && (
                      <blockquote className="rounded border-l-2 border-primary/40 bg-background/80 px-2.5 py-1.5 font-mono text-[11px] text-muted-foreground">
                        “{c.quote}”
                      </blockquote>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  )
}
