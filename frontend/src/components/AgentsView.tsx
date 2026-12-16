"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AgentControlInfo, AgentScheduleInfo, fetchAgentControl, runAgentSchedule, setAgentActive } from "@/lib/api";
import { viError } from "@/lib/vi";
import { StatusTag } from "./ui";

// ADR-0016: see and steer every agent. Only agents run by Windows schedules can be run or paused here.

const ORDER = ["market_data_agent", "content_editor", "video_editor", "ai_controller_qc", "learning_agent"];

const PAGE_NAME: Record<string, string> = { produce: "Sản xuất", review: "Phê duyệt" };

const MODE: Record<AgentControlInfo["mode"], string> = {
  windows: "Lịch trên máy chủ",
  claude_app: "Lịch trong ứng dụng Claude",
  on_demand: "Chạy khi được giao",
};

const time = (value: string | null) =>
  value
    ? new Date(value).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })
    : "—";

function resultText(s: AgentScheduleInfo): { text: string; tone: string } {
  if (!s.found) return { text: "Không thấy lịch", tone: "bad" };
  if (s.state === "Disabled") return { text: "Đã tắt", tone: "" };
  if (s.state === "Running" || s.last_result === 267009) return { text: "Đang chạy", tone: "info" };
  if (s.last_result === 267011 || s.last_result === null) return { text: "Chưa chạy lần nào", tone: "" };
  if (s.last_result === 0) return { text: "Lần trước thành công", tone: "good" };
  return { text: `Lần trước lỗi (mã ${s.last_result})`, tone: "bad" };
}

function sortAgents(list: AgentControlInfo[]): AgentControlInfo[] {
  const rank = (code: string) => (ORDER.includes(code) ? ORDER.indexOf(code) : ORDER.length);
  return [...list].sort((a, b) => rank(a.code) - rank(b.code) || a.name.localeCompare(b.name));
}

export function AgentsView({
  token,
  onGo,
  onDone,
  onError,
}: {
  token: string;
  onGo: (view: string) => void;
  onDone: (message: string) => void;
  onError: (message: string) => void;
}) {
  const [agents, setAgents] = useState<AgentControlInfo[] | null>(null);
  const [busy, setBusy] = useState("");

  // The parent makes a new onError on every render; keep the latest in a ref so loading runs once.
  const onErrorRef = useRef(onError);
  onErrorRef.current = onError;

  const load = useCallback(async () => {
    try {
      setAgents(sortAgents(await fetchAgentControl(token)));
    } catch (err) {
      onErrorRef.current(viError(err));
      setAgents([]);
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load]);

  const replace = (updated: AgentControlInfo) =>
    setAgents((list) => (list ? list.map((a) => (a.code === updated.code ? updated : a)) : list));

  const act = async (id: string, confirmText: string, call: () => Promise<AgentControlInfo>, doneText: string) => {
    if (!window.confirm(confirmText)) return;
    setBusy(id);
    try {
      replace(await call());
      onDone(doneText);
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusy("");
    }
  };

  if (agents === null) return <div className="empty">Đang tải danh sách Agent…</div>;
  if (agents.length === 0) return <div className="empty">Chưa có Agent nào hoặc bạn không có quyền xem.</div>;

  const main = agents.filter((a) => ORDER.includes(a.code));
  const other = agents.filter((a) => !ORDER.includes(a.code));

  const card = (a: AgentControlInfo) => {
    const steerable = a.mode === "windows";
    return (
      <section className="panel stack" key={a.code} aria-labelledby={`agent-${a.code}`}>
        <div className="row between">
          <div className="stack" style={{ gap: 4 }}>
            <h2 id={`agent-${a.code}`}>{a.name}</h2>
            <span className="muted">{a.role_description || a.note}</span>
          </div>
          <div className="row">
            <span className="tag">{MODE[a.mode]}</span>
            {steerable && <span className={`tag ${a.is_active ? "good" : "warn"}`}>{a.is_active ? "Đang bật" : "Tạm dừng"}</span>}
          </div>
        </div>

        <p className="muted">{a.note}</p>

        {steerable && !a.scheduler_reachable && (
          <div className="notice bad" role="alert">Không đọc được lịch Windows trên máy chủ. Thông tin lịch có thể thiếu.</div>
        )}

        {steerable && a.out_of_sync && (
          <div className="notice bad" role="alert">
            Công tắc bật/tắt không khớp với lịch Windows thật. Bấm "Tạm dừng" hoặc "Bật lại" để đồng bộ lại.
          </div>
        )}

        {a.schedules.length > 0 && (
          <div className="list">
            {a.schedules.map((s) => {
              const r = resultText(s);
              const id = `${a.code}/${s.key}`;
              return (
                <div className="item" key={s.key}>
                  <span className="grow">
                    <strong>{s.label}</strong>
                    <span className="muted">
                      Lần tới: {s.state === "Disabled" ? "đã tắt" : time(s.next_run)} · Lần trước: {time(s.last_run)}
                    </span>
                  </span>
                  <span className={`tag ${r.tone}`}>{r.text}</span>
                  <button
                    className="btn"
                    disabled={!a.is_active || !s.found || busy !== ""}
                    onClick={() =>
                      act(id, `Cho "${s.label}" chạy ngay bây giờ?`, () => runAgentSchedule(token, a.code, s.key), `Đã cho "${s.label}" chạy. Tải lại sau ít phút để xem kết quả.`)
                    }
                  >
                    {busy === id ? "Đang gửi…" : "Chạy ngay"}
                  </button>
                </div>
              );
            })}
          </div>
        )}

        <div className="row">
          {steerable &&
            (a.is_active ? (
              <button
                className="btn danger"
                disabled={busy !== ""}
                onClick={() =>
                  act(a.code, `Tạm dừng ${a.name}? Mọi lịch của Agent này sẽ tắt cho tới khi bạn bật lại.`, () => setAgentActive(token, a.code, false), `Đã tạm dừng ${a.name}.`)
                }
              >
                {busy === a.code ? "Đang tạm dừng…" : "Tạm dừng"}
              </button>
            ) : (
              <button
                className="btn good"
                disabled={busy !== ""}
                onClick={() => act(a.code, `Bật lại ${a.name}?`, () => setAgentActive(token, a.code, true), `Đã bật lại ${a.name}.`)}
              >
                {busy === a.code ? "Đang bật…" : "Bật lại"}
              </button>
            ))}
          {a.view && PAGE_NAME[a.view] && (
            <button className="btn primary" onClick={() => onGo(a.view!)}>
              Giao việc ở trang {PAGE_NAME[a.view]}
            </button>
          )}
        </div>

        {a.recent_runs.length > 0 && (
          <div className="stack" style={{ gap: 6 }}>
            <strong>Lượt chạy gần đây</strong>
            <div className="list">
              {a.recent_runs.map((run) => (
                <div className="item" key={run.id}>
                  <span className="grow">
                    <span>{time(run.started_at)}</span>
                    {run.output_summary && <span className="muted">{run.output_summary.slice(0, 160)}</span>}
                  </span>
                  <StatusTag status={run.status} />
                </div>
              ))}
            </div>
          </div>
        )}

        {a.log_tail && (
          <details>
            <summary>Xem nhật ký máy chủ</summary>
            <pre className="log">{a.log_tail}</pre>
          </details>
        )}
      </section>
    );
  };

  return (
    <div className="stack" style={{ gap: 20 }}>
      <div className="row between">
        <p className="muted">Bật, tạm dừng, cho chạy ngay và xem tình hình từng Agent. Không thao tác nào ở đây duyệt nội dung.</p>
        <button className="btn" disabled={busy !== ""} onClick={() => { setAgents(null); load(); }}>
          Tải lại
        </button>
      </div>
      {main.map(card)}
      {other.length > 0 && (
        <details>
          <summary>Agent thời thí điểm ({other.length})</summary>
          <div className="stack" style={{ gap: 20, marginTop: 12 }}>{other.map(card)}</div>
        </details>
      )}
    </div>
  );
}
