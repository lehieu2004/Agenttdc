import { useState } from "react";
import { ContentItem, MonthContent } from "@/lib/api";
import { Prompter } from "./Prompter";
import { ScriptReview } from "./ScriptReview";
import { formatDay } from "./ui";

interface Props {
  token: string;
  content: MonthContent;
  today: string;
  item: ContentItem | null;
  waiting: number;
  onReview: () => void;
  onDone: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

export function TodayView({ token, content, today, item, waiting, onReview, onDone, onError }: Props) {
  const [reading, setReading] = useState(false);
  const [copied, setCopied] = useState(false);
  const ready = content.items.filter((i) => i.script).length;
  const total = content.items.length;
  const lines = item?.script?.lines ?? [];

  const copy = async () => {
    await navigator.clipboard.writeText(lines.map((l) => l.say).join("\n\n"));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="today">
      <section className="panel">
        {!item ? (
          <div className="stack">
            <h2>Chưa có kịch bản sắp tới</h2>
            <p className="muted">Tối Thứ Bảy AI gửi gợi ý, 18:00 Chủ nhật viết xong kịch bản cả tuần.</p>
          </div>
        ) : (
          <>
            <div className="stack" style={{ marginBottom: 20 }}>
              <div className="row">
                <span className="tag info">{item.pillar}</span>
                <span className="muted">
                  {item.date === today ? "Hôm nay" : formatDay(item.date)}
                  {item.script && `, khoảng ${item.script.duration_sec} giây`}
                </span>
              </div>
              <h2 style={{ fontSize: 24, lineHeight: 1.3 }}>{item.title}</h2>
              {item.script ? (
                <div className="row">
                  <button className="btn primary" onClick={() => setReading(true)}>Mở chế độ đọc khi quay</button>
                  <button className="btn" onClick={copy}>{copied ? "Đã sao chép" : "Sao chép lời thoại"}</button>
                </div>
              ) : (
                <>
                  {item.hook && <p>Mở đầu: “{item.hook}”</p>}
                  <p className="muted">{item.why || item.angle}. Kịch bản cả tuần được viết lúc 18:00 Chủ nhật.</p>
                </>
              )}
            </div>
            {lines.map((line, i) => (
              <div className="line" key={i}>
                <p className="say">{line.say}</p>
                <p className="muted"><strong>Hình:</strong> {line.show}</p>
              </div>
            ))}
          </>
        )}
      </section>

      <aside className="stack">
        {item?.script && <ScriptReview key={item.script_sha256} token={token} item={item} onDone={onDone} onError={onError} />}
        {waiting > 0 && (
          <section className="panel stack">
            <h2 className="num">{waiting} sản phẩm chờ duyệt</h2>
            <button className="btn good" onClick={onReview}>Duyệt ngay</button>
          </section>
        )}
        <section className="panel stack">
          <h2>Kịch bản tháng này</h2>
          <p className="num">Đã viết {ready} trên {total}</p>
          <div className="progress"><i style={{ width: `${total ? (ready / total) * 100 : 0}%` }} /></div>
          {content.theme && <p className="muted">Chủ đề: {content.theme}</p>}
          {content.sheet_url && <a className="btn" href={content.sheet_url} target="_blank" rel="noreferrer">Mở Google Sheet</a>}
        </section>
      </aside>

      {reading && <Prompter lines={lines.map((l) => l.say)} onClose={() => setReading(false)} />}
    </div>
  );
}
