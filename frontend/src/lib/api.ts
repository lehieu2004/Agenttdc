export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface DevUser {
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

async function apiFetch<T>(path: string, userId?: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (userId) {
    headers["X-User-Id"] = userId;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function fetchDevPersonas(): Promise<{ users: DevUser[]; departments: Department[] }> {
  return apiFetch("/api/auth/dev-personas");
}

export async function fetchTasks(userId: string): Promise<MediaTask[]> {
  return apiFetch("/api/tasks", userId);
}

export async function createTask(
  userId: string,
  payload: { title: string; description: string; department_id: string; target_scope: string }
): Promise<MediaTask> {
  return apiFetch("/api/tasks", userId, {
    method: "POST",
    body: JSON.stringify({ ...payload, assigned_agent_code: "media_producer" }),
  });
}

export async function produceMediaForTask(userId: string, taskId: string): Promise<unknown> {
  return apiFetch(`/api/media/tasks/${taskId}/produce`, userId, { method: "POST" });
}

export async function fetchApprovals(userId: string): Promise<ApprovalRequest[]> {
  return apiFetch("/api/approvals", userId);
}

export async function fetchAgents(userId: string): Promise<AgentInfo[]> {
  return apiFetch("/api/agents", userId);
}

export async function fetchAgentRuns(userId: string): Promise<AgentRunInfo[]> {
  return apiFetch("/api/agents/runs", userId);
}

export async function fetchAuditLogs(userId: string): Promise<AuditLogInfo[]> {
  return apiFetch("/api/audit/logs", userId);
}

export async function decideApproval(
  userId: string,
  requestId: string,
  decision: "APPROVED" | "REVISION_REQUIRED" | "REJECTED",
  note: string
): Promise<ApprovalRequest> {
  return apiFetch(`/api/approvals/${requestId}/decide`, userId, {
    method: "POST",
    body: JSON.stringify({ decision, note }),
  });
}

export async function fetchAssetBlobUrl(
  userId: string,
  assetVersionId: string,
  mode: "preview" | "download"
): Promise<{ url: string; contentType: string }> {
  const res = await fetch(`${API_BASE}/api/media/assets/${assetVersionId}/${mode}`, {
    headers: { "X-User-Id": userId },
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
