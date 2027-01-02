// Talks to the Python backend (litloop.desktop.server). Field meanings: docs/dev/APP_DATA.md.
import { invoke } from "@tauri-apps/api/core"

export const RELEVANCE = ["高", "中", "低", "不相关"] as const
export type Relevance = (typeof RELEVANCE)[number]

export interface Item {
  n: number
  doi?: string
  title: string
  year?: number | string
  journal?: string
  journal_rank?: string
  authors?: string[]
  cited_by_count?: number
  abstract?: string
  abstract_missing?: boolean
  /** Chinese abstract (translate.py, or the agent). */
  abstract_zh?: string
  retracted?: boolean | null
  concern?: boolean | null
  relevance: Relevance
  reason: string
  user_relevance?: Relevance
  decision?: "selected" | "rejected" | null
  /** Why the user excluded it, when they said (prisma counts these). */
  reject_reason?: string
}

/** Offered when excluding a paper; the user may also write none. */
export const REJECT_REASONS = ["主题不相关", "不是研究文献", "材料或体系不符", "数据不可靠", "重复文献"]

export interface BatchPaper {
  n: number
  doi?: string
  title: string
  year?: number | string
  journal?: string
  journal_rank?: string | null
  authors?: string[]
  cited_by_count?: number
  abstract?: string
  abstract_missing?: boolean
  retracted?: boolean | null
  concern?: boolean | null
}

export interface Summary {
  session: string
  question: string
  pool: number
  screened: number
  remaining: number
  batches: { batch: number; size: number; rated: number; 高: number; 中: number; 低: number; 不相关: number }[]
  stop_suggested: boolean
  stop_reason: string
  api_warnings: string[]
  current_batch: BatchPaper[]
  /** Deep search only (docs/dev/APP_DATA.md); checked against the backend by tests/test_app_types.py. */
  mode?: "deep"
  updated?: string
  /** "formula" for the first batch, then the model ranking ("model"). */
  ranked_by?: string
  seeds?: number
  rounds?: { time?: string; event?: string; new_seeds?: number; pool_added?: number; expand_seconds?: number;
    rank_seconds?: number; openalex_credits?: number; seconds?: number }[]
  /** Extrapolated from each batch's share of 高 (null with too few batches). */
  remaining_estimate?: { next_batch: number; batches: number; decay: number; remaining?: number } | null
  /** The must-find list: where each target is. */
  coverage?: { doi: string; status: "screened" | "seed" | "in_pool" | "not_found"; relevance?: string; rank?: number }[]
  core_terms?: string[]
  queries?: string[]
  /** Glossary expansions used this session (docs/dev/APP_DATA.md). */
  glossary?: { term: string; with: string[]; id?: string; query?: string; alone?: boolean; core_term?: boolean }[]
}

export interface SessionRecord {
  schema?: number
  id: string
  created?: string
  question: string
  mode: string
  updated: string
  criteria?: string[]
  searches?: { query: string; time?: string; params?: Record<string, unknown>; results?: number }[]
  items: Item[]
}

export interface SessionListEntry {
  session: string
  question: string
  updated: string
  items: number
  selected: number
  deep: boolean
}

export interface ErrorAction {
  kind: "settings" | "zotero" | "retry"
  label: string
  group?: string
  view?: "queue" | "check" | "history"
}

export interface Progress {
  schema?: number
  session?: string
  event: "start" | "next"
  state: "running" | "idle" | "failed" | "interrupted"
  pid?: number
  started: number
  updated: number
  phase: { name: string; done: number; total: number | null; started: number } | null
  phases: { name: string; seconds: number }[]
  seconds?: number
  stopped_phase?: string | null
  error?: string | null
  error_text?: string | null
  error_hint?: string | null
  error_action?: ErrorAction | null
}

/** The latest deep-search round from any process (system notifications). */
export interface RoundNotice {
  session: string
  question: string
  batches: number
  event: "start" | "next" | null
  state: "running" | "idle" | "failed" | "interrupted" | null
  phase: string | null
  started: number | null
  updated: number | null
  seconds: number | null
}

interface BackendInfo {
  port: number
  token: string
}

let backend: Promise<BackendInfo> | null = null

function getBackend(): Promise<BackendInfo> {
  // In the Tauri window the shell knows where the backend is; in a plain browser
  // (vite dev without Tauri) give it as ?port=…&token=… in the address.
  if (!backend) {
    const p = "__TAURI_INTERNALS__" in window
      ? invoke<BackendInfo>("backend")
      : Promise.resolve(Object.fromEntries(new URLSearchParams(location.search)) as unknown as BackendInfo)
    backend = p.catch((err) => {
      backend = null
      throw err
    })
  }
  return backend
}

/** A failed backend call; ``message`` is the backend's ``detail`` (already user-facing text where it can be). */
export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

/** Text to show for a failed call: the backend's own words, or a generic sentence (docs/dev/UI_COPY.md section 7). */
export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 404 && e.message === "Not Found") return "后台版本与界面不一致。重启 LitLoop 后重试"
    return e.message
  }
  return "无法连接后台。重启 LitLoop 后重试"
}

const GET_RETRY_DELAYS = [100, 250, 500]

async function call<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const { port, token } = await getBackend()
  const verb = method ?? (body === undefined ? "GET" : "POST")
  const maxAttempts = verb === "GET" ? GET_RETRY_DELAYS.length + 1 : 1
  let res: Response | undefined
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    try {
      res = await fetch(`http://127.0.0.1:${port}${path}`, {
        method: verb,
        headers: { "X-LitLoop-Token": token, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
        body: body === undefined ? undefined : JSON.stringify(body),
      })
      break
    } catch (err) {
      if (attempt >= maxAttempts - 1) throw err
      await new Promise((resolve) => setTimeout(resolve, GET_RETRY_DELAYS[attempt]))
    }
  }
  if (!res!.ok) {
    const text = await res!.text()
    let detail = text
    try {
      const d = JSON.parse(text).detail
      if (typeof d === "string") detail = d
    } catch { /* not JSON: keep the text */ }
    throw new ApiError(res!.status, detail || `HTTP ${res!.status}`)
  }
  return res!.json() as Promise<T>
}

export interface BatchOp {
  doi?: string | null
  title?: string | null
  relevance?: Relevance | null
  decision?: Item["decision"]
  reject_reason?: string | null
  clear_user_relevance?: boolean
  delete_if_unrated?: boolean
}

export interface BatchPrevious {
  doi?: string | null
  title?: string | null
  existed: boolean
  relevance?: Relevance | null
  user_relevance?: Relevance | null
  decision?: Item["decision"]
  reject_reason?: string | null
}

export interface BatchResult {
  updated: number
  skipped: number
  edited: number
  previous: BatchPrevious[]
}

export interface RunUsage {
  input_tokens: number
  output_tokens: number
  total_tokens: number
  cache_read_tokens?: number
  currency?: string | null
  estimated?: number | null
  cost_text?: string | null
  by_model?: Record<string, { input_tokens: number; output_tokens: number; total_tokens: number }>
}

export interface ProviderPreset {
  id: string
  label: string
  protocol: "openai" | "anthropic"
  base_url: string
  model: string
  plan_model: string
  rate_model: string
  needs_key: boolean
  note: string
  link: string
}

export interface SessionOrigin {
  source: "app" | "external"
  harness: string | null
  harness_label: string | null
  agent_session: string | null
  can_resume_same_chat: boolean
  last_run: {
    run: string
    state: string
    started: string
    finished?: string | null
    harness?: string | null
    harness_label?: string | null
    agent_session?: string | null
    resumed_chat?: boolean
    prompt?: string | null
    result?: string | null
    error?: string | null
    usage?: RunUsage | null
  } | null
  continue_prompt: string
  changed_ratings: number
}

export const api = {
  sessions: () => call<SessionListEntry[]>("/api/sessions"),
  roundNotice: () => call<RoundNotice | null>("/api/screening/notice"),
  session: (id: string) => call<{ record: SessionRecord; summary: Summary | null; resumable?: boolean; origin?: SessionOrigin }>(`/api/sessions/${encodeURIComponent(id)}`),
  progress: (id: string) => call<Progress | null>(`/api/sessions/${encodeURIComponent(id)}/progress`),
  rate: (id: string, paper: { doi?: string; title: string }, relevance: Relevance | null) =>
    call<{ item: Item | null; edited: number }>(`/api/sessions/${encodeURIComponent(id)}/rating`,
      { doi: paper.doi ?? null, title: paper.title, relevance }),
  decide: (id: string, paper: { doi?: string; title: string }, decision: Item["decision"], reason?: string) =>
    call<{ item: Item }>(`/api/sessions/${encodeURIComponent(id)}/decision`,
      { doi: paper.doi ?? null, title: paper.title, decision, reason: reason ?? null }),
  batch: (id: string, ops: BatchOp[]) =>
    call<BatchResult>(`/api/sessions/${encodeURIComponent(id)}/batch`, { ops }),
  translation: () => call<TranslationInfo>("/api/translation"),
  next: (id: string) => call<{ started: boolean }>(`/api/sessions/${encodeURIComponent(id)}/next`, {}),
  resume: (id: string, batches = 0, forceNew = false) => call<SearchRun>(`/api/sessions/${encodeURIComponent(id)}/resume`, { batches, force_new: forceNew }),
  translate: (id: string, paper: { doi?: string; title: string }) =>
    call<{ abstract_zh: string }>(`/api/sessions/${encodeURIComponent(id)}/translate`, { doi: paper.doi ?? null, title: paper.title }),
}

/** Who translates abstracts, which ratings without asking, and whether the app can (a key is set). */
export interface TranslationInfo {
  provider: "builtin" | "deepseek" | "deepl" | "agent"
  auto: Relevance[]
  ready: boolean
}

/** The rating that counts: the user's, if they changed it, else the agent's. */
export const rating = (it: Item) => it.user_relevance ?? it.relevance

/** The same key the backend uses to find a paper: DOI, or the title's letters and digits. */
export const paperKey = (p: { doi?: string; title?: string }) =>
  p.doi ? p.doi.toLowerCase() : "title:" + (p.title ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "")

// ------------------------------------------------------------------ glossary

/** One entry of the glossary (docs/dev/APP_DATA.md): several wordings of one meaning. */
export interface GlossaryEntry {
  id: string
  terms: string[]
  status: "active" | "suggested"
  source: "user" | "agent" | "auto"
  note: string
  added: string
  /** Auto suggestions: in how many abstracts it was written this way. */
  papers?: number
}

export const glossaryApi = {
  list: () => call<{ active: GlossaryEntry[]; suggested: GlossaryEntry[] }>("/api/glossary"),
  add: (terms: string[], note: string) => call<GlossaryEntry>("/api/glossary", { terms, note }),
  update: (id: string, change: { terms?: string[]; note?: string; confirm?: boolean }) =>
    call<GlossaryEntry>(`/api/glossary/${encodeURIComponent(id)}`, change),
  remove: (id: string) => call<{ deleted: string }>(`/api/glossary/${encodeURIComponent(id)}/delete`, {}),
  builtin: (q: string) => call<BuiltinTerms>(`/api/glossary/builtin?q=${encodeURIComponent(q)}`),
  switchBuiltin: (id: string, enabled: boolean) => call<{ id: string; disabled: boolean }>("/api/glossary/builtin", { id, enabled }),
}

/** Built-in wordings: element symbol and name ("element:Al"), British and American spellings ("spelling:aluminum"). */
export interface BuiltinTerm {
  id: string
  terms: string[]
  disabled: boolean
}

export interface BuiltinTerms {
  elements: BuiltinTerm[]
  /** Only for a search: the spellings of words starting with it. */
  spelling: BuiltinTerm[]
  spelling_disabled: BuiltinTerm[]
}

// ------------------------------------------------------------------ settings

export interface SettingField {
  key: string
  label: string
  type: "secret" | "text" | "email" | "path" | "bool" | "select"
  /** For a path: what the chooser next to it picks. */
  pick?: "dir" | "file"
  value: string | boolean | null
  set: boolean
  source: "file" | "env" | "default"
  env?: string
  help?: string
  placeholder?: string
  link?: string
  warn?: boolean
  advanced?: boolean
  hidden?: boolean
  show_when?: { key: string; value: string | boolean }
  options?: [string, string][]
}

export interface SettingGroup {
  id: string
  title: string
  test?: string
  /** Run the check as soon as the group opens, even when it has fields. */
  auto?: boolean
  fields: SettingField[]
}

export interface TestResult {
  name: string
  ok: boolean | null // null: not configured, nothing to test
  detail: string
  cost?: string
  lines?: { label: string; value: string; note?: string }[]
  guides?: Guide[]
  /** Something to install or fix from here (e.g. the layout model). */
  action?: { key: string; label: string }
}

export interface Guide {
  title: string
  steps: string[]
  copy?: { label: string; lines: string[] }[]
  note?: string
}

export interface ProviderUsage {
  requests_today: number
  credits_today: number
  throttled_today: number
  remaining: number | null
  limit: number | null
  resets_at: string | null
  checked_at: string | null
}

export interface ComponentStatus {
  key: string
  installed: boolean
  state: "idle" | "running" | "done" | "failed"
  stage: string | null
  elapsed: number | null
  line: string | null
  ok: boolean | null
  log: string | null
}

export interface AppUpdateInfo {
  current: string
  latest: string | null
  available: boolean
  url: string | null
  notes: string | null
  error: string | null
}

export interface HarnessInfo {
  id: "claude" | "workbuddy" | "dsh" | "codex" | "antigravity" | "claude_desktop" | "cursor" | "builtin" | "custom"
  label: string
  detected: boolean
  selected: boolean
  binary: string | null
  version: string | null
  mcp_configured: boolean
  skill_installed: boolean
  can_sync: boolean
  can_resume: boolean
  can_select?: boolean
  supports_skill?: boolean
  detail: string
}

export interface HarnessSyncResult {
  ok: boolean
  harness: HarnessInfo
  message: string
  files: string[]
}

export interface RouteProbeStat {
  ok: boolean
  status: number
  ms: number
  error: string
}

export interface AcademicRouteSite {
  name: string
  host: string
  campus_sensitive: boolean
  direct: RouteProbeStat
  proxy: RouteProbeStat | null
  recommendation: "direct" | "proxy" | "unavailable"
  reason: string
  currently_proxied: boolean
}

export interface RouteBenchmarkResponse {
  proxy_url: string
  is_campus: boolean
  configured_hosts: string[]
  recommended_hosts: string[]
  sites: AcademicRouteSite[]
}

export type RouteBenchmarkEvent =
  | { type: "start"; total: number; proxy_url: string; is_campus: boolean; configured_hosts: string[] }
  | { type: "site"; done: number; total: number; site: AcademicRouteSite }
  | { type: "done"; report: RouteBenchmarkResponse }

export interface SchoolItem {
  name: string
  province: string
  host: string
  type: string
}

export interface SchoolStatus {
  enabled: boolean
  school: string
  base_url: string
  has_cookies: boolean
  cookie_count: number
  session_valid: boolean | null
  session_state?: "unchecked" | "valid" | "expired" | "unreachable" | "none"
  is_campus?: boolean
  message?: string
}

export const settingsApi = {
  list: () => call<SettingGroup[]>("/api/settings"),
  save: (key: string, value: unknown) => call<SettingField>("/api/settings", { key, value }),
  onboarding: () => call<{ done: boolean; steps: { group: string; intro: string }[] }>("/api/onboarding"),
  finishOnboarding: () => call<{ done: boolean }>("/api/onboarding", { done: true }),
  test: (group: string) => call<{ results: TestResult[]; seconds: number }>(`/api/settings/test/${group}`, {}),
  installComponent: (key: string) => call<{ ok: boolean; log: string }>(`/api/components/${key}/install`, {}),
  componentStatus: (key: string) => call<ComponentStatus>(`/api/components/${encodeURIComponent(key)}/status`),
  checkAppUpdate: (fresh = false) => call<AppUpdateInfo>(`/api/app-update${fresh ? "?fresh=true" : ""}`),
  updates: () => call<{ name: string; installed: string; latest: string; how: string }[]>("/api/updates"),
  diagnostics: () => call<{ path: string; size: number }>("/api/diagnostics", {}),
  dataDir: () => call<{ path: string; exists: boolean }>("/api/data-dir"),
  quota: () => call<Record<string, ProviderUsage>>("/api/quota"),
  openalex: (fresh = false) => call<{ credits_used?: number; credits_remaining?: number; credits_limit?: number; resets_at?: string; has_key?: boolean; error?: string } | null>(`/api/quota/openalex${fresh ? "?fresh=true" : ""}`),
  harnesses: () => call<HarnessInfo[]>("/api/harnesses"),
  syncHarness: (id: string) => call<HarnessSyncResult>(`/api/harnesses/${encodeURIComponent(id)}/sync`, {}),
  selectHarness: (id: string) => call<HarnessInfo[]>(`/api/harnesses/${encodeURIComponent(id)}/select`, {}),
  builtinPresets: () => call<ProviderPreset[]>("/api/builtin-agent/presets"),
  applyBuiltinPreset: (preset: string) => call<SettingField[]>("/api/builtin-agent/preset", { preset }),
  benchmarkRoutes: (proxyUrl = "", isCampus?: boolean) =>
    call<RouteBenchmarkResponse>("/api/network/route-benchmark", { proxy_url: proxyUrl, is_campus: isCampus }),
  benchmarkRoutesStream: async (
    proxyUrl: string,
    isCampus: boolean | undefined,
    onEvent: (ev: RouteBenchmarkEvent) => void,
    signal?: AbortSignal,
  ): Promise<void> => {
    const { port, token } = await getBackend()
    const res = await fetch(`http://127.0.0.1:${port}/api/network/route-benchmark/stream`, {
      method: "POST",
      headers: {
        "X-LitLoop-Token": token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ proxy_url: proxyUrl, is_campus: isCampus }),
      signal,
    })
    if (!res.ok) {
      const text = await res.text()
      let detail = text
      try {
        const d = JSON.parse(text).detail
        if (typeof d === "string") detail = d
      } catch { /* not JSON: keep the text */ }
      throw new ApiError(res.status, detail || `HTTP ${res.status}`)
    }
    if (!res.body) return
    const reader = res.body.getReader()
    const decoder = new TextDecoder("utf-8")
    let buffer = ""
    const emitBlock = (block: string) => {
      const dataLines: string[] = []
      for (const rawLine of block.split(/\r?\n/)) {
        if (rawLine.startsWith("data:")) {
          dataLines.push(rawLine.slice(5).trimStart())
        }
      }
      if (!dataLines.length) return
      const payload = dataLines.join("\n").trim()
      if (!payload) return
      try {
        onEvent(JSON.parse(payload) as RouteBenchmarkEvent)
      } catch { /* ignore malformed frame */ }
    }
    while (true) {
      const { value, done } = await reader.read()
      if (value) {
        buffer += decoder.decode(value, { stream: !done })
        const parts = buffer.split(/\r?\n\r?\n/)
        buffer = parts.pop() ?? ""
        for (const part of parts) emitBlock(part)
      }
      if (done) break
    }
    const tail = buffer + decoder.decode()
    if (tail.trim()) emitBlock(tail)
  },
  applyHostProxy: (proxyUrl: string, hosts: string[]) =>
    call<{ ok: boolean; proxy_url: string; hosts: string[] }>("/api/network/host-proxy", { proxy_url: proxyUrl, hosts }),
  schools: (q = "") => call<{ total: number; schools: SchoolItem[] }>(`/api/schools?q=${encodeURIComponent(q)}`),
  selectSchool: (school: string) =>
    call<{ ok: boolean; school: string; province: string; host: string; fields: SettingField[] }>("/api/schools/select", { school }),
  schoolStatus: (validate = false) =>
    call<SchoolStatus>(`/api/schools/status${validate ? "?validate=true" : ""}`),
  schoolLogin: () => call<{ ok: boolean; message: string }>("/api/schools/login", {}),
}

// ------------------------------------------------------------------ downloads

export interface DownloadItem {
  doi: string
  title: string
  year?: number | null
  journal?: string | null
  /** "queued": in its publisher's queue of a long list, until the user starts that queue. */
  status: "waiting" | "queued" | "done" | "failed"
  /** Names the paper's queue in a long list (from OpenAlex). */
  publisher?: string | null
  /** A lane did not get it; the next lane is trying (download_jobs). */
  retrying?: boolean
  /** Where it is now, while the job runs ("Sci-Hub 有下载链接，正在核对"). */
  stage?: string | null
  /** What the user should know about the file (a chapter delivered as its whole book). */
  note?: string | null
  pdf_verified?: boolean | null
  pdf_verify_warning?: string | null
  source?: string | null
  file?: string | null
  error?: string | null
  /** Shown in the app (docs/dev/UI_COPY.md section 7); the raw error goes in the tooltip. */
  error_text?: string | null
  error_hint?: string | null
  error_action?: ErrorAction | null
  /** The ways it was tried (quick API misses left out), see docs/dev/APP_DATA.md. */
  attempts?: DownloadStep[] | null
  zotero?: {
    status: "pushing" | "added" | "reused" | "no_pdf" | "failed"
    key?: string | null
    error?: string | null
    error_text?: string | null
    error_hint?: string | null
    error_action?: ErrorAction | null
  } | null
}

export interface DownloadStep {
  source: string
  route: "free" | "school" | null
  seconds: number
  ok: boolean
  /** Why it failed, in plain words. */
  why?: string | null
}

/** "queued": a long list whose papers wait in publisher queues for the user to start. */
export type JobState = "running" | "queued" | "done" | "cancelled" | "failed" | "interrupted"

export interface DownloadJobEntry {
  job: string
  title: string
  session?: string | null
  state: JobState
  created: string
  finished?: string | null
  total: number
  done: number
  failed: number
  /** Papers waiting in the list's publisher queues. */
  queued?: number
}

export interface DownloadJob extends Omit<DownloadJobEntry, "total" | "done" | "failed" | "queued"> {
  output_dir: string
  error?: string | null
  /** Shown in the app (docs/dev/UI_COPY.md section 7); the raw error goes in the tooltip. */
  error_text?: string | null
  error_hint?: string | null
  error_action?: ErrorAction | null
  items: DownloadItem[]
  zotero?: {
    state: "running" | "done" | "failed" | "interrupted"
    collection: string
    error?: string | null
    error_text?: string | null
    error_hint?: string | null
    error_action?: ErrorAction | null
  } | null
  /** Where a push goes unless another collection is chosen. */
  zotero_default: string
  /** A long list's papers left for the user, one queue per publisher, the largest first. */
  queues?: { publisher: string; count: number }[]
}

export interface ZoteroCollection { key: string; name: string; parent: string | null; path: string }

/** The engine's process-wide report while a job runs (progress_reporter). */
export interface LiveDownload {
  total: number
  done: number
  success: number
  failed: number
  current?: string
  phase?: string
  attention?: Record<string, { message: string; current?: string }>
  /** The task's name ("文献下载", "出版商下载 · Elsevier"); set for downloads run outside the app. */
  task?: string
  /** When the task started (local time, ISO without zone). */
  started_at?: string
}

/** The latest download report, running or finished, from any process (system notifications). */
export interface DownloadNotice {
  task?: string
  status: "running" | "done"
  total: number
  done: number
  success: number
  failed: number
  started_at?: string
  finished_at?: string
  attention?: Record<string, { message: string; current?: string }>
}

export interface PendingGroup {
  session: string
  question: string
  papers: { doi: string; title?: string; year?: number | null; journal?: string | null }[]
}

/** One screening session in the history page (screening.history). */
export interface HistoryEntry {
  session: string
  question: string
  mode: string
  created: string
  updated: string
  items: number
  by_relevance: Record<string, number>
  selected: { doi?: string; title: string; year?: number | null; journal?: string | null; journal_rank?: string | null }[]
}

/** How a screening session's papers moved from hits to picks (PRISMA-style). */
export interface PrismaSummary {
  session: string
  question: string
  mode: string
  searches: { query: string; time: string; results: number; new: number }[]
  identified: number
  duplicates: number
  screened: number
  by_relevance: Record<string, number>
  included: number
  excluded: number
  low_without_decision: number
  reasons: { reason: string; count: number }[]
}

/** What one check of a saved search brought back (a quick-search hit). */
export interface SearchHit {
  doi?: string | null
  title: string
  year?: number | null
  journal?: string | null
  journal_rank?: string | null
  authors?: string[]
  abstract?: string
  cited_by_count?: number
}

export interface WatchMergeResult {
  session: string
  added: number
  total: number
  scored: boolean
  by_relevance: Record<string, number>
  note?: string
}

export interface Watch {
  id: string
  question: string
  query: string
  session: string
  created: string
  checked: string
  last_new: number
  seen_count: number
  already_exists?: boolean
  pending_new?: SearchHit[]
  pending_count?: number
}

export interface WatchProgress {
  running: boolean
  done: number
  total: number
  found: number
  elapsed_s: number
  text: string
}

/** Saved searches: check one to get only the papers it has not shown yet. */
export const watchesApi = {
  list: () => call<Watch[]>("/api/watches"),
  add: (session: string) => call<Watch>("/api/watches", { session }),
  remove: (id: string) => call<{ removed: boolean }>(`/api/watches/${encodeURIComponent(id)}`, undefined, "DELETE"),
  /** Check the watches that are older than the configured days (once, when the app opens). */
  checkDue: () =>
    call<{ checked: { id: string; question: string; found?: number; new: number; error?: string }[]; new_total: number }>(
      "/api/watches/check-due", {}),
  check: (id: string) =>
    call<{ id: string; checked: string; found: number; new: SearchHit[]; pending_new?: SearchHit[] }>(
      `/api/watches/${encodeURIComponent(id)}/check`, {}),
  progress: (id: string) => call<WatchProgress | null>(`/api/watches/${encodeURIComponent(id)}/progress`),
  dismiss: (id: string) => call<{ dismissed: boolean }>(`/api/watches/${encodeURIComponent(id)}/dismiss`, {}),
  merge: (id: string, papers: SearchHit[], score = true) =>
    call<WatchMergeResult>(`/api/watches/${encodeURIComponent(id)}/merge`, { papers, score }),
}

export interface DualReviewDisagreement {
  n?: number | null
  doi?: string | null
  title: string
  year?: number | null
  journal?: string
  r1_decision: "selected" | "rejected"
  r2_decision: "selected" | "rejected"
  r1_reason?: string
  r2_reason?: string
}

export interface DualReviewReport {
  session: string
  total_items: number
  compared: number
  both_include: number
  r1_only: number
  r2_only: number
  both_exclude: number
  undecided_r1: number
  undecided_r2: number
  unmatched_r2: number
  agreement_rate: number | null
  kappa: number | null
  kappa_label: string
  disagreements: DualReviewDisagreement[]
}

export const historyApi = {
  list: () => call<HistoryEntry[]>("/api/history"),
  prisma: (id: string) => call<PrismaSummary>(`/api/sessions/${encodeURIComponent(id)}/prisma`),
  prismaExport: (id: string) =>
    call<{ file: string }>(`/api/sessions/${encodeURIComponent(id)}/prisma/export`, {}),
  reproExport: (id: string) =>
    call<{ file: string }>(`/api/sessions/${encodeURIComponent(id)}/reproducibility/export`, {}),
  blindReviewExport: (id: string) =>
    call<{ file: string; count: number }>(`/api/sessions/${encodeURIComponent(id)}/blind-review/export`, {}),
  compareDualReview: (id: string, rawJson: string) =>
    call<DualReviewReport>(`/api/sessions/${encodeURIComponent(id)}/dual-review/compare`, { raw_json: rawJson }),
  export: (id: string, format: "bibtex" | "ris" | "doi", which: "selected" | "high" = "selected") =>
    call<{ file: string; count: number }>(`/api/sessions/${encodeURIComponent(id)}/export`, { format, which }),
}

/** The app's search form (agent_runner.build_prompt). */
export interface SearchForm {
  question: string
  criteria: string
  mode: "quick" | "deep"
  limit: number
  batches: number
  year_from: number | null
  year_to: number | null
  max_cas_zone: number | null
  max_jcr_quartile: number | null
  exclude_warning: boolean
  seeds: string
  seed_collection: string
  planned_queries?: string[]
  planned_core_terms?: string[]
}

export interface SearchPlan {
  queries: string[]
  core_terms: string[]
  criteria: string[]
  estimated_credits: string
  credit_note: string
  model: string
  usage?: RunUsage | null
}

/** A search the app sent to the agent: agent_runs/<run>.json. */
export interface SearchRun {
  run: string
  state: "running" | "done" | "failed" | "cancelled" | "interrupted"
  started: string
  finished?: string
  question: string
  mode: string
  doing: string | null
  events?: { t: string; text: string }[]
  session: string | null
  resumed_from?: string | null
  harness?: string | null
  harness_label?: string | null
  agent_session?: string | null
  resumed_chat?: boolean
  prompt?: string | null
  result: string | null
  error: string | null
  usage?: RunUsage | null
}

export const searchApi = {
  plan: (form: SearchForm) => call<SearchPlan>("/api/searches/plan", form),
  start: (form: SearchForm) => call<SearchRun>("/api/searches", form),
  resume: (session: string, batches = 0, forceNew = false) => call<SearchRun>(`/api/sessions/${encodeURIComponent(session)}/resume`, { batches, force_new: forceNew }),
  list: () => call<SearchRun[]>("/api/searches"),
  get: (run: string) => call<SearchRun>(`/api/searches/${encodeURIComponent(run)}`),
  cancel: (run: string) => call<{ cancelled: boolean }>(`/api/searches/${encodeURIComponent(run)}/cancel`, {}),
}

/** What /api/downloads/parse found in pasted text. */
export interface PastedList {
  papers: { doi: string }[]
  unrecognized: string[]
  unrecognized_count: number
  too_many: boolean
  downloaded: string[]
}

/** A pasted line looked up on Crossref: found (doi, title) or not. */
export interface ResolvedLine {
  line: string
  doi?: string
  title?: string
  year?: number | null
  downloaded?: boolean
}

export const downloadsApi = {
  list: () => call<{ jobs: DownloadJobEntry[]; running: string | null; live: LiveDownload | null; external: LiveDownload | null; pushing: string | null; output_dir: string }>("/api/downloads"),
  pending: () => call<PendingGroup[]>("/api/downloads/pending"),
  notice: () => call<DownloadNotice | null>("/api/downloads/notice"),
  job: (id: string) => call<DownloadJob>(`/api/downloads/${encodeURIComponent(id)}`),
  start: (papers: PendingGroup["papers"], title: string, session?: string, zoteroTarget?: string, opts?: { force?: boolean }) =>
    call<DownloadJob>("/api/downloads", {
      papers,
      title,
      session: session ?? null,
      zotero_target: zoteroTarget ?? null,
      ...(opts?.force ? { force: true } : {}),
    }),
  parse: (text: string) => call<PastedList>("/api/downloads/parse", { text }),
  resolve: (lines: string[]) => call<{ results: ResolvedLine[] }>("/api/downloads/resolve", { lines }),
  cancel: () => call<{ cancelled: boolean }>("/api/downloads/cancel", {}),
  skip: (doi: string) => call<{ skipped: boolean }>("/api/downloads/skip", { doi }),
  startQueue: (job: string, publisher: string) =>
    call<DownloadJob>(`/api/downloads/${encodeURIComponent(job)}/queue`, { publisher }),
  open: (path: string) => call<{ opened: string }>("/api/open", { path }),
  push: (job: string, collection: string) => call<DownloadJob>(`/api/downloads/${encodeURIComponent(job)}/zotero`, { collection, tags: [] }),
  collections: () => call<ZoteroCollection[]>("/api/zotero/collections"),
}

// ------------------------------------------------------------------ zotero

export interface ZoteroPendingGroup {
  job: string
  title: string
  created: string
  collection: string
  papers: { doi: string; title?: string; year?: number | null; journal?: string | null; zotero?: string | null }[]
}

export interface ZoteroHistoryEntry {
  job: string
  title: string
  state: "running" | "done" | "failed" | "interrupted"
  collection: string
  started?: string
  finished?: string | null
  error?: string | null
  /** Shown in the app (docs/dev/UI_COPY.md section 7); the raw error goes in the tooltip. */
  error_text?: string | null
  added: number
  reused: number
  no_pdf: number
  failed: number
}

export interface ZoteroOverview {
  running: boolean
  mcp: string | null
  pending: ZoteroPendingGroup[]
  history: ZoteroHistoryEntry[]
  pushing: string | null
}

/** How zotero-mcp writes: local (recommended), web, hybrid (local reads, web writes) or none. */
export type WriteMode = "local" | "web" | "hybrid" | "none"

export interface ZoteroCheckItem {
  key: string
  title: string
  doi: string
  year: number | null
  journal: string | null
  state: "ok" | "missing" | "empty"
  empty_attachments: string[]
  local_pdf: string | null
}

export const zoteroApi = {
  overview: () => call<ZoteroOverview>("/api/zotero"),
  writeMode: () => call<{ mode: WriteMode | null; local_supported?: boolean | null }>("/api/zotero/write-mode"),
  authorize: () => call<{ mode: WriteMode | null; ok: boolean; message?: string | null }>("/api/zotero/authorize", {}),
  check: (key: string) => call<{ items: ZoteroCheckItem[] }>("/api/zotero/check", { key }),
  repair: (it: ZoteroCheckItem, attach: boolean) =>
    call<{ trashed: string[]; attached: boolean }>("/api/zotero/repair",
      { item_key: it.key, doi: it.doi, trash: it.empty_attachments, attach }),
}

// ------------------------------------------------------------------ built-in agent chat

export interface AgentActionCard {
  id: string
  kind: "start_search" | "resume_search" | "download" | "retry_download" | "zotero_push" | "add_glossary" | "batch_screen" | "start_synthesis" | "add_steering_note"
  title: string
  summary: string
  params: Record<string, unknown>
  status: "pending" | "running" | "confirmed" | "cancelled" | "failed"
  result?: Record<string, unknown> | null
}

export interface AgentMessage {
  id: number
  session_id: string
  role: "user" | "assistant"
  content: string
  actions: AgentActionCard[]
  usage?: RunUsage | null
  created: string
}

export interface SteeringNote {
  id: number
  session_id: string
  note: string
  active: boolean
  created: string
}

export type ReasoningEffort = "off" | "low" | "medium" | "high"

export interface AgentModelInfo {
  provider: string
  protocol: string
  preset: string
  base_url: string
  model: string
  plan_model: string
  rate_model: string
  reasoning_effort: ReasoningEffort
  suggestions: string[]
}

export interface AgentViewContext {
  current_paper?: {
    doi?: string | null
    title?: string
    year?: number | string | null
    journal?: string | null
    relevance?: string | null
    user_relevance?: string | null
    reason?: string | null
    abstract?: string | null
  } | null
}

export type AgentChatEvent =
  | { type: "user_message"; message: AgentMessage }
  | { type: "delta"; text: string }
  | { type: "reasoning"; text: string }
  | { type: "tool"; name: string; label?: string }
  | { type: "action"; action: AgentActionCard }
  | { type: "done"; message: AgentMessage }
  | { type: "error"; error: string }

function parseSseBlock(block: string): AgentChatEvent | null {
  const dataLines: string[] = []
  for (const rawLine of block.split(/\r?\n/)) {
    if (rawLine.startsWith("data:")) {
      dataLines.push(rawLine.slice(5).trimStart())
    }
  }
  if (!dataLines.length) return null
  const payload = dataLines.join("\n").trim()
  if (!payload) return null
  try {
    return JSON.parse(payload) as AgentChatEvent
  } catch {
    return null
  }
}

export const agentChatApi = {
  load: (sessionId: string) =>
    call<{ session_id: string; messages: AgentMessage[]; steering_notes: SteeringNote[]; model_info?: AgentModelInfo }>(
      `/api/agent/chat/${encodeURIComponent(sessionId)}`,
    ),
  clear: (sessionId: string) =>
    call<{ cleared: number }>(`/api/agent/chat/${encodeURIComponent(sessionId)}/clear`, {}),
  truncate: (sessionId: string, fromMessageId: number) =>
    call<{ deleted: number }>(`/api/agent/chat/${encodeURIComponent(sessionId)}/truncate`, {
      from_message_id: fromMessageId,
    }),
  confirmAction: (sessionId: string, messageId: number, actionId: string, params?: Record<string, unknown>) =>
    call<{ ok: boolean; action: AgentActionCard; result?: Record<string, unknown>; error?: string | null }>(
      "/api/agent/actions/confirm",
      { session_id: sessionId, message_id: messageId, action_id: actionId, params },
    ),
  cancelAction: (sessionId: string, messageId: number, actionId: string) =>
    call<{ action: AgentActionCard }>(
      "/api/agent/actions/cancel",
      { session_id: sessionId, message_id: messageId, action_id: actionId },
    ),
  addSteering: (sessionId: string, note: string) =>
    call<SteeringNote>(`/api/agent/steering/${encodeURIComponent(sessionId)}`, { note }),
  removeSteering: (noteId: number) =>
    call<{ removed: boolean }>(`/api/agent/steering/${noteId}`, undefined, "DELETE"),
  stream: async (
    sessionId: string,
    message: string,
    view: AgentViewContext | undefined,
    onEvent: (ev: AgentChatEvent) => void,
    signal?: AbortSignal,
    options?: { model?: string; reasoning_effort?: ReasoningEffort },
  ): Promise<void> => {
    const { port, token } = await getBackend()
    const payload: Record<string, unknown> = { message, view }
    if (options?.model) payload.model = options.model
    if (options?.reasoning_effort) payload.reasoning_effort = options.reasoning_effort
    const res = await fetch(`http://127.0.0.1:${port}/api/agent/chat/${encodeURIComponent(sessionId)}/stream`, {
      method: "POST",
      headers: {
        "X-LitLoop-Token": token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal,
    })
    if (!res.ok) {
      const text = await res.text()
      let detail = text
      try {
        const d = JSON.parse(text).detail
        if (typeof d === "string") detail = d
      } catch { /* not JSON: keep the text */ }
      throw new ApiError(res.status, detail || `HTTP ${res.status}`)
    }
    if (!res.body) return
    const reader = res.body.getReader()
    const decoder = new TextDecoder("utf-8")
    let buffer = ""
    while (true) {
      const { value, done } = await reader.read()
      if (value) {
        buffer += decoder.decode(value, { stream: !done })
        const parts = buffer.split(/\r?\n\r?\n/)
        buffer = parts.pop() ?? ""
        for (const part of parts) {
          const ev = parseSseBlock(part)
          if (ev) onEvent(ev)
        }
      }
      if (done) break
    }
    const tail = buffer + decoder.decode()
    if (tail.trim()) {
      for (const part of tail.split(/\r?\n\r?\n/)) {
        const ev = parseSseBlock(part)
        if (ev) onEvent(ev)
      }
    }
  },
}

/** Best-effort client error reporter into backend rotating log; completely silent on failure. */
export function reportClientError(
  source: string,
  message: string,
  stack = "",
  context = "",
  level: "error" | "warning" | "info" = "error",
): void {
  void getBackend()
    .then(({ port, token }) =>
      fetch(`http://127.0.0.1:${port}/api/client-log`, {
        method: "POST",
        headers: {
          "X-LitLoop-Token": token,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ level, source, message, stack, context }),
      }),
    )
    .catch(() => {})
}

export interface SynthesisColumn {
  key: string
  label: string
  unit: string
  description: string
}

export interface SynthesisCellProvenance {
  value: string
  quote: string
  coord: string
  pages: number[]
  verified: boolean
  si_source?: string
}

export interface SynthesisRow {
  doi: string
  pdf_path: string
  relevant: boolean
  cited_pages: number[]
  filled_count: number
  cells: Record<string, string>
  provenance?: Record<string, SynthesisCellProvenance>
  si_files?: string[]
  captions_count?: number
}

export interface SynthesisDraft {
  draft: string
  body: string
  references: string
  papers_used: number
  references_count: number
  style: "comparison" | "related_work"
  language: "zh" | "en"
  focus?: string
  usage?: RunUsage | null
  updated?: string
}

export interface SynthesisResult {
  session?: string
  updated?: string
  question: string
  schema_def?: SynthesisColumn[]
  columns: string[]
  rows: SynthesisRow[]
  failures: { label?: string; doi?: string; pdf_path?: string; error: string }[]
  cancelled: boolean
  draft?: SynthesisDraft | null
  stats: { total: number; succeeded: number; failed: number; irrelevant: number }
}

export interface SynthesisPaperOption {
  n: number | null
  doi: string
  title: string
  authors: string[]
  year: number | null
  journal: string
  label: string
  relevance: string
  decision: string | null
  pdf_path: string
  pdf_exists: boolean
}

export interface SynthesisRunState {
  session: string
  state: "running" | "cancelling" | "done" | "cancelled" | "error" | "idle"
  done: number
  total: number
  succeeded: number
  failed: number
  current: string
  started_at?: string
  finished_at?: string
  error?: string | null
}

export interface SynthesisOverview {
  session: string
  question: string
  criteria: string[]
  default_schema: SynthesisColumn[]
  saved: SynthesisResult | null
  running: SynthesisRunState | null
  papers: SynthesisPaperOption[]
}

export interface PageEvidence {
  pdf_path: string
  page: number
  total_pages: number
  text: string
  quote: string
  match_start: number
  match_end: number
  verified: boolean
}

export const synthesisApi = {
  get: (session: string) => call<SynthesisOverview>(`/api/synthesis/${encodeURIComponent(session)}`),
  start: (session: string, payload: { schema?: SynthesisColumn[]; dois?: string[] }) =>
    call<SynthesisRunState>(`/api/synthesis/${encodeURIComponent(session)}/start`, payload),
  cancel: (session: string) =>
    call<SynthesisRunState>(`/api/synthesis/${encodeURIComponent(session)}/cancel`, {}),
  exportTable: (session: string, format: "markdown" | "csv" | "json") =>
    call<{ format: string; filename: string; content: string }>(
      `/api/synthesis/${encodeURIComponent(session)}/export?format=${format}`,
    ),
  pageEvidence: (payload: { pdf_path: string; page: number; quote?: string }) =>
    call<PageEvidence>("/api/synthesis/page-evidence", payload),
  draft: (
    session: string,
    payload?: { focus?: string; style?: "comparison" | "related_work"; language?: "zh" | "en" },
  ) => call<SynthesisDraft>(`/api/synthesis/${encodeURIComponent(session)}/draft`, payload ?? {}),
}

// ------------------------------------------------------------------ citations

export interface CitationCheckStats {
  total_refs: number
  verified: number
  mismatch: number
  not_found: number
  total_claims: number
  supported: number
  partial: number
  unsupported: number
  insufficient_evidence: number
}

export interface CitationRefResult {
  key: string
  status: "verified" | "metadata_mismatch" | "not_found" | string
  discrepancies: string[]
  matched?: {
    doi?: string
    title?: string
    year?: number | null
  } | null
  source?: string | null
  error?: string | null
}

export interface CitationClaimResult {
  id: string
  sentence: string
  ref_key: string
  verdict: "supported" | "partial" | "unsupported" | "insufficient_evidence" | string
  quote: string
  coord: string
  quote_verified: boolean
  reason: string
}

export interface CitationCheckReport {
  stats: CitationCheckStats
  references: CitationRefResult[]
  claims: CitationClaimResult[]
  markdown: string
  json_text: string
  attached_pdfs: number
  layer2_enabled: boolean
  source_filename?: string
  extracted_chars?: number
}

export const citationsApi = {
  check: (payload: {
    text: string
    bib_text?: string
    session_id?: string
    verify_claims?: boolean
    max_workers?: number
  }) => call<CitationCheckReport>("/api/citations/check", payload),
  checkDocx: (payload: {
    filename?: string
    content_base64: string
    bib_text?: string
    session_id?: string
    verify_claims?: boolean
    max_workers?: number
  }) => call<CitationCheckReport>("/api/citations/check-docx", payload),
}

