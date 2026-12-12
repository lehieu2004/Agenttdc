import { useCallback, useEffect, useState } from "react";
import { ContentItem, fetchVideoEditRuns, startVideoEdit, VideoEditOverrides, VideoEditRunInfo } from "@/lib/api";
import { viError } from "@/lib/vi";
import { formatDay } from "./ui";

// Agent C (ADR-0012): edit the Director's footage in VIDEO/Video gốc/<số>/ with an approved script.

interface Props {
  token: string;
  items: ContentItem[];
  onDone: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

const DENOISE = { tat: "Tắt", nhe: "Nhẹ", vua: "Vừa", manh: "Mạnh" } as const;

export function VideoEditView({ token, items, onDone, onError }: Props) {
  const approved = items.filter((i) => i.script && i.review?.status === "APPROVED");
  const [folder, setFolder] = useState("1");
  const [day, setDay] = useState(approved[0]?.date ?? "");
  const [showFix, setShowFix] = useState(false);
  const [subSize, setSubSize] = useState(64);
  const [subBottom, setSubBottom] = useState(420);
  const [zoom, setZoom] = useState(true);
  const [pause, setPause] = useState(0.25);
  const [denoise, setDenoise] = useState<keyof typeof DENOISE>("vua");
  const [drop, setDrop] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [runs, setRuns] = useState<VideoEditRunInfo[]>([]);

  const load = useCallback(() => fetchVideoEditRuns(token).then(setRuns).catch(() => undefined), [token]);
  useEffect(() => {
    load();
  }, [load]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    let overrides: VideoEditOverrides | undefined;
    if (showFix) {
      const ranges: [number, number][] = [];
      for (const part of drop.split(";").map((p) => p.trim()).filter(Boolean)) {
        const m = part.replace(/,/g, ".").match(/^(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)$/);
        if (!m) return onError(`Đoạn bỏ "${part}" phải có dạng 12-15 (giây).`);
        ranges.push([Number(m[1]), Number(m[2])]);
      }
      overrides = { sub_size: subSize, sub_bottom: subBottom, zoom, kept_pause_sec: pause, denoise, drop_ranges: ranges };
    }
    setBusy(true);
    try {
      await startVideoEdit(token, { folder_no: folder.trim(), script_date: day, overrides, revision_note: note.trim() });
      await onDone("Đang dựng video (vài phút). Xong sẽ hiện ở mục Phê duyệt và báo qua Telegram.");
      setTimeout(load, 3000);
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <form className="panel stack" onSubmit={submit}>
        <h2>Dựng video từ cảnh quay</h2>
        <p className="muted">
          Chép các đoạn quay vào <code>VIDEO/Video gốc/&lt;số&gt;/</code>, đặt tên 01, 02, 03… theo thứ tự quay. Ảnh muốn chèn đặt
          vào thư mục <code>chen</code>, tên theo số câu (03.png đi với câu 3).
        </p>
        <div className="row">
          <label className="field">Số thư mục<input value={folder} onChange={(e) => setFolder(e.target.value)} inputMode="numeric" required /></label>
          <label className="field grow">
            Kịch bản đã duyệt
            <select value={day} onChange={(e) => setDay(e.target.value)} required>
              {approved.length === 0 && <option value="">Chưa có kịch bản nào được duyệt</option>}
              {approved.map((i) => (
                <option key={i.date} value={i.date}>{formatDay(i.date)} — {i.title}</option>
              ))}
            </select>
          </label>
        </div>
        <label className="row"><input type="checkbox" checked={showFix} onChange={(e) => setShowFix(e.target.checked)} /> Chỉnh nhanh (khi dựng lại sau “Cần sửa”)</label>
        {showFix && (
          <div className="stack">
            <div className="row">
              <label className="field">Cỡ phụ đề<input type="number" min={40} max={110} value={subSize} onChange={(e) => setSubSize(Number(e.target.value))} /></label>
              <label className="field">Phụ đề cách mép dưới<input type="number" min={360} max={900} step={10} value={subBottom} onChange={(e) => setSubBottom(Number(e.target.value))} /></label>
              <label className="field">Khoảng lặng giữ lại (giây)<input type="number" min={0.1} max={0.6} step={0.05} value={pause} onChange={(e) => setPause(Number(e.target.value))} /></label>
              <label className="field">
                Giảm ồn
                <select value={denoise} onChange={(e) => setDenoise(e.target.value as keyof typeof DENOISE)}>
                  {Object.entries(DENOISE).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                </select>
              </label>
            </div>
            <label className="row"><input type="checkbox" checked={zoom} onChange={(e) => setZoom(e.target.checked)} /> Phóng nhẹ xen kẽ để giấu vết cắt</label>
            <label className="field">Bỏ đoạn theo giây của bản trước (ví dụ: 12-15; 40,5-42)<input value={drop} onChange={(e) => setDrop(e.target.value)} /></label>
            <label className="field">Ghi chú cần sửa của bản trước<textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          </div>
        )}
        <button className="btn primary" disabled={busy || !day}>{busy ? "Đang gửi..." : "Dựng video"}</button>
      </form>

      {runs.length > 0 && (
        <div className="list">
          {runs.slice(0, 10).map((r) => (
            <div className="item" key={r.id}>
              <span className="grow">
                <strong>Video {r.folder_no} — kịch bản {formatDay(r.script_date)}</strong>
                <span className="muted">
                  {r.status === "SUBMITTED"
                    ? `Đã gửi duyệt · dài ${r.metrics.duration_sec} giây · lời khớp ${Math.round(Number(r.metrics.speech_match_ratio) * 100)}% · độ to ${r.metrics.loudness_lufs}`
                    : "Không dựng được"}
                </span>
                {r.warnings.map((w) => <span className="muted" key={w}>⚠ {w}</span>)}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
