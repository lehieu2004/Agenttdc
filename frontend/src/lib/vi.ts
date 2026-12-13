// Vietnamese display text. API codes stay in English; translate them only for display.

const STATUS: Record<string, string> = {
  TODO: "Chưa làm",
  IN_PROGRESS: "Đang làm",
  QC_REVIEW: "Đang kiểm tra chất lượng",
  WAITING_APPROVAL: "Chờ duyệt",
  DONE: "Hoàn thành",
  DRAFT: "Bản nháp",
  IN_REVIEW: "Chờ duyệt",
  APPROVED: "Đã duyệt",
  REVISION_REQUIRED: "Cần chỉnh sửa",
  REJECTED: "Đã từ chối",
  RELEASED: "Đã phát hành",
  SUPERSEDED: "Đã thay bằng bản mới",
  RUNNING: "Đang chạy",
  SUCCEEDED: "Thành công",
  SUCCESS: "Thành công",
  COMPLETED: "Hoàn thành",
  FAILED: "Thất bại",
};

const ROLE: Record<string, string> = {
  HUMAN_DIRECTOR: "Giám đốc",
  SYSTEM_ADMIN: "Quản trị hệ thống",
  AGENT_SERVICE: "Trợ lý AI",
};

const AGENT: Record<string, string> = {
  media_strategist: "Trợ lý kịch bản",
  media_producer: "Trợ lý sản xuất",
  ai_controller_qc: "Trợ lý kiểm tra chất lượng",
};

const AGENT_DUTY: Record<string, string> = {
  media_strategist: "Lập ý tưởng, kịch bản và phân cảnh",
  media_producer: "Dựng hình ảnh và video",
  ai_controller_qc: "Kiểm tra thông số kỹ thuật của sản phẩm",
};

const SCOPE: Record<string, string> = {
  short_video_vertical: "Video ngắn",
  long_video_landscape: "Video dài",
  image_poster_thumb: "Hình ảnh",
};

const ACTION: Record<string, string> = {
  LOGIN_SUCCEEDED: "Đăng nhập thành công",
  LOGIN_FAILED: "Đăng nhập sai mật khẩu",
  LOGIN_BLOCKED_LOCKED: "Chặn đăng nhập: tài khoản đang tạm khóa",
  PASSWORD_SET: "Đặt mật khẩu mới",
  TASK_CREATED: "Tạo công việc",
  ASSET_VERSION_CREATED: "Tạo phiên bản sản phẩm",
  APPROVAL_SUBMITTED: "Gửi duyệt",
  APPROVAL_APPROVED: "Duyệt sản phẩm",
  APPROVAL_REVISION_REQUIRED: "Yêu cầu chỉnh sửa",
  APPROVAL_REJECTED: "Từ chối sản phẩm",
  APPROVAL_SUPERSEDED: "Thay bằng bản mới",
  ASSET_RELEASED: "Phát hành sản phẩm",
  RBAC_DENIED: "Chặn thao tác không có quyền",
  UNAUTHORIZED_APPROVAL_ATTEMPT: "Chặn duyệt trái phép",
  UNAUTHORIZED_RELEASE_ATTEMPT: "Chặn phát hành trái phép",
  UNAUTHORIZED_DOWNLOAD_BLOCKED: "Chặn tải về trái phép",
  UNAPPROVED_DOWNLOAD_BLOCKED: "Chặn tải về khi chưa duyệt",
  SCOPE_MISMATCH_BLOCKED: "Chặn phát hành sai định dạng",
  ARTIFACT_INTEGRITY_FAILED: "Chặn: tệp đã bị thay đổi",
  DIRECTOR_CREATION_BLOCKED: "Chặn tạo tài khoản Giám đốc",
  USER_CREATED: "Tạo tài khoản",
  DEPARTMENT_CREATED: "Tạo phòng ban",
  SCRIPT_APPROVED: "Duyệt kịch bản",
  SCRIPT_REVISION_REQUIRED: "Yêu cầu sửa kịch bản",
  USERNAME_CHANGED: "Đổi tên đăng nhập",
  AGENT_RUN_NOW: "Cho Agent chạy ngay",
  AGENT_PAUSED: "Tạm dừng Agent",
  AGENT_RESUMED: "Bật lại Agent",
};

const RESOURCE: Record<string, string> = {
  user: "Tài khoản",
  task: "Công việc",
  asset_version: "Phiên bản",
  approval_request: "Yêu cầu duyệt",
  department: "Phòng ban",
  endpoint: "Chức năng",
  script: "Kịch bản",
  agent: "Agent",
};

const SCREEN_ERRORS: [RegExp, string][] = [
  [/Login required|session expired/i, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."],
  [/Invalid credentials/i, "Sai thông tin đăng nhập hoặc tài khoản đang tạm khóa."],
  [/Insufficient permissions|^Only HUMAN_DIRECTOR/i, "Bạn không có quyền thực hiện thao tác này."],
  [/integrity check failed/i, "Tệp đã bị thay đổi hoặc chưa được xác nhận. Hãy sản xuất lại phiên bản mới."],
  [/missing or unreadable/i, "Không tìm thấy hoặc không đọc được tệp sản phẩm."],
  [/must be IN_REVIEW/i, "Sản phẩm này không còn ở trạng thái chờ duyệt. Hãy tải lại trang."],
  [/Only DRAFT/i, "Đã có phiên bản mới hơn. Hãy tải lại trang."],
  [/must be APPROVED|unless APPROVED/i, "Sản phẩm chưa được duyệt."],
  [/Scope mismatch/i, "Sản phẩm không được duyệt cho định dạng này."],
  [/Unsupported media scope/i, "Định dạng sản phẩm không được hỗ trợ."],
  [/Script changed/i, "Kịch bản vừa được viết lại. Hãy tải lại trang và đọc bản mới."],
  [/Agent is paused/i, "Agent đang tạm dừng. Bấm \"Bật lại\" trước khi cho chạy."],
  [/Task Scheduler unavailable/i, "Không điều khiển được lịch Windows trên máy chủ. Hãy thử lại sau."],
  [/not run by a server schedule/i, "Agent này không chạy bằng lịch trên máy chủ."],
  [/not found/i, "Không tìm thấy dữ liệu."],
  [/Failed to fetch|NetworkError/i, "Không kết nối được máy chủ. Hãy kiểm tra cửa sổ backend."],
];

const label = (map: Record<string, string>, fallback: string) => (code: string) => map[code] ?? fallback;

export const viStatus = label(STATUS, "Không rõ");
export const viRole = label(ROLE, "Không rõ vai trò");
export const viAgent = label(AGENT, "Trợ lý AI");
export const viAgentDuty = label(AGENT_DUTY, "");
export const viScope = label(SCOPE, "Định dạng khác");
export const viAction = label(ACTION, "Hoạt động khác");
export const viResource = label(RESOURCE, "Đối tượng");
export const viModel = (model: string) =>
  ({ "deterministic-local": "Mẫu có sẵn", pending: "Đang chờ" })[model] ?? model;

export function viError(err: unknown): string {
  const message = err instanceof Error ? err.message : "";
  return SCREEN_ERRORS.find(([pattern]) => pattern.test(message))?.[1] ?? "Có lỗi xảy ra. Vui lòng thử lại.";
}

/** Keep the useful parts of an audit detail: the version and the format. */
export function viAuditDetail(detail: string): string {
  const version = detail.match(/[0-9a-f]{8}-v\d+/)?.[0];
  const scope = Object.keys(SCOPE).find((code) => detail.includes(code));
  return [version && `phiên bản ${version}`, scope && SCOPE[scope]].filter(Boolean).join(" • ");
}
