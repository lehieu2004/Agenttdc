import { useEffect, useState } from "react";
import { ApprovalRequest, CurrentUser, decideApproval, fetchAssetBlobUrl, MediaTask } from "@/lib/api";
import { viError, viScope, viStatus } from "@/lib/vi";
import { QcPanel } from "./QcPanel";
import { StatusTag } from "./ui";

interface Props {
  token: string;
  user: CurrentUser;
  approvals: ApprovalRequest[];
  tasks: MediaTask[];
  onDone: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

type Decision = "APPROVED" | "REVISION_REQUIRED" | "REJECTED";

export function ReviewView({ token, user, approvals, tasks, onDone, onError }: Props) {
  const [showOld, setShowOld] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ url: string; contentType: string } | null>(null);
  const [previewError, setPreviewError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const current = approvals.filter((r) => r.approval_status !== "SUPERSEDED");
  const oldCount = approvals.length - current.length;
  const visible = showOld ? approvals : current;
  const selected = visible.find((r) => r.id === selectedId) ?? visible.find((r) => r.approval_status === "IN_REVIEW") ?? visible[0];
  const assetId = selected?.asset_version_id;
  const isVideoDraft = selected?.approval_status === "DRAFT" && tasks.find((t) => t.id === selected.task_id)?.assigned_agent_code === "video_editor";
  const isDirector = user.role === "HUMAN_DIRECTOR";
  const titleOf = (r: ApprovalRequest) => tasks.find((t) => t.id === r.task_id)?.title ?? r.version_id;

  useEffect(() => {
    setPreview(null);
    setPreviewError("");
    setNote("");
    if (!assetId) return;
    let url = "";
    let cancelled = false;
    // A video Agent D returned is still a draft (not sealed): the Director watches it through the QC route.
    fetchAssetBlobUrl(token, assetId, isVideoDraft && user.role === "HUMAN_DIRECTOR" ? "qc-draft" : "preview")
      .then((p) => {
        url = p.url;
        if (cancelled) URL.revokeObjectURL(url);
        else setPreview(p);
      })
      .catch((err) => {
        if (!cancelled) setPreviewError(viError(err));
      });
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [token, assetId, isVideoDraft, user.role]);

  const decide = async (decision: Decision) => {
    if (decision === "REVISION_REQUIRED" && !note.trim()) {
      onError("Hãy ghi rõ cần sửa gì trước khi yêu cầu chỉnh sửa.");
      return;
    }
    setBusy(true);
    try {
      const updated = await decideApproval(token, selected.id, decision, note.trim());
      setSelectedId(updated.id);
      setNote("");
      await onDone(`Đã cập nhật: ${viStatus(updated.approval_status)}.`);
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy(false);
    }
  };

  const download = async () => {
    try {
      const { url, contentType } = await fetchAssetBlobUrl(token, selected.asset_version_id, "download");
      const a = document.createElement("a");
      a.href = url;
      a.download = `${selected.version_id}.${contentType.includes("png") ? "png" : "mp4"}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) {
      onError(viError(err));
    }
  };

  return (
    <div className="stack">
      {oldCount > 0 && (
        <label className="row muted">
          <input type="checkbox" checked={showOld} onChange={(e) => setShowOld(e.target.checked)} />
          Hiện {oldCount} bản cũ đã được thay
        </label>
      )}
      {!selected ? (
        <div className="empty">Chưa có sản phẩm nào để duyệt.</div>
      ) : (
        <div className="review">
          <div className="list">
            {visible.map((r) => (
              <button key={r.id} className="item" aria-pressed={r.id === selected.id} onClick={() => setSelectedId(r.id)}>
                <span className="grow">
                  <strong>{titleOf(r)}</strong>
                  <span className="muted">{viScope(r.approval_scope)}, bản {r.version_id.split("-v").pop()}</span>
                </span>
                <StatusTag status={r.approval_status} />
              </button>
            ))}
          </div>
          <section className="panel stack">
            <div className="row between">
              <h2>{titleOf(selected)}</h2>
              <StatusTag status={selected.approval_status} />
            </div>
            {preview?.contentType.startsWith("video/") && <video className="media" src={preview.url} controls />}
            {preview?.contentType.startsWith("image/") && <img className="media" src={preview.url} alt={titleOf(selected)} />}
            {!preview && <p className="muted">{previewError || "Đang tải bản xem trước..."}</p>}
            {selected.decision_note && <p><strong>Ghi chú:</strong> {selected.decision_note}</p>}
            {tasks.find((t) => t.id === selected.task_id)?.assigned_agent_code === "video_editor" && (
              <QcPanel
                token={token}
                assetVersionId={selected.asset_version_id}
                isDirector={isDirector}
                isDraft={selected.approval_status === "DRAFT"}
                onChanged={onDone}
                onError={onError}
              />
            )}
            {isDirector && selected.approval_status === "IN_REVIEW" && (
              <>
                <label className="field">
                  Ghi chú chỉnh sửa
                  <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ví dụ: đổi chữ ở đầu video" />
                </label>
                <div className="row">
                  <button className="btn good" disabled={busy} onClick={() => decide("APPROVED")}>Duyệt</button>
                  <button className="btn" disabled={busy} onClick={() => decide("REVISION_REQUIRED")}>Yêu cầu chỉnh sửa</button>
                  <button className="btn danger" disabled={busy} onClick={() => decide("REJECTED")}>Từ chối</button>
                </div>
              </>
            )}
            {isDirector && ["APPROVED", "RELEASED"].includes(selected.approval_status) && (
              <button className="btn primary" style={{ justifySelf: "start" }} onClick={download}>Tải về</button>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
