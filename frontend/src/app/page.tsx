"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  AgentInfo,
  AgentRunInfo,
  ApprovalRequest,
  AuditLogInfo,
  createTask,
  decideApproval,
  Department,
  CurrentUser,
  fetchAgentRuns,
  fetchAgents,
  fetchApprovals,
  fetchAssetBlobUrl,
  fetchAuditLogs,
  fetchDepartments,
  fetchMe,
  fetchTasks,
  login,
  logout,
  MediaTask,
  produceMediaForTask,
} from "@/lib/api";

const SCOPE_LABELS: Record<string, string> = {
  short_video_vertical: "Video ngắn (9:16 • TikTok/Reels/Shorts)",
  long_video_landscape: "Video dài (16:9 • YouTube)",
  image_poster_thumb: "Hình ảnh / Poster / Thumbnail (16:9)",
};

const STATUS_COLORS: Record<string, string> = {
  DRAFT: "#64748b",
  IN_REVIEW: "#f59e0b",
  APPROVED: "#10b981",
  RELEASED: "#06b6d4",
  REVISION_REQUIRED: "#f97316",
  REJECTED: "#ef4444",
  SUPERSEDED: "#475569",
};

const TOKEN_KEY = "tdc_session_token";

export default function CommandCenterPage() {
  const [activeUser, setActiveUser] = useState<CurrentUser | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [token, setToken] = useState<string>("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [tasks, setTasks] = useState<MediaTask[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [agentRuns, setAgentRuns] = useState<AgentRunInfo[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogInfo[]>([]);
  const [activeTab, setActiveTab] = useState<"media" | "monitoring">("media");

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [targetScope, setTargetScope] = useState("short_video_vertical");
  const [busyTaskId, setBusyTaskId] = useState<string | null>(null);

  const [selectedReq, setSelectedReq] = useState<ApprovalRequest | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewType, setPreviewType] = useState<string>("");
  const [decisionNote, setDecisionNote] = useState("");
  const [feedback, setFeedback] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");

  const mediaDept = departments.find((d) => d.code === "MEDIA") || departments[0] || null;

  const clearSession = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken("");
    setActiveUser(null);
    setTasks([]);
    setApprovals([]);
    setAgents([]);
    setAgentRuns([]);
    setAuditLogs([]);
    setSelectedReq(null);
    setPreviewUrl(null);
    setDecisionNote("");
    setFeedback("");
  }, []);

  const refreshAll = useCallback(async (uid: string) => {
    if (!uid) return;
    try {
      const [tList, aList, agList, runList] = await Promise.all([
        fetchTasks(uid),
        fetchApprovals(uid),
        fetchAgents(uid),
        fetchAgentRuns(uid),
      ]);
      setTasks(tList);
      setApprovals(aList);
      setAgents(agList);
      setAgentRuns(runList);
      try {
        const logs = await fetchAuditLogs(uid);
        setAuditLogs(logs);
      } catch {
        setAuditLogs([]);
      }
      setErrorMsg("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearSession();
        setErrorMsg("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.");
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Lỗi tải dữ liệu");
    }
  }, [clearSession]);

  useEffect(() => {
    setToken(sessionStorage.getItem(TOKEN_KEY) || "");
  }, []);

  useEffect(() => {
    if (!token) return;
    Promise.all([fetchMe(token), fetchDepartments(token)])
      .then(([user, depts]) => {
        setActiveUser(user);
        setDepartments(depts);
        return refreshAll(token);
      })
      .catch((err) => {
        clearSession();
        setErrorMsg(
          err instanceof ApiError
            ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
            : "Không kết nối được Backend API (localhost:8000)"
        );
      });
  }, [token, refreshAll, clearSession]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    try {
      const result = await login(username.trim(), password);
      sessionStorage.setItem(TOKEN_KEY, result.token);
      setToken(result.token);
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError
          ? "Sai thông tin đăng nhập hoặc tài khoản đang tạm khóa."
          : "Không kết nối được Backend API (localhost:8000)"
      );
    } finally {
      setPassword("");
    }
  };

  const handleLogout = async () => {
    await logout(token).catch(() => undefined);
    clearSession();
    setErrorMsg("");
  };

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !mediaDept || !title.trim()) return;
    setErrorMsg("");
    setFeedback("");
    try {
      await createTask(token, {
        title: title.trim(),
        description: description.trim(),
        department_id: mediaDept.id,
        target_scope: targetScope,
      });
      setTitle("");
      setDescription("");
      setFeedback("Đã tạo nhiệm vụ sản xuất Media.");
      await refreshAll(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không tạo được task");
    }
  };

  const handleProduce = async (taskId: string) => {
    if (!token) return;
    setBusyTaskId(taskId);
    setErrorMsg("");
    setFeedback("");
    try {
      await produceMediaForTask(token, taskId);
      setFeedback("Pipeline hoàn tất (FFmpeg + QC) và đã gửi sang Approval Center (IN_REVIEW).");
      await refreshAll(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lỗi chạy Media Pipeline");
    } finally {
      setBusyTaskId(null);
    }
  };

  const handleSelectApproval = async (req: ApprovalRequest) => {
    setSelectedReq(req);
    setPreviewUrl(null);
    setPreviewType("");
    setErrorMsg("");
    if (!token) return;
    try {
      const { url, contentType } = await fetchAssetBlobUrl(token, req.asset_version_id, "preview");
      setPreviewUrl(url);
      setPreviewType(contentType);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không tải được bản xem trước");
    }
  };

  const handleDecision = async (decision: "APPROVED" | "REVISION_REQUIRED" | "REJECTED") => {
    if (!token || !selectedReq) return;
    setErrorMsg("");
    setFeedback("");
    try {
      const updated = await decideApproval(token, selectedReq.id, decision, decisionNote);
      setSelectedReq(updated);
      setDecisionNote("");
      setFeedback(`Đã cập nhật trạng thái: ${updated.approval_status}`);
      await refreshAll(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Thao tác bị từ chối");
    }
  };

  const handleDownloadApproved = async () => {
    if (!token || !selectedReq) return;
    setErrorMsg("");
    try {
      const { url, contentType } = await fetchAssetBlobUrl(token, selectedReq.asset_version_id, "download");
      const ext = contentType.includes("png") ? "png" : "mp4";
      const a = document.createElement("a");
      a.href = url;
      a.download = `${selectedReq.version_id}_${selectedReq.approval_scope}.${ext}`;
      a.click();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể tải về");
    }
  };

  return (
    <main style={{ maxWidth: 1200, margin: "0 auto", padding: "32px 24px" }}>
      <header
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 16,
          paddingBottom: 20,
          marginBottom: 24,
          borderBottom: "1px solid #1f2937",
        }}
      >
        <div>
          <h1 style={{ fontSize: 24, margin: 0 }}>TDC AI Enterprise — Command Center</h1>
          <p style={{ color: "#94a3b8", margin: "4px 0 0", fontSize: 14 }}>
            Phòng Media Pilot &amp; Director Approval Center
          </p>
        </div>

        {activeUser && (
          <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 13 }}>
            <span>
              {activeUser.display_name} ({activeUser.role})
            </span>
            <button
              type="button"
              onClick={handleLogout}
              style={{
                background: "#111827",
                color: "#f8fafc",
                border: "1px solid #334155",
                borderRadius: 8,
                padding: "8px 12px",
                cursor: "pointer",
              }}
            >
              Đăng xuất
            </button>
          </div>
        )}
      </header>

      {errorMsg && (
        <div style={{ padding: 12, marginBottom: 16, borderRadius: 8, background: "#450a0a", color: "#fecaca" }}>
          {errorMsg}
        </div>
      )}
      {feedback && (
        <div style={{ padding: 12, marginBottom: 16, borderRadius: 8, background: "#052e16", color: "#bbf7d0" }}>
          {feedback}
        </div>
      )}

      {!activeUser ? (
        <form onSubmit={handleLogin} style={{ display: "grid", gap: 12, maxWidth: 360, margin: "48px auto" }}>
          <h2 style={{ fontSize: 18, margin: 0 }}>Đăng nhập</h2>
          <label htmlFor="username">Tên đăng nhập</label>
          <input
            id="username"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            style={{ padding: "10px 12px", borderRadius: 8, border: "1px solid #334155", background: "#0b0f19", color: "#f8fafc" }}
          />
          <label htmlFor="password">Mật khẩu</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            style={{ padding: "10px 12px", borderRadius: 8, border: "1px solid #334155", background: "#0b0f19", color: "#f8fafc" }}
          />
          <button
            type="submit"
            style={{ padding: "10px 14px", borderRadius: 8, border: "none", background: "#0284c7", color: "#fff", fontWeight: 600, cursor: "pointer" }}
          >
            Đăng nhập
          </button>
        </form>
      ) : (
      <>
      <div style={{ display: "flex", gap: 10, marginBottom: 20 }}>
        <button
          type="button"
          onClick={() => setActiveTab("media")}
          style={{
            padding: "8px 16px",
            borderRadius: 8,
            border: "1px solid #334155",
            background: activeTab === "media" ? "#0284c7" : "#111827",
            color: "#fff",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          Phòng Media &amp; Approval Center
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("monitoring")}
          style={{
            padding: "8px 16px",
            borderRadius: 8,
            border: "1px solid #334155",
            background: activeTab === "monitoring" ? "#0284c7" : "#111827",
            color: "#fff",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          Agent Monitoring &amp; Audit Logs
        </button>
      </div>

      {activeTab === "monitoring" ? (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, alignItems: "start" }}>
          <section style={{ background: "#111827", border: "1px solid #1f2937", borderRadius: 12, padding: 20 }}>
            <h2 style={{ fontSize: 18, marginTop: 0 }}>Media Agents &amp; Lịch sử chạy</h2>
            <div style={{ display: "grid", gap: 8, marginBottom: 16 }}>
              {agents.map((ag) => (
                <div key={ag.id} style={{ padding: 10, borderRadius: 8, background: "#0b0f19", border: "1px solid #1e293b" }}>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>
                    {ag.name} ({ag.code})
                  </div>
                  <div style={{ fontSize: 12, color: "#94a3b8" }}>
                    {ag.role_description} • Quyền tự duyệt: {ag.can_approve ? "Có" : "Không"}
                  </div>
                </div>
              ))}
            </div>
            <h3 style={{ fontSize: 15 }}>Agent Runs gần nhất</h3>
            <div style={{ display: "grid", gap: 8 }}>
              {agentRuns.length === 0 && <p style={{ color: "#64748b", fontSize: 14 }}>Chưa có lượt chạy nào.</p>}
              {agentRuns.map((run) => (
                <div key={run.id} style={{ padding: 10, borderRadius: 8, background: "#0b0f19", border: "1px solid #1e293b", fontSize: 13 }}>
                  <strong>{run.agent_code}</strong> • {run.status} • model: <code>{run.model_used}</code>
                  <div style={{ color: "#94a3b8", fontSize: 12, marginTop: 4 }}>{run.output_summary}</div>
                </div>
              ))}
            </div>
          </section>

          <section style={{ background: "#111827", border: "1px solid #1f2937", borderRadius: 12, padding: 20 }}>
            <h2 style={{ fontSize: 18, marginTop: 0 }}>Audit Logs (Bất biến)</h2>
            <div style={{ display: "grid", gap: 8, maxHeight: 520, overflowY: "auto" }}>
              {auditLogs.length === 0 && (
                <p style={{ color: "#64748b", fontSize: 14 }}>
                  Không có log hoặc vai trò hiện tại không có quyền xem Audit Logs.
                </p>
              )}
              {auditLogs.map((log) => (
                <div key={log.id} style={{ padding: 10, borderRadius: 8, background: "#0b0f19", border: "1px solid #1e293b", fontSize: 13 }}>
                  <div>
                    <strong>{log.action}</strong> ({log.actor_role})
                  </div>
                  <div style={{ color: "#94a3b8", fontSize: 12, marginTop: 4 }}>
                    {log.resource_type}: {log.resource_id} {log.detail ? `• ${log.detail}` : ""}
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      ) : (
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, alignItems: "start" }}>
        {/* Left: Task Board & Media Production */}
        <section style={{ background: "#111827", border: "1px solid #1f2937", borderRadius: 12, padding: 20 }}>
          <h2 style={{ fontSize: 18, marginTop: 0 }}>1. Task Board — Phòng Media</h2>

          <form onSubmit={handleCreateTask} style={{ display: "grid", gap: 10, marginBottom: 20 }}>
            <input
              type="text"
              placeholder="Tiêu đề sản phẩm (vd: Video giới thiệu TDC AI)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              style={{
                padding: "10px 12px",
                borderRadius: 8,
                border: "1px solid #334155",
                background: "#0b0f19",
                color: "#f8fafc",
              }}
            />
            <textarea
              placeholder="Mô tả ngắn / thông điệp chính..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
              style={{
                padding: "10px 12px",
                borderRadius: 8,
                border: "1px solid #334155",
                background: "#0b0f19",
                color: "#f8fafc",
              }}
            />
            <select
              value={targetScope}
              onChange={(e) => setTargetScope(e.target.value)}
              style={{
                padding: "10px 12px",
                borderRadius: 8,
                border: "1px solid #334155",
                background: "#0b0f19",
                color: "#f8fafc",
              }}
            >
              {Object.entries(SCOPE_LABELS).map(([val, label]) => (
                <option key={val} value={val}>
                  {label}
                </option>
              ))}
            </select>
            <button
              type="submit"
              style={{
                padding: "10px 14px",
                borderRadius: 8,
                border: "none",
                background: "#0284c7",
                color: "#fff",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              + Tạo nhiệm vụ Media
            </button>
          </form>

          <div style={{ display: "grid", gap: 10 }}>
            {tasks.length === 0 && <p style={{ color: "#64748b", fontSize: 14 }}>Chưa có nhiệm vụ nào.</p>}
            {tasks.map((t) => (
              <div
                key={t.id}
                style={{
                  padding: 12,
                  borderRadius: 8,
                  background: "#0b0f19",
                  border: "1px solid #1e293b",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 12,
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: 15 }}>{t.title}</div>
                  <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 4 }}>
                    {t.target_scope} • Trạng thái: <strong>{t.status}</strong>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={busyTaskId === t.id}
                  onClick={() => handleProduce(t.id)}
                  style={{
                    padding: "8px 12px",
                    borderRadius: 8,
                    border: "1px solid #38bdf8",
                    background: "transparent",
                    color: "#38bdf8",
                    cursor: "pointer",
                    whiteSpace: "nowrap",
                    fontSize: 13,
                  }}
                >
                  {busyTaskId === t.id ? "Đang render..." : "Chạy Pipeline"}
                </button>
              </div>
            ))}
          </div>
        </section>

        {/* Right: Director Approval Center */}
        <section style={{ background: "#111827", border: "1px solid #1f2937", borderRadius: 12, padding: 20 }}>
          <h2 style={{ fontSize: 18, marginTop: 0 }}>2. Director Approval Center</h2>

          <div style={{ display: "grid", gap: 8, marginBottom: 16 }}>
            {approvals.length === 0 && (
              <p style={{ color: "#64748b", fontSize: 14 }}>Chưa có yêu cầu phê duyệt nào.</p>
            )}
            {approvals.map((req) => (
              <button
                key={req.id}
                type="button"
                onClick={() => handleSelectApproval(req)}
                style={{
                  textAlign: "left",
                  padding: 12,
                  borderRadius: 8,
                  background: selectedReq?.id === req.id ? "#1e293b" : "#0b0f19",
                  border: selectedReq?.id === req.id ? "1px solid #38bdf8" : "1px solid #1e293b",
                  color: "#f8fafc",
                  cursor: "pointer",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>{req.version_id}</div>
                  <div style={{ fontSize: 12, color: "#94a3b8" }}>{req.approval_scope}</div>
                </div>
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 700,
                    padding: "4px 8px",
                    borderRadius: 999,
                    background: STATUS_COLORS[req.approval_status] || "#475569",
                    color: "#fff",
                  }}
                >
                  {req.approval_status}
                </span>
              </button>
            ))}
          </div>

          {selectedReq && (
            <div style={{ borderTop: "1px solid #1f2937", paddingTop: 16 }}>
              <h3 style={{ fontSize: 15, marginTop: 0 }}>
                Xem trước: {selectedReq.version_id} ({selectedReq.approval_scope})
              </h3>

              {previewUrl && previewType.startsWith("video/") && (
                <video
                  src={previewUrl}
                  controls
                  style={{ width: "100%", maxHeight: 360, borderRadius: 8, background: "#000", marginBottom: 12 }}
                />
              )}
              {previewUrl && previewType.startsWith("image/") && (
                <img
                  src={previewUrl}
                  alt={selectedReq.version_id}
                  style={{ width: "100%", maxHeight: 360, objectFit: "contain", borderRadius: 8, marginBottom: 12 }}
                />
              )}

              <input
                type="text"
                placeholder="Ghi chú phê duyệt / yêu cầu chỉnh sửa..."
                value={decisionNote}
                onChange={(e) => setDecisionNote(e.target.value)}
                style={{
                  width: "100%",
                  boxSizing: "border-box",
                  padding: "8px 12px",
                  borderRadius: 8,
                  border: "1px solid #334155",
                  background: "#0b0f19",
                  color: "#f8fafc",
                  marginBottom: 10,
                }}
              />

              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                <button
                  type="button"
                  disabled={activeUser?.role !== "HUMAN_DIRECTOR" || selectedReq.approval_status !== "IN_REVIEW"}
                  onClick={() => handleDecision("APPROVED")}
                  style={{
                    padding: "8px 12px",
                    borderRadius: 8,
                    border: "none",
                    background: "#10b981",
                    color: "#fff",
                    fontWeight: 600,
                    cursor: "pointer",
                    opacity: activeUser?.role === "HUMAN_DIRECTOR" && selectedReq.approval_status === "IN_REVIEW" ? 1 : 0.4,
                  }}
                >
                  APPROVE
                </button>
                <button
                  type="button"
                  disabled={activeUser?.role !== "HUMAN_DIRECTOR" || selectedReq.approval_status !== "IN_REVIEW"}
                  onClick={() => handleDecision("REVISION_REQUIRED")}
                  style={{
                    padding: "8px 12px",
                    borderRadius: 8,
                    border: "none",
                    background: "#f97316",
                    color: "#fff",
                    fontWeight: 600,
                    cursor: "pointer",
                    opacity: activeUser?.role === "HUMAN_DIRECTOR" && selectedReq.approval_status === "IN_REVIEW" ? 1 : 0.4,
                  }}
                >
                  REVISION REQUIRED
                </button>
                <button
                  type="button"
                  disabled={activeUser?.role !== "HUMAN_DIRECTOR" || selectedReq.approval_status !== "IN_REVIEW"}
                  onClick={() => handleDecision("REJECTED")}
                  style={{
                    padding: "8px 12px",
                    borderRadius: 8,
                    border: "none",
                    background: "#ef4444",
                    color: "#fff",
                    fontWeight: 600,
                    cursor: "pointer",
                    opacity: activeUser?.role === "HUMAN_DIRECTOR" && selectedReq.approval_status === "IN_REVIEW" ? 1 : 0.4,
                  }}
                >
                  REJECT
                </button>

                <button
                  type="button"
                  disabled={
                    activeUser?.role !== "HUMAN_DIRECTOR" ||
                    !["APPROVED", "RELEASED"].includes(selectedReq.approval_status)
                  }
                  onClick={handleDownloadApproved}
                  style={{
                    marginLeft: "auto",
                    padding: "8px 14px",
                    borderRadius: 8,
                    border: "1px solid #38bdf8",
                    background: "#0284c7",
                    color: "#fff",
                    fontWeight: 600,
                    cursor: "pointer",
                    opacity:
                      activeUser?.role === "HUMAN_DIRECTOR" &&
                      ["APPROVED", "RELEASED"].includes(selectedReq.approval_status)
                        ? 1
                        : 0.4,
                  }}
                >
                  Tải về bản đã duyệt
                </button>
              </div>
            </div>
          )}
        </section>
      </div>
      )}
      </>
      )}
    </main>
  );
}
