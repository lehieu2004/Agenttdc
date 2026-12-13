import { ContentItem } from "@/lib/api";
import { viStatus } from "@/lib/vi";

const TONE: Record<string, string> = {
  IN_REVIEW: "warn",
  WAITING_APPROVAL: "warn",
  REVISION_REQUIRED: "warn",
  APPROVED: "good",
  RELEASED: "good",
  DONE: "good",
  SUCCEEDED: "good",
  SUCCESS: "good",
  COMPLETED: "good",
  REJECTED: "bad",
  FAILED: "bad",
  IN_PROGRESS: "info",
  RUNNING: "info",
};

export function StatusTag({ status }: { status: string }) {
  return <span className={`tag ${TONE[status] ?? ""}`}>{viStatus(status)}</span>;
}

export function ScriptTag({ item }: { item: ContentItem }) {
  if (!item.script) return <span className="tag">Kế hoạch</span>;
  return <StatusTag status={item.review?.status ?? "IN_REVIEW"} />;
}

// Replace the browser's own (often English) "required field" message.
export const requiredField = {
  required: true,
  onInvalid: (e: React.FormEvent<HTMLInputElement>) => e.currentTarget.setCustomValidity("Vui lòng nhập mục này."),
  onInput: (e: React.FormEvent<HTMLInputElement>) => e.currentTarget.setCustomValidity(""),
};

export function formatDay(date: string): string {
  return new Date(`${date}T00:00:00`).toLocaleDateString("vi-VN", { weekday: "long", day: "2-digit", month: "2-digit" });
}
