import { useEffect, useState } from "react";
import { fetchQcReport, qcCheckAgain, QcItem, QcReportInfo, QcResult, qcSendAnyway } from "@/lib/api";
import { viError } from "@/lib/vi";

// Phiếu kiểm tra của Agent Kiểm duyệt (Agent D, ADR-0013), đặt cạnh nút duyệt.

const RESULT: Record<QcResult, { label: string; tag: string }> = {
  DAT: { label: "Đạt", tag: "good" },
  CAN_NGUOI_XEM: { label: "Cần người xem", tag: "warn" },
  CHUA_DAT: { label: "Chưa đạt", tag: "bad" },
};

const OUTCOME: Record<QcReportInfo["outcome"], string> = {
  SUBMITTED: "Agent D đã gửi duyệt",
  RETURNED: "Agent D trả lại, chưa gửi duyệt",
  DIRECTOR_OVERRIDE: "Director cho gửi duyệt dù phiếu chưa đạt",
  ERROR: "Kiểm tra bị lỗi",
};

const when = (iso: string) => new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString("vi-VN");

interface Props {
  token: string;
  assetVersionId: string;
  isDirector: boolean;
  isDraft: boolean;
  onChanged: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

export function QcPanel({ token, assetVersionId, isDirector, isDraft, onChanged, onError }: Props) {
  const [report, setReport] = useState<QcReportInfo | null | undefined>(undefined);
  const [times, setTimes] = useState(0);
  const [showPassed, setShowPassed] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setReport(undefined);
    setReason("");
    fetchQcReport(token, assetVersionId)
      .then((r) => {
        if (cancelled) return;
        setReport(r.report);
        setTimes(r.history.length);
      })
      .catch(() => !cancelled && setReport(null));
    return () => {
      cancelled = true;
    };
  }, [token, assetVersionId]);

  const run = async (work: () => Promise<QcReportInfo>, done: string) => {
    setBusy(true);
    try {
      const r = await work();
      setReport(r);
      setTimes((n) => n + 1);
      setReason("");
      await onChanged(done);
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy(false);
    }
  };

  if (report === undefined) return <p className="muted">Đang tải phiếu kiểm tra...</p>;

  const passed = report?.items.filter((i) => i.ket_qua === "DAT") ?? [];
  const problems = report?.items.filter((i) => i.ket_qua !== "DAT") ?? [];
  const returned = report && isDraft && (report.outcome === "RETURNED" || report.outcome === "ERROR");

  return (
    <div className="stack" style={{ borderTop: "1px solid var(--line, #ddd)", paddingTop: 12 }}>
      <div className="row between">
        <strong>Phiếu kiểm tra của Agent Kiểm duyệt</strong>
        {report && <span className={`tag ${RESULT[report.verdict].tag}`}>{RESULT[report.verdict].label}</span>}
      </div>
      {!report ? (
        <p className="muted">Chưa kiểm tra.</p>
      ) : (
        <>
          <p className="muted">
            {OUTCOME[report.outcome]} · {when(report.created_at)}
            {times > 1 && ` · đã kiểm ${times} lần`} · {report.counts.CHUA_DAT} chưa đạt, {report.counts.CAN_NGUOI_XEM} cần người
            xem, {report.counts.DAT} đạt
          </p>
          {report.note && <p><strong>Ghi chú:</strong> {report.note}</p>}
          {problems.map((i) => (
            <Row key={i.ma} i={i} />
          ))}
          {passed.length > 0 && (
            <label className="row muted">
              <input type="checkbox" checked={showPassed} onChange={(e) => setShowPassed(e.target.checked)} />
              Hiện {passed.length} mục đạt
            </label>
          )}
          {showPassed && passed.map((i) => <Row key={i.ma} i={i} />)}
        </>
      )}
      <p className="muted">Phiếu giúp xem nhanh, không thay việc Director tự xem video trước khi duyệt.</p>
      {isDirector && isDraft && (
        <div className="stack">
          <div className="row">
            <button className="btn" disabled={busy} onClick={() => run(() => qcCheckAgain(token, assetVersionId), "Agent D đã kiểm lại.")}>
              {busy ? "Đang kiểm..." : "Kiểm lại"}
            </button>
          </div>
          {returned && (
            <>
              <label className="field">
                Lý do vẫn gửi duyệt (bắt buộc, được lưu vào phiếu)
                <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Ví dụ: câu này đã được pháp chế đồng ý" />
              </label>
              <div className="row">
                <button
                  className="btn danger"
                  disabled={busy || !reason.trim()}
                  onClick={() => run(() => qcSendAnyway(token, assetVersionId, reason.trim()), "Đã gửi duyệt theo quyết định của Director.")}
                >
                  Vẫn gửi duyệt
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function Row({ i }: { i: QcItem }) {
  const r = RESULT[i.ket_qua];
  return (
    <div className="row" style={{ alignItems: "flex-start", gap: 8 }}>
      <span className={`tag ${r.tag}`} style={{ flex: "none" }}>{r.label}</span>
      <span className="grow">
        <strong>{i.nhom}: {i.ten}</strong>
        {i.muc === "CHAN" && <span className="muted"> (chặn gửi duyệt)</span>}
        <br />
        <span className="muted">{i.chi_tiet}</span>
      </span>
    </div>
  );
}
