import { ContentItem, MonthContent } from "@/lib/api";
import { formatDay, ScriptTag } from "./ui";

export function PlanView({ content, today, onOpen }: { content: MonthContent; today: string; onOpen: (item: ContentItem) => void }) {
  if (content.items.length === 0) {
    return <div className="empty">Tháng này chưa có kế hoạch. AI sẽ gửi gợi ý lúc 20:00 Thứ Bảy.</div>;
  }
  return (
    <div className="list">
      {content.items.map((item) => (
        <button key={item.date} className={`item ${item.date === today ? "now" : ""}`} onClick={() => onOpen(item)}>
          <span className="grow">
            <strong>{item.title}</strong>
            <span className="muted">{formatDay(item.date)}, {item.pillar.toLowerCase()}</span>
          </span>
          <ScriptTag item={item} />
        </button>
      ))}
    </div>
  );
}
