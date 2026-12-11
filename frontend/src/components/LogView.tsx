import { AgentRunInfo, AuditLogInfo } from "@/lib/api";
import { viAction, viAgent, viAuditDetail, viModel, viRole } from "@/lib/vi";
import { StatusTag } from "./ui";

const time = (value: string) => new Date(value).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });

export function LogView({ logs, runs }: { logs: AuditLogInfo[]; runs: AgentRunInfo[] }) {
  return (
    <div className="stack" style={{ gap: 28 }}>
      <section className="stack">
        <h2>Hoạt động gần đây</h2>
        {logs.length === 0 ? (
          <div className="empty">Chưa có hoạt động hoặc bạn không có quyền xem.</div>
        ) : (
          <div className="list">
            {logs.slice(0, 50).map((log) => (
              <div className="item" key={log.id}>
                <span className="grow">
                  <strong>{viAction(log.action)}</strong>
                  <span className="muted">{[viRole(log.actor_role), viAuditDetail(log.detail)].filter(Boolean).join(", ")}</span>
                </span>
                <span className="muted num">{time(log.created_at)}</span>
              </div>
            ))}
          </div>
        )}
      </section>
      <section className="stack">
        <h2>Lượt sản xuất của AI</h2>
        {runs.length === 0 ? (
          <div className="empty">Chưa có lượt sản xuất nào.</div>
        ) : (
          <div className="list">
            {runs.slice(0, 20).map((run) => (
              <div className="item" key={run.id}>
                <span className="grow">
                  <strong>{viAgent(run.agent_code)}</strong>
                  <span className="muted">{time(run.started_at)}, kịch bản: {viModel(run.model_used)}</span>
                </span>
                <StatusTag status={run.status} />
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
