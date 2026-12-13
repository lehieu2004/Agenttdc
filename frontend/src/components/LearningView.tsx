import { useCallback, useEffect, useRef, useState } from "react";
import {
  addChannelNote,
  decideRule,
  fetchLearning,
  LearningOverview,
  LearningPair,
  RuleAction,
  ScriptStats,
  StyleRuleInfo,
} from "@/lib/api";
import { viError } from "@/lib/vi";

// Trang "Học hỏi" của Agent Học hỏi (Agent E, ADR-0014).
// Chỉ Director thấy nút quyết định; máy chủ cũng chặn mọi tài khoản khác.

const STATUS: Record<StyleRuleInfo["status"], { label: string; tag: string }> = {
  DE_XUAT: { label: "Đề xuất", tag: "warn" },
  DA_XAC_NHAN: { label: "Đã xác nhận", tag: "good" },
  TU_CHOI: { label: "Đã từ chối", tag: "" },
  NGUNG_AP_DUNG: { label: "Ngừng áp dụng", tag: "" },
};

const KIND: Record<string, string> = { DIEN_DAT: "Diễn đạt", DUNG: "Dựng" };

const ACTION: Record<string, string> = {
  DE_XUAT: "Agent Học hỏi đề xuất",
  XAC_NHAN: "Director xác nhận",
  SUA_VA_XAC_NHAN: "Director sửa câu chữ rồi xác nhận",
  TU_CHOI: "Director từ chối",
  NGUNG: "Ngừng áp dụng",
};

const CHANNEL: Record<string, string> = { web: "Bảng điều khiển", telegram: "Telegram", agent: "tự động" };

const SOURCE: Record<string, string> = {
  CAN_SUA: "Bấm Cần sửa",
  SUA_TREN_SHEET: "Sửa trên Google Sheet",
  CHUOT_BAN_NHAP: "Chuốt bản nháp",
  VIDEO_CAN_SUA: "Video: Cần sửa",
  VIDEO_DUYET_NGAY: "Video: duyệt ngay",
  VIDEO_DUYET: "Video: duyệt sau khi sửa",
};

const ASPECT: Record<string, string> = {
  MO_DAU: "Mở đầu",
  CACH_KE: "Cách kể",
  NHIP_DUNG: "Nhịp dựng",
  TRINH_BAY: "Cách trình bày",
  KHAC: "Khác",
};

const when = (iso: string) => new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString("vi-VN");
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "–" : `${v}%`);
const num = (v: number | null | undefined) => (v === null || v === undefined ? "–" : v.toLocaleString("vi-VN"));
const textOf = (side: LearningPair["before"]) => (typeof side === "string" ? side : JSON.stringify(side, null, 1));

interface Props {
  token: string;
  isDirector: boolean;
  onDone: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

export function LearningView({ token, isDirector, onDone, onError }: Props) {
  const [data, setData] = useState<LearningOverview | null>(null);
  const [tab, setTab] = useState<"rules" | "pairs" | "videos" | "notes">("rules");

  const reportError = useRef(onError);
  reportError.current = onError;

  // Depends on the token only: the parent's callbacks change on every render.
  const load = useCallback(async () => {
    try {
      setData(await fetchLearning(token));
    } catch (err) {
      reportError.current(viError(err));
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load]);

  if (!data) return <p className="muted">Đang tải...</p>;

  const proposed = data.rules.filter((r) => r.status === "DE_XUAT");
  const active = data.rules.filter((r) => r.status === "DA_XAC_NHAN");
  const past = data.rules.filter((r) => r.status === "TU_CHOI" || r.status === "NGUNG_AP_DUNG");
  const changed = async (message: string) => {
    await load();
    await onDone(message);
  };

  return (
    <div className="stack">
      <ReportPanel data={data} />

      <div className="row" role="tablist">
        {(
          [
            ["rules", `Quy tắc (${proposed.length} chờ quyết)`],
            ["pairs", "Các lần sửa"],
            ["videos", "Số liệu xem"],
            ["notes", "Kênh khác"],
          ] as const
        ).map(([id, name]) => (
          <button key={id} className={`btn${tab === id ? " primary" : ""}`} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}>
            {name}
          </button>
        ))}
      </div>

      {tab === "rules" && (
        <>
          <h2>Quy tắc đề xuất</h2>
          {proposed.length === 0 && <p className="muted">Không có quy tắc nào chờ quyết.</p>}
          {proposed.map((r) => (
            <RuleCard key={r.id} rule={r} token={token} isDirector={isDirector} onChanged={changed} onError={onError} />
          ))}
          <h2>Quy tắc đang có hiệu lực ({active.length})</h2>
          {active.length === 0 && <p className="muted">Chưa có quy tắc nào.</p>}
          {active.map((r) => (
            <RuleCard key={r.id} rule={r} token={token} isDirector={isDirector} onChanged={changed} onError={onError} />
          ))}
          {past.length > 0 && (
            <details>
              <summary>Đã từ chối hoặc ngừng áp dụng ({past.length})</summary>
              <div className="stack" style={{ marginTop: 12 }}>
                {past.map((r) => (
                  <RuleCard key={r.id} rule={r} token={token} isDirector={false} onChanged={changed} onError={onError} />
                ))}
              </div>
            </details>
          )}
        </>
      )}
      {tab === "pairs" && <PairsPanel pairs={data.pairs} />}
      {tab === "videos" && <VideosPanel data={data} />}
      {tab === "notes" && <NotesPanel data={data} token={token} canWrite={isDirector} onChanged={changed} onError={onError} />}
    </div>
  );
}

function Stat({ label, now, last, base }: { label: string; now: string; last?: string; base?: string }) {
  return (
    <div className="stack" style={{ gap: 2, minWidth: 150 }}>
      <span className="muted">{label}</span>
      <strong className="num" style={{ fontSize: 22 }}>{now}</strong>
      {last !== undefined && <span className="muted num">Tuần trước: {last}{base !== undefined ? ` · Mốc: ${base}` : ""}</span>}
    </div>
  );
}

function ReportPanel({ data }: { data: LearningOverview }) {
  const r = data.report;
  if (!r) {
    return (
      <section className="panel stack">
        <h2>Báo cáo tuần</h2>
        <p className="muted">Chưa có báo cáo. Agent Học hỏi chạy lúc 21:00 Chủ nhật.</p>
      </section>
    );
  }
  const s: ScriptStats = r.scripts;
  const l = r.scripts_last_week;
  const b = r.scripts_baseline;
  return (
    <section className="panel stack">
      <div className="row between">
        <h2>Báo cáo tuần {r.week_start.slice(8, 10)}/{r.week_start.slice(5, 7)}–{r.week_end.slice(8, 10)}/{r.week_end.slice(5, 7)}</h2>
        <span className="muted">Lập lúc {when(r.created_at)}</span>
      </div>
      <div className="row" style={{ gap: 28, alignItems: "flex-start" }}>
        <Stat label="Kịch bản đã quyết" now={num(s.scripts_decided)} last={num(l.scripts_decided)} base={b ? num(b.scripts_decided) : undefined} />
        <Stat label="Duyệt ngay lần đầu" now={pct(s.approved_first_pct)} last={pct(l.approved_first_pct)} base={b ? pct(b.approved_first_pct) : undefined} />
        <Stat label="Lần yêu cầu sửa" now={num(s.revision_requests)} last={num(l.revision_requests)} base={b ? num(b.revision_requests) : undefined} />
        <Stat label="Mức sửa trung bình" now={pct(s.avg_edit_size_pct)} last={pct(l.avg_edit_size_pct)} base={b ? pct(b.avg_edit_size_pct) : undefined} />
        <Stat label="Ý sửa đã tích lũy" now={num(r.points_total)} />
      </div>
      <p>
        Quy tắc đề xuất tuần này: <strong>{r.proposed_this_week.length}</strong> (tối đa {data.limits.per_week}). Đang có hiệu lực:{" "}
        {num(r.active_counts.DIEN_DAT)} diễn đạt, {num(r.active_counts.DUNG)} dựng.
      </p>
      {r.no_proposal_reason && <p className="muted">{r.no_proposal_reason}</p>}
      {r.store_nearly_full.length > 0 && <p className="tag warn">Kho quy tắc {r.store_nearly_full.join(", ")} sắp đầy, nên dọn.</p>}
      {r.videos.videos_decided > 0 && (
        <p>
          Video đã quyết: {r.videos.videos_decided}; duyệt ngay: {r.videos.approved_first_time}.
          {r.videos.qc_over_flagged.length > 0 && ` Agent Kiểm duyệt báo quá tay ở ${r.videos.qc_over_flagged.length} video.`}
          {r.videos.qc_missed.length > 0 && ` Agent Kiểm duyệt bỏ sót ở ${r.videos.qc_missed.length} video.`}
        </p>
      )}
      {(r.run.errors?.length ?? 0) > 0 && (
        <details>
          <summary className="muted">Lỗi trong lần chạy ({r.run.errors!.length})</summary>
          <ul>{r.run.errors!.map((e, i) => <li key={i} className="muted">{e}</li>)}</ul>
        </details>
      )}
    </section>
  );
}

function RuleCard({
  rule,
  token,
  isDirector,
  onChanged,
  onError,
}: {
  rule: StyleRuleInfo;
  token: string;
  isDirector: boolean;
  onChanged: (message: string) => Promise<void>;
  onError: (message: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(rule.text);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const s = STATUS[rule.status];

  const act = async (action: RuleAction, done: string) => {
    setBusy(true);
    try {
      await decideRule(token, rule.id, action, action === "SUA_VA_XAC_NHAN" ? text.trim() : undefined, note.trim());
      setEditing(false);
      await onChanged(done);
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel stack" id={`quy-tac-${rule.code}`}>
      <div className="row between">
        <strong>
          {rule.code} · {KIND[rule.kind]} · {rule.scope === "LAU_DAI" ? "mọi video" : `riêng ${rule.scope_detail}`}
        </strong>
        <span className={`tag ${s.tag}`}>{s.label}</span>
      </div>
      <p style={{ fontSize: 18 }}>{rule.text}</p>
      {(rule.example_before || rule.example_after) && (
        <div className="stack" style={{ gap: 4 }}>
          <span><span className="tag bad">Trước</span> {rule.example_before}</span>
          <span><span className="tag good">Sau</span> {rule.example_after}</span>
        </div>
      )}
      {rule.replaces_codes.length > 0 && <p className="muted">Gộp và thay các quy tắc: {rule.replaces_codes.join(", ")}</p>}
      {rule.standard_change && <p className="muted">Đổi con số trong tiêu chuẩn dựng (cần bản tiêu chuẩn mới): {rule.standard_change}</p>}
      {rule.conflict_note && <p className="tag warn" style={{ whiteSpace: "normal" }}>Có thể mâu thuẫn: {rule.conflict_note}</p>}

      <details>
        <summary className="muted">
          Căn cứ: {rule.evidence.length} lần sửa ở {new Set(rule.evidence.map((e) => e.content_key)).size} bài
        </summary>
        <div className="stack" style={{ marginTop: 10, gap: 10 }}>
          {rule.evidence.map((e) => (
            <div key={e.id} className="stack" style={{ gap: 2 }}>
              <span className="muted">{e.content_key} · {SOURCE[e.source_kind] ?? e.source_kind} · {e.at ? when(e.at) : ""}</span>
              <span>{e.summary}</span>
              {e.before && <span className="muted">Trước: {e.before}</span>}
              {e.after && <span className="muted">Sau: {e.after}</span>}
              {e.note && <span className="muted">Ghi chú của Director: {e.note}</span>}
            </div>
          ))}
        </div>
      </details>

      {rule.events.length > 1 && (
        <details>
          <summary className="muted">Lịch sử</summary>
          <ul>
            {rule.events.map((e, i) => (
              <li key={i} className="muted">
                {when(e.at)} · {ACTION[e.action] ?? e.action} ({CHANNEL[e.channel] ?? e.channel})
                {e.action === "SUA_VA_XAC_NHAN" && ` · câu cũ: “${e.old_text}”`}
                {e.note && ` · ${e.note}`}
              </li>
            ))}
          </ul>
        </details>
      )}

      {isDirector && rule.status === "DE_XUAT" && (
        <div className="stack">
          {editing && (
            <label className="field">
              Câu quy tắc mới
              <textarea rows={2} value={text} onChange={(e) => setText(e.target.value)} />
            </label>
          )}
          <label className="field">
            Ghi chú (không bắt buộc)
            <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Ví dụ: đúng, nhưng chỉ cho video tin tức" />
          </label>
          <div className="row">
            {!editing ? (
              <>
                <button className="btn good" disabled={busy} onClick={() => act("XAC_NHAN", `Đã xác nhận quy tắc ${rule.code}.`)}>Xác nhận</button>
                <button className="btn" disabled={busy} onClick={() => setEditing(true)}>Sửa câu chữ rồi xác nhận</button>
                <button className="btn danger" disabled={busy} onClick={() => act("TU_CHOI", `Đã từ chối quy tắc ${rule.code}.`)}>Từ chối</button>
              </>
            ) : (
              <>
                <button className="btn good" disabled={busy || !text.trim()} onClick={() => act("SUA_VA_XAC_NHAN", `Đã sửa và xác nhận quy tắc ${rule.code}.`)}>
                  Lưu và xác nhận
                </button>
                <button className="btn" disabled={busy} onClick={() => { setEditing(false); setText(rule.text); }}>Thôi</button>
              </>
            )}
          </div>
        </div>
      )}
      {isDirector && rule.status === "DA_XAC_NHAN" && (
        <div className="row">
          <button className="btn danger" disabled={busy} onClick={() => act("NGUNG", `Đã ngừng áp dụng quy tắc ${rule.code}.`)}>Ngừng áp dụng</button>
        </div>
      )}
    </section>
  );
}

function PairsPanel({ pairs }: { pairs: LearningPair[] }) {
  if (pairs.length === 0) return <p className="muted">Chưa có lần sửa nào được lưu bản trước và bản sau.</p>;
  return (
    <div className="stack">
      <p className="muted">Mỗi lần Director sửa hoặc bấm Cần sửa, mới nhất ở trên. Đây là dữ liệu gốc, không ai sửa được.</p>
      {pairs.map((p) => (
        <details key={p.source_id} className="panel">
          <summary>
            {p.content_key} · {SOURCE[p.source_kind] ?? p.source_kind} · {when(p.at)}
            {p.edit_size !== null && p.edit_size !== undefined && ` · sửa ${p.edit_size}% số chữ`}
            {!p.complete && " · thiếu bản trước hoặc sau"}
          </summary>
          {p.note && <p><strong>Ghi chú của Director:</strong> {p.note}</p>}
          <div className="row" style={{ alignItems: "flex-start", gap: 16 }}>
            <div className="grow stack" style={{ gap: 4 }}>
              <span className="tag bad">Trước</span>
              <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>{textOf(p.before) || "(không có)"}</pre>
            </div>
            <div className="grow stack" style={{ gap: 4 }}>
              <span className="tag good">Sau</span>
              <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>{textOf(p.after) || "(không có)"}</pre>
            </div>
          </div>
        </details>
      ))}
    </div>
  );
}

function VideosPanel({ data }: { data: LearningOverview }) {
  const perf = data.performance;
  return (
    <div className="stack">
      <p className="muted">
        TikTok: tải tệp số liệu dạng CSV từ trang quản lý kênh, chép vào thư mục VIDEO/So lieu/TikTok. YouTube:{" "}
        {perf.youtube_connected ? "đã kết nối, máy tự lấy mỗi Chủ nhật." : "chưa kết nối (cần chạy lệnh kết nối YouTube một lần)."}
      </p>
      {!perf.enough_to_compare && perf.count > 0 && (
        <p className="muted">Mới có {perf.count} video có số; dưới 20 video chỉ liệt kê, chưa kết luận kiểu nào hiệu quả hơn.</p>
      )}
      {perf.count === 0 ? (
        <p className="muted">Chưa có số liệu xem.</p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="num" style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                {["Nền tảng", "Video", "Ngày đăng", "Lượt xem", "Xem TB (giây)", "Xem hết", "Thích", "Bình luận", "Chia sẻ", "Theo dõi mới"].map((h) => (
                  <th key={h} style={{ textAlign: "left", padding: 6 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {perf.videos.map((v) => (
                <tr key={`${v.platform}-${v.post_id}`}>
                  <td style={{ padding: 6 }}>{v.platform === "TIKTOK" ? "TikTok" : "YouTube"}</td>
                  <td style={{ padding: 6 }}>{v.title || v.post_id}</td>
                  <td style={{ padding: 6 }}>{v.posted_on}</td>
                  <td style={{ padding: 6 }}>{num(v.views)}</td>
                  <td style={{ padding: 6 }}>{num(v.avg_watch_sec)}</td>
                  <td style={{ padding: 6 }}>{pct(v.completion_pct)}</td>
                  <td style={{ padding: 6 }}>{num(v.likes)}</td>
                  <td style={{ padding: 6 }}>{num(v.comments)}</td>
                  <td style={{ padding: 6 }}>{num(v.shares)}</td>
                  <td style={{ padding: 6 }}>{num(v.new_followers)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function NotesPanel({
  data,
  token,
  canWrite,
  onChanged,
  onError,
}: {
  data: LearningOverview;
  token: string;
  canWrite: boolean;
  onChanged: (message: string) => Promise<void>;
  onError: (message: string) => void;
}) {
  const [aspect, setAspect] = useState("MO_DAU");
  const [observation, setObservation] = useState("");
  const [channel, setChannel] = useState("");
  const [link, setLink] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await addChannelNote(token, { aspect, observation: observation.trim(), channel: channel.trim(), link: link.trim() });
      setObservation("");
      setLink("");
      await onChanged("Đã lưu ghi chép.");
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <p className="muted">
        Học cách làm, không chép nội dung. Thả video mẫu vào thư mục VIDEO/Video mẫu (mỗi kênh một thư mục con); Agent Học hỏi xem và ghi
        chép vào Chủ nhật. Có thể tự ghi thêm ở đây.
      </p>
      {canWrite && (
        <form className="panel stack" onSubmit={save}>
          <div className="row">
            <label className="field grow">
              Kênh
              <input value={channel} onChange={(e) => setChannel(e.target.value)} placeholder="Tên kênh" />
            </label>
            <label className="field grow">
              Đường dẫn video (nếu có)
              <input value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://..." />
            </label>
            <label className="field">
              Phần học
              <select value={aspect} onChange={(e) => setAspect(e.target.value)}>
                {Object.entries(ASPECT).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
          </div>
          <label className="field">
            Nhận xét bằng lời của mình (trích nguyên văn tối đa 15 chữ)
            <textarea rows={3} value={observation} onChange={(e) => setObservation(e.target.value)} required />
          </label>
          <div className="row">
            <button className="btn primary" disabled={busy || !observation.trim()}>Lưu ghi chép</button>
          </div>
        </form>
      )}
      {data.notes.length === 0 && <p className="muted">Chưa có ghi chép nào.</p>}
      {data.notes.map((n) => (
        <section key={n.id} className="panel stack" style={{ gap: 6 }}>
          <span className="muted">
            {ASPECT[n.aspect] ?? n.aspect} · {n.channel || "(không rõ kênh)"} · {n.written_by === "DIRECTOR" ? "Director ghi" : "Agent Học hỏi ghi"} ·{" "}
            {when(n.created_at)}
          </span>
          <span>{n.observation}</span>
          {n.sample_file && <span className="muted">Tệp mẫu: {n.sample_file}</span>}
          {/^https?:\/\//.test(n.link) && (
            <a href={n.link} target="_blank" rel="noreferrer noopener" className="muted">{n.link}</a>
          )}
        </section>
      ))}
    </div>
  );
}
