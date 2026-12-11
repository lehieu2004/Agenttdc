import { useState } from "react";
import { createTask, MediaTask, produceMediaForTask } from "@/lib/api";
import { viError, viScope } from "@/lib/vi";
import { requiredField, StatusTag } from "./ui";

const SCOPES: Record<string, string> = {
  short_video_vertical: "Video ngắn, dọc 9:16",
  long_video_landscape: "Video dài, ngang 16:9",
  image_poster_thumb: "Hình ảnh, ảnh bìa",
};

interface Props {
  token: string;
  departmentId: string | null;
  tasks: MediaTask[];
  onDone: (message: string) => Promise<void>;
  onError: (message: string) => void;
}

export function ProduceView({ token, departmentId, tasks, onDone, onError }: Props) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [scope, setScope] = useState("short_video_vertical");
  const [busyId, setBusyId] = useState<string | null>(null);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!departmentId || !title.trim()) return;
    try {
      await createTask(token, { title: title.trim(), description: description.trim(), department_id: departmentId, target_scope: scope });
      setTitle("");
      setDescription("");
      await onDone("Đã tạo công việc.");
    } catch (err) {
      onError(viError(err));
    }
  };

  const produce = async (id: string) => {
    setBusyId(id);
    try {
      await produceMediaForTask(token, id);
      await onDone("Đã sản xuất xong và gửi sang mục Phê duyệt.");
    } catch (err) {
      onError(viError(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="today">
      {tasks.length === 0 ? (
        <div className="empty">Chưa có công việc nào.</div>
      ) : (
        <div className="list">
          {tasks.map((t) => (
            <div className="item" key={t.id}>
              <span className="grow">
                <strong>{t.title}</strong>
                <span className="muted">{viScope(t.target_scope)}</span>
              </span>
              <StatusTag status={t.status} />
              <button className="btn" disabled={busyId !== null} onClick={() => produce(t.id)}>
                {busyId === t.id ? "Đang làm..." : "Sản xuất"}
              </button>
            </div>
          ))}
        </div>
      )}
      <form className="panel stack" onSubmit={create}>
        <h2>Thêm công việc khác</h2>
        <label className="field">Tiêu đề<input value={title} onChange={(e) => setTitle(e.target.value)} {...requiredField} /></label>
        <label className="field">Mô tả<textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} /></label>
        <label className="field">
          Loại
          <select value={scope} onChange={(e) => setScope(e.target.value)}>
            {Object.entries(SCOPES).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
          </select>
        </label>
        <button className="btn primary" disabled={!departmentId}>Tạo công việc</button>
      </form>
    </div>
  );
}
