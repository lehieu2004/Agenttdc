import { ContentItem, MonthContent } from "@/lib/api";
import { formatDay } from "./ui";

export function PlanView({ content, today, onOpen }: { content: MonthContent; today: string; onOpen: (item: ContentItem) => void }) {
  if (content.items.length === 0) {
    return <div className="empty">Tháng này chưa có kế hoạch. AI sẽ lập trong lần chạy 07:00 tới.</div>;
  }
  return (
    <div className="list">
      {content.items.map((item) => (
        <button key={item.date} className={`item ${item.date === today ? "now" : ""}`} onClick={() => onOpen(item)}>
          <span className="grow">
            <strong>{item.title}</strong>
            <span className="muted">{formatDay(item.date)}, {item.pillar.toLowerCase()}</span>
          </span>
          <span className={`tag ${item.script ? "good" : ""}`}>{item.script ? "Có kịch bản" : "Kế hoạch"}</span>
        </button>
      ))}
    </div>
  );
}
