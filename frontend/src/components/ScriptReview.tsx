import { useState } from "react";
import { ContentItem, ScriptDecision, reviewScript } from "@/lib/api";
import { viError } from "@/lib/vi";
import { ScriptTag } from "./ui";

interface Props {
  token: string;
  item: ContentItem;
  onDone: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

/** Approve a script or ask for changes. Telegram offers the same two choices. */
export function ScriptReview({ token, item, onDone, onError }: Props) {
  const [editing, setEditing] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const status = item.review?.status;

  const decide = async (decision: ScriptDecision) => {
    if (decision === "REVISION_REQUIRED" && !note.trim()) {
      onError("Hãy ghi rõ cần sửa gì.");
      return;
    }
    setBusy(true);
    try {
      await reviewScript(token, item, decision, decision === "APPROVED" ? "" : note.trim());
      setEditing(false);
      setNote("");
      await onDone(decision === "APPROVED" ? "Đã duyệt kịch bản." : "Đã ghi yêu cầu. AI sẽ sửa trong khoảng 1 giờ (từ 7h đến 21h).");
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel stack">
      <div className="row between">
        <h2>Duyệt kịch bản</h2>
        <ScriptTag item={item} />
      </div>
      {item.score && (
        <div className="stack" style={{ gap: 6 }}>
          <p className="num"><strong>Điểm barem: {item.score.total}/100</strong></p>
          {item.score.parts && (
            <ul className="muted" style={{ margin: 0, paddingLeft: 18 }}>
              {Object.entries(item.score.parts).map(([name, points]) => <li key={name}>{name}: {points}</li>)}
            </ul>
          )}
          {item.score.missing && <p className="notice bad" style={{ margin: 0 }}>Cần bạn bổ sung: {item.score.missing}</p>}
        </div>
      )}
      {item.changes && item.changes.length > 0 && (
        <div>
          <strong>Đã chỉnh từ ý của bạn</strong>
          <ul className="muted" style={{ margin: "6px 0 0", paddingLeft: 18 }}>
            {item.changes.map((c) => <li key={c}>{c}</li>)}
          </ul>
        </div>
      )}
      {item.review?.note && <p><strong>Yêu cầu sửa:</strong> {item.review.note}</p>}
      {editing ? (
        <>
          <label className="field">
            Cần sửa gì?
            <textarea rows={3} maxLength={2000} autoFocus value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ví dụ: mở đầu hấp dẫn hơn" />
          </label>
          <div className="row">
            <button className="btn primary" disabled={busy} onClick={() => decide("REVISION_REQUIRED")}>Gửi yêu cầu</button>
            <button className="btn" disabled={busy} onClick={() => setEditing(false)}>Hủy</button>
          </div>
        </>
      ) : (
        <div className="row">
          {status !== "APPROVED" && <button className="btn good" disabled={busy} onClick={() => decide("APPROVED")}>Duyệt</button>}
          <button className="btn" disabled={busy} onClick={() => setEditing(true)}>Cần sửa</button>
        </div>
      )}
    </section>
  );
}
