import * as React from "react"

function renderInlineMarkdown(
  text: string,
  onSelectPaperByNumber?: (n: number) => void,
): React.ReactNode[] {
  const nodes: React.ReactNode[] = []
  const pattern = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\)|\[#\d+\])/g
  let lastIndex = 0
  let match: RegExpExecArray | null
  let keyIdx = 0
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    const k = `im-${keyIdx++}`
    if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code key={k} className="rounded bg-background/70 px-1 py-0.5 font-mono text-[12px]">
          {token.slice(1, -1)}
        </code>,
      )
    } else if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(<strong key={k} className="font-semibold">{token.slice(2, -2)}</strong>)
    } else if (token.startsWith("*") && token.endsWith("*")) {
      nodes.push(<em key={k}>{token.slice(1, -1)}</em>)
    } else if (/^\[#\d+\]$/.test(token)) {
      const num = Number(token.slice(2, -1))
      if (onSelectPaperByNumber && Number.isFinite(num)) {
        nodes.push(
          <button
            key={k}
            type="button"
            onClick={() => onSelectPaperByNumber(num)}
            title={`跳转到文献 #${num}`}
            className="mx-0.5 inline-flex items-center rounded bg-primary/10 px-1.5 py-0.5 font-mono text-[11px] font-medium text-primary transition-colors hover:bg-primary/20"
          >
            {token}
          </button>,
        )
      } else {
        nodes.push(
          <span
            key={k}
            className="mx-0.5 inline-flex items-center rounded bg-primary/10 px-1.5 py-0.5 font-mono text-[11px] font-medium text-primary"
          >
            {token}
          </span>,
        )
      }
    } else if (token.startsWith("[")) {
      const m = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token)
      if (m && /^https?:\/\//i.test(m[2].trim())) {
        nodes.push(
          <a
            key={k}
            href={m[2].trim()}
            target="_blank"
            rel="noreferrer"
            className="text-primary underline underline-offset-2"
          >
            {m[1]}
          </a>,
        )
      } else {
        nodes.push(token)
      }
    } else {
      nodes.push(token)
    }
    lastIndex = pattern.lastIndex
  }
  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex))
  }
  return nodes
}

function splitTableRow(line: string): string[] {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim())
}

export function SimpleMarkdown({
  content,
  onSelectPaperByNumber,
}: {
  content: string
  onSelectPaperByNumber?: (n: number) => void
}) {
  const lines = content.replace(/\r\n/g, "\n").split("\n")
  const blocks: React.ReactNode[] = []
  let i = 0
  let bIdx = 0

  while (i < lines.length) {
    const line = lines[i]
    if (line.trim().startsWith("```")) {
      const codeLines: string[] = []
      i += 1
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i])
        i += 1
      }
      if (i < lines.length) i += 1
      blocks.push(
        <pre key={`b-${bIdx++}`} className="my-1.5 overflow-x-auto rounded-md border bg-background/80 p-2 font-mono text-[11px] leading-relaxed">
          <code>{codeLines.join("\n")}</code>
        </pre>,
      )
      continue
    }

    if (
      line.includes("|") &&
      i + 1 < lines.length &&
      /^\s*\|?\s*:?-{3,}:?(\s*\|\s*:?-{3,}:?)*\s*\|?\s*$/.test(lines[i + 1])
    ) {
      const headers = splitTableRow(line)
      i += 2
      const rows: string[][] = []
      while (i < lines.length && lines[i].includes("|") && lines[i].trim() !== "") {
        rows.push(splitTableRow(lines[i]))
        i += 1
      }
      blocks.push(
        <div key={`b-${bIdx++}`} className="my-1.5 overflow-x-auto rounded-md border bg-background/70">
          <table className="w-full border-collapse text-left text-[12px]">
            <thead>
              <tr className="border-b bg-muted/40">
                {headers.map((h, hi) => (
                  <th key={hi} className="px-2 py-1 font-medium">{renderInlineMarkdown(h, onSelectPaperByNumber)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri} className="border-b last:border-b-0">
                  {headers.map((_, ci) => (
                    <td key={ci} className="px-2 py-1 align-top">{renderInlineMarkdown(row[ci] ?? "", onSelectPaperByNumber)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      )
      continue
    }

    const heading = /^(#{1,3})\s+(.+)$/.exec(line.trim())
    if (heading) {
      blocks.push(
        <p key={`b-${bIdx++}`} className="mt-1.5 mb-0.5 font-semibold text-foreground">
          {renderInlineMarkdown(heading[2], onSelectPaperByNumber)}
        </p>,
      )
      i += 1
      continue
    }

    if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = []
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*]\s+/, ""))
        i += 1
      }
      blocks.push(
        <ul key={`b-${bIdx++}`} className="my-1 list-disc space-y-0.5 pl-4">
          {items.map((it, ii) => <li key={ii}>{renderInlineMarkdown(it, onSelectPaperByNumber)}</li>)}
        </ul>,
      )
      continue
    }

    if (/^\s*\d+\.\s+/.test(line)) {
      const items: string[] = []
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ""))
        i += 1
      }
      blocks.push(
        <ol key={`b-${bIdx++}`} className="my-1 list-decimal space-y-0.5 pl-4">
          {items.map((it, ii) => <li key={ii}>{renderInlineMarkdown(it, onSelectPaperByNumber)}</li>)}
        </ol>,
      )
      continue
    }

    if (!line.trim()) {
      i += 1
      continue
    }

    const paraLines: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !lines[i].trim().startsWith("```") &&
      !/^#{1,3}\s+/.test(lines[i].trim()) &&
      !/^\s*[-*]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i])
    ) {
      paraLines.push(lines[i])
      i += 1
    }
    blocks.push(
      <p key={`b-${bIdx++}`} className="my-1 first:mt-0 last:mb-0">
        {paraLines.map((pl, pi) => (
          <React.Fragment key={pi}>
            {pi > 0 && <br />}
            {renderInlineMarkdown(pl, onSelectPaperByNumber)}
          </React.Fragment>
        ))}
      </p>,
    )
  }

  return <div className="space-y-1 break-words">{blocks}</div>
}
