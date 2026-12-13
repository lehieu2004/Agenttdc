"use client";

import { useCallback, useEffect, useState } from "react";
import { AgentsView } from "@/components/AgentsView";
import { LearningView } from "@/components/LearningView";
import { LoginForm } from "@/components/LoginForm";
import { LogView } from "@/components/LogView";
import { PlanView } from "@/components/PlanView";
import { VideoEditView } from "@/components/VideoEditView";
import { ProduceView } from "@/components/ProduceView";
import { ReviewView } from "@/components/ReviewView";
import { TodayView } from "@/components/TodayView";
import {
  AgentRunInfo,
  ApiError,
  ApprovalRequest,
  AuditLogInfo,
  ContentItem,
  CurrentUser,
  Department,
  fetchAgentRuns,
  fetchApprovals,
  fetchAuditLogs,
  fetchDepartments,
  fetchMe,
  fetchMonthContent,
  fetchTasks,
  logout,
  MediaTask,
  MonthContent,
} from "@/lib/api";
import { viError, viRole } from "@/lib/vi";

const TOKEN_KEY = "tdc_session_token";

const VIEWS = [
  { id: "today", name: "Hôm nay" },
  { id: "plan", name: "Kế hoạch tháng" },
  { id: "review", name: "Phê duyệt" },
  { id: "produce", name: "Sản xuất" },
  { id: "learn", name: "Học hỏi" },
  { id: "agents", name: "Agent" },
  { id: "office", name: "Văn phòng ảo" },
  { id: "log", name: "Nhật ký" },
] as const;

type ViewId = (typeof VIEWS)[number]["id"];

interface Data {
  user: CurrentUser;
  departments: Department[];
  tasks: MediaTask[];
  approvals: ApprovalRequest[];
  runs: AgentRunInfo[];
  logs: AuditLogInfo[];
  content: MonthContent;
}

const todayInVietnam = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Ho_Chi_Minh" }).format(new Date());

async function loadData(token: string): Promise<Data> {
  const user = await fetchMe(token);
  const month = todayInVietnam().slice(0, 7);
  const isDirector = user.role === "HUMAN_DIRECTOR";
  const [departments, tasks, approvals, runs, logs, content] = await Promise.all([
    fetchDepartments(token),
    fetchTasks(token),
    fetchApprovals(token),
    fetchAgentRuns(token),
    fetchAuditLogs(token).catch(() => []),
    isDirector ? fetchMonthContent(token, month) : { month, items: [] },
  ]);
  return { user, departments, tasks, approvals, runs, logs, content };
}

export default function HomePage() {
  const [token, setToken] = useState<string | null>(null);
  const [data, setData] = useState<Data | null>(null);
  const [view, setView] = useState<ViewId>("today");
  const [openDate, setOpenDate] = useState<string | null>(null);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");

  const endSession = useCallback((message = "") => {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken("");
    setData(null);
    setView("today");
    setOpenDate(null);
    setSuccess("");
    setError(message);
  }, []);

  const refresh = useCallback(
    async (activeToken: string) => {
      try {
        setData(await loadData(activeToken));
        setError("");
      } catch (err) {
        const status = err instanceof ApiError ? err.status : 0;
        if (status === 401) endSession("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.");
        else if (status === 404) setError("Backend đang chạy bản cũ. Hãy tắt và bật lại cửa sổ backend.");
        else setError(viError(err));
      }
    },
    [endSession]
  );

  useEffect(() => setToken(sessionStorage.getItem(TOKEN_KEY) ?? ""), []);

  useEffect(() => {
    if (token) refresh(token);
  }, [token, refresh]);

  if (token === null) return null;

  if (!token) {
    return (
      <LoginForm
        message={error}
        onLogin={(newToken) => {
          sessionStorage.setItem(TOKEN_KEY, newToken);
          setError("");
          setToken(newToken);
        }}
      />
    );
  }

  if (!data) {
    return (
      <main className="login">
        <div className="stack" style={{ justifyItems: "center" }}>
          <p role="status">{error || "Đang tải..."}</p>
          {error && (
            <div className="row">
              <button className="btn primary" onClick={() => refresh(token)}>Thử lại</button>
              <button className="btn" onClick={() => endSession()}>Đăng xuất</button>
            </div>
          )}
        </div>
      </main>
    );
  }

  const today = todayInVietnam();
  const waiting = data.approvals.filter((r) => r.approval_status === "IN_REVIEW").length;
  // Today's item, or the next one when today has none.
  const shownItem = data.content.items.find((i) => (openDate ? i.date === openDate : i.date >= today)) ?? null;
  const pendingScripts = data.content.items.filter((i) => i.script && !i.review && i.date >= today);
  const toReview = waiting + pendingScripts.length;
  const viewName = VIEWS.find((v) => v.id === view)?.name;
  // ADR-0016: only the Director and the technical admin steer agents (the server checks this too).
  const canSteer = data.user.role === "HUMAN_DIRECTOR" || data.user.role === "SYSTEM_ADMIN";

  const go = (id: ViewId) => {
    setView(id);
    setOpenDate(null);
    setSuccess("");
    setError("");
    refresh(token);
  };

  const openScript = (item: ContentItem) => {
    setOpenDate(item.date);
    setView("today");
  };

  const onDone = async (message: string) => {
    await refresh(token);
    setSuccess(message);
  };

  const onError = (message: string) => {
    setSuccess("");
    setError(message);
  };

  return (
    <div className="shell">
      <aside className="side">
        <div className="brand">TDC AI Enterprise</div>
        <nav aria-label="Menu chính">
          {VIEWS.filter((v) => v.id !== "agents" || canSteer).map((v) => (
            <button key={v.id} aria-current={view === v.id ? "page" : undefined} onClick={() => go(v.id)}>
              {v.name}
              {v.id === "review" && toReview > 0 && <span className="count num">{toReview}</span>}
            </button>
          ))}
        </nav>
        <div className="who">
          <span>{viRole(data.user.role)}</span>
          <button
            onClick={async () => {
              await logout(token).catch(() => undefined);
              endSession();
            }}
          >
            Đăng xuất
          </button>
        </div>
      </aside>

      <main className="main">
        <header className="head row between">
          <h1>{openDate ? "Kịch bản" : viewName}</h1>
          {openDate && <button className="btn" onClick={() => go("plan")}>Về kế hoạch tháng</button>}
        </header>
        {error && <div className="notice bad" role="alert">{error}</div>}
        {success && <div className="notice good" role="status">{success}</div>}

        {view === "today" && <TodayView token={token} content={data.content} today={today} item={shownItem} waiting={waiting} onReview={() => go("review")} onDone={onDone} onError={onError} />}
        {view === "plan" && (
          <PlanView
            content={data.content}
            today={today}
            onOpen={openScript}
          />
        )}
        {view === "review" && (
          <div className="stack">
            {pendingScripts.length > 0 && (
              <>
                <h2>Kịch bản chờ duyệt</h2>
                <PlanView content={{ ...data.content, items: pendingScripts }} today={today} onOpen={openScript} />
                <h2>Video và hình ảnh</h2>
              </>
            )}
            <ReviewView token={token} user={data.user} approvals={data.approvals} tasks={data.tasks} onDone={onDone} onError={onError} />
          </div>
        )}
        {view === "produce" && data.user.role === "HUMAN_DIRECTOR" && (
          <VideoEditView token={token} items={data.content.items} onDone={onDone} onError={onError} />
        )}
        {view === "produce" && (
          <ProduceView
            token={token}
            departmentId={(data.departments.find((d) => d.code === "MEDIA") ?? data.departments[0])?.id ?? null}
            tasks={data.tasks}
            onDone={onDone}
            onError={onError}
          />
        )}
        {view === "learn" && (
          <LearningView token={token} isDirector={data.user.role === "HUMAN_DIRECTOR"} onDone={onDone} onError={onError} />
        )}
        {view === "agents" && canSteer && (
          <AgentsView token={token} onGo={(id) => go(id as ViewId)} onDone={(m) => { setError(""); setSuccess(m); }} onError={onError} />
        )}
        {view === "office" && (
          <div className="stack">
            <p className="muted">
              Toàn bộ nhân sự và tiến độ xây dựng Agent, cập nhật mỗi khi một chat làm xong việc.{" "}
              <a href="/van-phong" target="_blank" rel="noopener">Mở toàn màn hình</a>
            </p>
            {/* Trang tĩnh public/van-phong/ (dựng bằng docs/tien-do/tinh_van_phong.py), cùng địa chỉ với trang quản trị. */}
            <iframe className="office-frame" src="/van-phong" title="Văn phòng ảo 3D" />
          </div>
        )}
        {view === "log" && <LogView logs={data.logs} runs={data.runs} />}
      </main>
    </div>
  );
}
