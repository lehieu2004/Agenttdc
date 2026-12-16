// Mặc định gọi cùng địa chỉ với trang (/api/...); next.config.mjs chuyển tiếp sang máy chủ Python.
// Chỉ đặt NEXT_PUBLIC_API_URL khi máy chủ nằm ở một địa chỉ khác.
export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export interface CurrentUser {
  id: string;
  username: string;
  display_name: string;
  role: "HUMAN_DIRECTOR" | "SYSTEM_ADMIN" | "AGENT_SERVICE";
  department_id: string | null;
  is_active: boolean;
}

export interface Department {
  id: string;
  code: string;
  name: string;
}

export interface MediaTask {
  id: string;
  title: string;
  description: string;
  department_id: string;
  target_scope: string;
  status: string;
  created_at: string;
  assigned_agent_code?: string | null;
}

export interface ApprovalRequest {
  id: string;
  task_id: string;
  asset_version_id: string;
  version_id: string;
  approval_scope: string;
  approval_status: string;
  submitted_by_id: string;
  approved_by_id: string | null;
  approved_at: string | null;
  decision_note: string;
  created_at: string;
}

export interface AgentInfo {
  id: string;
  code: string;
  name: string;
  role_description: string;
  can_approve: boolean;
  is_active: boolean;
}

export interface AgentRunInfo {
  id: string;
  agent_code: string;
  task_id: string | null;
  status: string;
  model_used: string;
  output_summary: string;
  started_at: string;
  finished_at: string | null;
}

export interface AuditLogInfo {
  id: string;
  actor_id: string;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id: string;
  detail: string;
  created_at: string;
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function apiFetch<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(errBody.detail || `Request failed (${res.status})`, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export async function login(username: string, password: string): Promise<{ token: string; user: CurrentUser }> {
  return apiFetch("/api/auth/login", undefined, {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function logout(token: string): Promise<void> {
  await apiFetch("/api/auth/logout", token, { method: "POST" });
}

export async function fetchMe(token: string): Promise<CurrentUser> {
  return apiFetch("/api/auth/me", token);
}

export async function fetchDepartments(token: string): Promise<Department[]> {
  return apiFetch("/api/org/departments", token);
}

export async function fetchTasks(token: string): Promise<MediaTask[]> {
  return apiFetch("/api/tasks", token);
}

export async function createTask(
  token: string,
  payload: { title: string; description: string; department_id: string; target_scope: string }
): Promise<MediaTask> {
  return apiFetch("/api/tasks", token, {
    method: "POST",
    body: JSON.stringify({ ...payload, assigned_agent_code: "media_producer" }),
  });
}

export async function produceMediaForTask(token: string, taskId: string): Promise<unknown> {
  return apiFetch(`/api/media/tasks/${taskId}/produce`, token, { method: "POST" });
}

export async function fetchApprovals(token: string): Promise<ApprovalRequest[]> {
  return apiFetch("/api/approvals", token);
}

export async function fetchAgents(token: string): Promise<AgentInfo[]> {
  return apiFetch("/api/agents", token);
}

export async function fetchAgentRuns(token: string): Promise<AgentRunInfo[]> {
  return apiFetch("/api/agents/runs", token);
}

export async function fetchAuditLogs(token: string): Promise<AuditLogInfo[]> {
  return apiFetch("/api/audit/logs", token);
}

export async function decideApproval(
  token: string,
  requestId: string,
  decision: "APPROVED" | "REVISION_REQUIRED" | "REJECTED",
  note: string
): Promise<ApprovalRequest> {
  return apiFetch(`/api/approvals/${requestId}/decide`, token, {
    method: "POST",
    body: JSON.stringify({ decision, note }),
  });
}

export async function fetchAssetBlobUrl(
  token: string,
  assetVersionId: string,
  mode: "preview" | "download" | "qc-draft"
): Promise<{ url: string; contentType: string }> {
  const path = mode === "qc-draft" ? `/api/qc/versions/${assetVersionId}/preview` : `/api/media/assets/${assetVersionId}/${mode}`;
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errBody.detail || `Asset request failed (${res.status})`);
  }
  const blob = await res.blob();
  return {
    url: URL.createObjectURL(blob),
    contentType: res.headers.get("content-type") || blob.type,
  };
}

export interface ContentItem {
  date: string;
  pillar: string;
  title: string;
  angle: string;
  status: "planned" | "ready";
  script?: { lines: { say: string; show: string }[]; duration_sec: number; caption?: string };
  script_sha256?: string;
  hook?: string;
  why?: string;
  score?: { total: number; parts?: Record<string, number>; missing?: string };
  changes?: string[];
  review?: { status: ScriptDecision; note: string; channel: string } | null;
}

export type ScriptDecision = "APPROVED" | "REVISION_REQUIRED";

export async function reviewScript(token: string, item: ContentItem, decision: ScriptDecision, note: string): Promise<void> {
  await apiFetch(`/api/content/${item.date}/review`, token, {
    method: "POST",
    body: JSON.stringify({ decision, note, script_sha256: item.script_sha256 }),
  });
}

export interface MonthContent {
  month: string;
  theme?: string;
  sheet_url?: string;
  items: ContentItem[];
}

export async function fetchMonthContent(token: string, month: string): Promise<MonthContent> {
  return apiFetch(`/api/content/${month}`, token);
}

// ---------- Agent C: video editor (ADR-0012) ----------

export interface VideoEditOverrides {
  sub_size?: number;
  sub_bottom?: number;
  zoom?: boolean;
  kept_pause_sec?: number;
  denoise?: "tat" | "nhe" | "vua" | "manh";
  drop_ranges?: [number, number][];
}

export interface VideoEditRunInfo {
  id: string;
  folder_no: string;
  script_date: string;
  status: "SUBMITTED" | "FAILED";
  asset_version_id: string | null;
  standard_version: string;
  metrics: Record<string, number | string | boolean | null>;
  warnings: string[];
  overrides: VideoEditOverrides;
  revision_note: string;
  created_at: string;
}

export async function startVideoEdit(
  token: string,
  body: { folder_no: string; script_date: string; overrides?: VideoEditOverrides; revision_note?: string }
): Promise<void> {
  await apiFetch("/api/media/video-edit", token, { method: "POST", body: JSON.stringify(body) });
}

export async function fetchVideoEditRuns(token: string): Promise<VideoEditRunInfo[]> {
  return apiFetch("/api/media/video-edit/runs", token);
}

// ---- Agent D, Kiểm duyệt (ADR-0013) ----

export type QcResult = "DAT" | "CHUA_DAT" | "CAN_NGUOI_XEM";

export interface QcItem {
  ma: string;
  nhom: string;
  ten: string;
  ket_qua: QcResult;
  muc: "" | "CHAN" | "CANH_BAO";
  chi_tiet: string;
  bang_chung: Record<string, unknown>;
}

export interface QcReportInfo {
  id: string;
  version_id: string;
  asset_version_id: string;
  verdict: QcResult;
  outcome: "SUBMITTED" | "RETURNED" | "DIRECTOR_OVERRIDE" | "ERROR";
  note: string;
  created_at: string;
  counts: Record<QcResult, number>;
  items: QcItem[];
}

export async function fetchQcReport(
  token: string,
  assetVersionId: string
): Promise<{ report: QcReportInfo | null; history: { id: string; outcome: string; created_at: string }[] }> {
  return apiFetch(`/api/qc/versions/${assetVersionId}`, token);
}

export async function qcCheckAgain(token: string, assetVersionId: string): Promise<QcReportInfo> {
  return apiFetch(`/api/qc/versions/${assetVersionId}/check`, token, { method: "POST" });
}

export async function qcSendAnyway(token: string, assetVersionId: string, reason: string): Promise<QcReportInfo> {
  return apiFetch(`/api/qc/versions/${assetVersionId}/override`, token, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

// ---- Agent Học hỏi (Agent E, ADR-0014) ----

export type RuleStatus = "DE_XUAT" | "DA_XAC_NHAN" | "TU_CHOI" | "NGUNG_AP_DUNG";
export type RuleAction = "XAC_NHAN" | "SUA_VA_XAC_NHAN" | "TU_CHOI" | "NGUNG";

export interface FeedbackPointInfo {
  id: string;
  source_kind: string;
  content_key: string;
  kind: string;
  topic: string;
  summary: string;
  before: string;
  after: string;
  note: string;
  one_off: boolean;
  at: string;
}

export interface StyleRuleInfo {
  id: string;
  code: string;
  kind: "DIEN_DAT" | "DUNG";
  topic: string;
  text: string;
  example_before: string;
  example_after: string;
  scope: "LAU_DAI" | "RIENG_LOAI";
  scope_detail: string;
  standard_change: string;
  conflict_note: string;
  replaces_codes: string[];
  status: RuleStatus;
  proposed_week: string;
  decided_at: string | null;
  evidence: FeedbackPointInfo[];
  events: { action: string; to_status: string; channel: string; note: string; old_text: string; new_text: string; at: string }[];
}

export interface ScriptStats {
  week_start: string;
  scripts_decided: number;
  approved_first_time: number;
  approved_first_pct: number | null;
  revision_requests: number;
  revisions_per_script: number | null;
  sheet_edits: number;
  avg_edit_size_pct: number | null;
}

export interface VideoMetricInfo {
  platform: string;
  post_id: string;
  title: string;
  posted_on: string;
  views: number | null;
  avg_watch_sec: number | null;
  completion_pct: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  new_followers: number | null;
}

export interface LearningReportInfo {
  week_start: string;
  week_end: string;
  created_at: string;
  scripts: ScriptStats;
  scripts_last_week: ScriptStats;
  scripts_baseline: ScriptStats | null;
  videos: {
    videos_decided: number;
    approved_first_time: number;
    compare_metrics: Record<string, Record<string, number | null>> | null;
    qc_over_flagged: { video: string; items: string[] }[];
    qc_missed: { video: string; note: string }[];
  };
  points_total: number;
  points_by_topic: Record<string, number>;
  proposed_this_week: StyleRuleInfo[];
  active_counts: Record<string, number>;
  store_nearly_full: string[];
  no_proposal_reason?: string;
  run: { errors?: string[] };
}

export interface LearningPair {
  source_id: string;
  source_kind: string;
  kind: string;
  content_key: string;
  at: string;
  note: string;
  before: string | Record<string, unknown>;
  after: string | Record<string, unknown>;
  complete: boolean;
  edit_size?: number | null;
}

export interface ChannelNoteInfo {
  id: string;
  channel: string;
  link: string;
  sample_file: string;
  aspect: string;
  observation: string;
  written_by: string;
  created_at: string;
}

export interface LearningOverview {
  report: LearningReportInfo | null;
  rules: StyleRuleInfo[];
  pairs: LearningPair[];
  notes: ChannelNoteInfo[];
  performance: { videos: VideoMetricInfo[]; count: number; enough_to_compare: boolean; youtube_connected: boolean };
  limits: { per_week: number; full_at: number };
}

export async function fetchLearning(token: string): Promise<LearningOverview> {
  return apiFetch("/api/learning/overview", token);
}

export async function decideRule(token: string, ruleId: string, action: RuleAction, text?: string, note = ""): Promise<StyleRuleInfo> {
  return apiFetch(`/api/learning/rules/${ruleId}/decide`, token, {
    method: "POST",
    body: JSON.stringify({ action, text, note }),
  });
}

export async function addChannelNote(
  token: string,
  payload: { aspect: string; observation: string; channel: string; link: string }
): Promise<ChannelNoteInfo> {
  return apiFetch("/api/learning/notes", token, { method: "POST", body: JSON.stringify(payload) });
}

// ---------- Agent control screen (ADR-0016) ----------

export interface AgentScheduleInfo {
  key: string;
  label: string;
  found: boolean;
  state: string | null;
  next_run: string | null;
  last_run: string | null;
  last_result: number | null;
}

export interface AgentControlInfo {
  code: string;
  name: string;
  role_description: string;
  is_active: boolean;
  mode: "windows" | "claude_app" | "on_demand";
  note: string;
  view: string | null;
  scheduler_reachable: boolean;
  out_of_sync: boolean;
  schedules: AgentScheduleInfo[];
  recent_runs: AgentRunInfo[];
  log_tail: string;
}

export async function fetchAgentControl(token: string): Promise<AgentControlInfo[]> {
  return apiFetch("/api/agents/control", token);
}

export async function runAgentSchedule(token: string, code: string, key: string): Promise<AgentControlInfo> {
  return apiFetch(`/api/agents/${encodeURIComponent(code)}/schedules/${encodeURIComponent(key)}/run`, token, { method: "POST" });
}

export async function setAgentActive(token: string, code: string, active: boolean): Promise<AgentControlInfo> {
  return apiFetch(`/api/agents/${encodeURIComponent(code)}/${active ? "resume" : "pause"}`, token, { method: "POST" });
}
