// Client REST tới backend FastAPI (12 endpoint mục 9).
// Dev: Vite proxy /api -> :8000. Prod: đặt VITE_API_URL.
const BASE = import.meta.env.VITE_API_URL || "";

// Token hết hạn / không hợp lệ: xóa dữ liệu auth cũ và đưa về trang đăng nhập.
function handleUnauthorized() {
  localStorage.removeItem("edudraft_token");
  localStorage.removeItem("edudraft_user");
  if (!window.location.pathname.startsWith("/login")) {
    window.location.assign("/login");
  }
}

// --- Thông báo lỗi thân thiện thay cho số status trần / "Failed to fetch" ---------
// Lỗi hạ tầng (5xx / mất mạng) không có detail -> dùng map dưới. Lỗi nghiệp vụ 4xx
// backend đã trả detail tiếng Việt -> ưu tiên detail đó.
const STATUS_MSG = {
  400: "Yêu cầu không hợp lệ. Vui lòng kiểm tra lại thông tin.",
  401: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  403: "Bạn không có quyền thực hiện thao tác này.",
  404: "Không tìm thấy nội dung — có thể đã bị xóa hoặc bạn không có quyền xem.",
  409: "Nội dung này đã tồn tại hoặc đang được xử lý. Vui lòng kiểm tra lại.",
  422: "Dữ liệu chưa hợp lệ. Vui lòng kiểm tra lại các trường đã nhập.",
  429: "Bạn thao tác hơi nhanh hoặc đã dùng hết lượt. Vui lòng thử lại sau ít phút.",
  500: "Có lỗi bất ngờ ở máy chủ. Vui lòng thử lại — nếu vẫn lỗi, báo cho nhóm hỗ trợ.",
  502: "Máy chủ đang quá tải hoặc vừa khởi động lại. Vui lòng đợi khoảng 30 giây rồi thử lại.",
  503: "Hệ thống đang khởi động. Vui lòng đợi khoảng 30 giây rồi thử lại.",
  504: "Yêu cầu mất nhiều thời gian hơn dự kiến. Bài có thể vẫn đang được sinh — thử tải lại sau ít phút.",
};
const NETWORK_MSG = "Không có kết nối tới máy chủ. Kiểm tra Internet rồi thử lại.";
// Detail kỹ thuật/tiếng Anh mặc định của FastAPI -> bỏ qua, dùng thông báo tiếng Việt theo status.
const GENERIC_DETAILS = new Set([
  "Not authenticated",
  "Could not validate credentials",
  "Not Found",
  "Internal Server Error",
  "Method Not Allowed",
  "Unprocessable Entity",
]);

function friendlyError(status, detail) {
  const d = typeof detail === "string" ? detail.trim() : "";
  // detail rỗng, chỉ là số status, hoặc là câu kỹ thuật mặc định -> dùng map theo status.
  if (d && d !== String(status) && !GENERIC_DETAILS.has(d)) return d;
  return STATUS_MSG[status] || `Đã có lỗi xảy ra (mã ${status}). Vui lòng thử lại.`;
}

// fetch bọc bắt lỗi mạng: đổi "Failed to fetch" -> thông báo mất kết nối (giữ nguyên AbortError).
async function safeFetch(url, opts) {
  try {
    return await fetch(url, opts);
  } catch (err) {
    if (err && err.name === "AbortError") throw err; // huỷ chủ động -> caller tự xử lý
    const e = new Error(NETWORK_MSG);
    e.status = 0;
    throw e;
  }
}

// Response !ok -> ném Error thân thiện, kèm .status để UI phân loại (toast 5xx vs trang 404...).
async function throwHttpError(res) {
  let detail = "";
  try {
    detail = (await res.json()).detail; // 422 trả mảng -> friendlyError bỏ qua, dùng map
  } catch {
    /* body không phải JSON (vd 502/503 trả HTML) */
  }
  const err = new Error(friendlyError(res.status, detail));
  err.status = res.status;
  throw err;
}

async function request(
  path,
  { method = "GET", body, auth = true, signal, keepSessionOn401 = false } = {}
) {
  const headers = body !== undefined ? { "Content-Type": "application/json" } : {};
  const res = await safeFetch(`${BASE}${path}`, {
    method,
    headers,
    credentials: "include",
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!res.ok) {
    // 401 trên request đã đăng nhập -> phiên hỏng, dọn dẹp + chuyển về login.
    // Trừ khi endpoint tự dùng 401 làm lỗi nghiệp vụ (vd: sai mật khẩu hiện tại
    // khi đổi mật khẩu) -> giữ phiên, để caller hiển thị lỗi tại chỗ.
    if (res.status === 401 && auth && !keepSessionOn401) handleUnauthorized();
    await throwHttpError(res);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  register: (email, password, displayName) =>
    request("/api/v1/auth/register", {
      method: "POST",
      body: { email, password, display_name: displayName },
      auth: false,
    }),
  login: (email, password) =>
    request("/api/v1/auth/login", { method: "POST", body: { email, password }, auth: false }),
  me: () => request("/api/v1/auth/me", { auth: false }),
  updateProfile: (displayName) =>
    request("/api/v1/auth/me", { method: "PATCH", body: { display_name: displayName } }),
  logout: () => request("/api/v1/auth/logout", { method: "POST", auth: false }),
  googleLogin: (credential) =>
    request("/api/v1/auth/google", { method: "POST", body: { credential }, auth: false }),
  // Nút "dùng thử nhanh": backend tạo acc demo mới (user | admin phụ chỉ xem) + set cookie.
  demoLogin: (kind) =>
    request("/api/v1/auth/demo", { method: "POST", body: { kind }, auth: false }),
  changePassword: (currentPassword, newPassword) =>
    request("/api/v1/auth/change-password", {
      method: "POST",
      body: { current_password: currentPassword, new_password: newPassword },
      // 401 ở đây nghĩa là "sai mật khẩu hiện tại", KHÔNG phải phiên hết hạn ->
      // giữ phiên, hiển thị lỗi inline trong form thay vì đá ra /login.
      keepSessionOn401: true,
    }),
  // Quên mật khẩu (chưa đăng nhập): tự đặt lại mật khẩu ngay (không xác minh).
  resetPassword: (email, newPassword) =>
    request("/api/v1/auth/forgot-password", {
      method: "POST",
      body: { email, new_password: newPassword },
      auth: false,
    }),

  // Quản trị (chỉ admin): liệt kê (lọc + phân trang phía server) / đổi vai trò / khóa-mở / xóa.
  // Trả { total, page, page_size, items }. Lọc theo cột rẻ: q, role, active (is_active).
  listUsers: ({ q = "", role = "", active = null, page = 1, pageSize = 25 } = {}) => {
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (role) p.set("role", role);
    if (active !== null) p.set("active", String(active));
    p.set("page", String(page));
    p.set("page_size", String(pageSize));
    return request(`/api/v1/admin/users?${p.toString()}`);
  },
  updateUser: (id, data) =>
    request(`/api/v1/admin/users/${id}`, { method: "PATCH", body: data }),
  deleteUser: (id) => request(`/api/v1/admin/users/${id}`, { method: "DELETE" }),
  metricsOverview: () => request("/api/v1/admin/metrics/overview"),
  adminContent: () => request("/api/v1/admin/content"),
  adminLessons: (q = "") =>
    request(`/api/v1/admin/lessons${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  adminUsageEvents: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ""),
    ).toString();
    return request(`/api/v1/admin/ai/usage/events${qs ? `?${qs}` : ""}`);
  },
  adminAiErrors: () => request("/api/v1/admin/ai/errors"),
  adminAiCosts: () => request("/api/v1/admin/ai/costs"),
  adminDashboard: (range = "7d") =>
    request(`/api/v1/admin/metrics/dashboard?range=${range}`),
  adminTimeseries: (range = "7d") =>
    request(`/api/v1/admin/metrics/timeseries?range=${range}`),
  adminUserDetail: (id) => request(`/api/v1/admin/users/${id}`),
  // Quota (GĐ5): xem tình trạng + đặt hạn mức riêng cho user.
  adminUserQuota: (id) => request(`/api/v1/admin/users/${id}/quota`),
  updateUserQuota: (id, data) =>
    request(`/api/v1/admin/users/${id}/quota`, { method: "PATCH", body: data }),
  adminResources: (q = "") =>
    request(`/api/v1/admin/resources${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  adminSettings: () => request("/api/v1/admin/settings"),
  adminAuditLogs: (page = 1, pageSize = 50) =>
    request(`/api/v1/admin/audit-logs?page=${page}&page_size=${pageSize}`),

  // Hỗ trợ & Góp ý: người dùng gửi -> admin xem.
  submitSupport: (data) => request("/api/v1/support", { method: "POST", body: data }),
  submitFeedback: (data) => request("/api/v1/feedback", { method: "POST", body: data }),
  adminMessages: (kind = "", page = 1, pageSize = 50, archived = false) => {
    const qs = new URLSearchParams({ page, page_size: pageSize });
    if (kind) qs.set("kind", kind);
    if (archived) qs.set("archived", "true");
    return request(`/api/v1/admin/messages?${qs.toString()}`);
  },
  adminMarkMessage: (id, status) =>
    request(`/api/v1/admin/messages/${id}`, { method: "PATCH", body: { status } }),
  adminReplyMessage: (id, reply) =>
    request(`/api/v1/admin/messages/${id}/reply`, { method: "POST", body: { reply } }),
  adminDeleteMessage: (id) =>
    request(`/api/v1/admin/messages/${id}`, { method: "DELETE" }),

  // Lịch sử Hỗ trợ/Góp ý của user + phản hồi admin.
  myMessages: () => request("/api/v1/my-messages"),
  // Thông báo của user: phản hồi admin gửi về (chuông).
  notifications: () => request("/api/v1/notifications"),
  markNotificationsRead: () =>
    request("/api/v1/notifications/read", { method: "POST" }),

  listTemplates: () => request("/api/v1/templates"),

  listProjects: () => request("/api/v1/projects"),
  createProject: (data) => request("/api/v1/projects", { method: "POST", body: data }),
  getProject: (id) => request(`/api/v1/projects/${id}`),
  updateProject: (id, data) => request(`/api/v1/projects/${id}`, { method: "PUT", body: data }),
  deleteProject: (id) => request(`/api/v1/projects/${id}`, { method: "DELETE" }),

  // Tổ chuyên môn: nhóm GV chia sẻ giáo án nội bộ (vào bằng mã mời).
  listGroups: () => request("/api/v1/groups"),
  createGroup: (data) => request("/api/v1/groups", { method: "POST", body: data }),
  joinGroup: (inviteCode) =>
    request("/api/v1/groups/join", { method: "POST", body: { invite_code: inviteCode } }),
  groupDetail: (id) => request(`/api/v1/groups/${id}`),
  regenerateGroupCode: (id) =>
    request(`/api/v1/groups/${id}/regenerate-code`, { method: "POST" }),
  updateGroupMemberRole: (id, uid, role) =>
    request(`/api/v1/groups/${id}/members/${uid}`, { method: "PATCH", body: { role } }),
  // Tổ trưởng duyệt yêu cầu tham gia (pending -> thành viên chính thức).
  approveGroupMember: (id, uid) =>
    request(`/api/v1/groups/${id}/members/${uid}/approve`, { method: "POST" }),
  removeGroupMember: (id, uid) =>
    request(`/api/v1/groups/${id}/members/${uid}`, { method: "DELETE" }),
  shareLessonToGroup: (id, projectId, note = "") =>
    request(`/api/v1/groups/${id}/lessons`, {
      method: "POST",
      body: { project_id: projectId, note },
    }),
  unshareLessonFromGroup: (id, projectId) =>
    request(`/api/v1/groups/${id}/lessons/${projectId}`, { method: "DELETE" }),
  approveGroupLesson: (id, projectId) =>
    request(`/api/v1/groups/${id}/lessons/${projectId}/approve`, { method: "POST" }),
  pinGroupLesson: (id, projectId) =>
    request(`/api/v1/groups/${id}/lessons/${projectId}/pin`, { method: "POST" }),
  groupMessages: (id, { afterId = 0, projectId = null } = {}) => {
    const qs = new URLSearchParams();
    if (afterId) qs.set("after_id", afterId);
    if (projectId != null) qs.set("project_id", projectId);
    const s = qs.toString();
    return request(`/api/v1/groups/${id}/messages${s ? `?${s}` : ""}`);
  },
  postGroupMessage: (id, content, projectId = null) =>
    request(`/api/v1/groups/${id}/messages`, {
      method: "POST",
      body: { content, project_id: projectId },
    }),
  // Nhân bản giáo án (bài mình / bài được chia sẻ / bài trong tổ) thành bản của mình.
  duplicateProject: (id) => request(`/api/v1/projects/${id}/duplicate`, { method: "POST" }),

  // Chia sẻ giáo án
  sharedWithMe: () => request("/api/v1/projects/shared-with-me"),
  listShares: (id) => request(`/api/v1/projects/${id}/shares`),
  shareProject: (id, email, role = "viewer") =>
    request(`/api/v1/projects/${id}/shares`, { method: "POST", body: { email, role } }),
  removeShare: (id, shareId) =>
    request(`/api/v1/projects/${id}/shares/${shareId}`, { method: "DELETE" }),

  addDocument: (id, doc) =>
    request(`/api/v1/projects/${id}/documents`, { method: "POST", body: doc }),

  // FR-02: upload PDF nguồn -> backend trích text (chưa lưu, giáo viên rà rồi mới lưu).
  async extractPdf(file, signal) {
    const form = new FormData();
    form.append("file", file);
    const res = await safeFetch(`${BASE}/api/v1/documents/extract-pdf`, {
      method: "POST",
      credentials: "include",
      body: form,
      signal,
    });
    if (!res.ok) {
      if (res.status === 401) handleUnauthorized();
      await throwHttpError(res);
    }
    return res.json();
  },

  // Flow Bước 2: sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).
  generateSkeleton: (id, signal) =>
    request(`/api/v1/projects/${id}/generate-skeleton`, { method: "POST", signal }),
  // Nấc 2 streaming: đợt 1 sinh khung nhẹ (hiện ngay), đợt 2 điền b/c cho các hoạt động.
  skeletonOutline: (id, signal) =>
    request(`/api/v1/projects/${id}/skeleton/outline`, { method: "POST", signal }),
  skeletonDetails: (id, signal) =>
    request(`/api/v1/projects/${id}/skeleton/details`, { method: "POST", signal }),
  // Flow Bước 3: AI đề xuất loại học liệu theo từng hoạt động (chưa sinh nội dung).
  proposeMaterials: (id, signal) =>
    request(`/api/v1/projects/${id}/propose-materials`, { method: "POST", signal }),
  // Gác cổng khung (LLM): kiểm nội dung lạc đề/vô nghĩa/thô tục trước khi duyệt. Trả {ok, issues}.
  reviewSkeleton: (id, signal) =>
    request(`/api/v1/projects/${id}/review-skeleton`, { method: "POST", signal }),
  // Flow Bước 4: lưu lựa chọn học liệu của GV (kèm stage tùy chọn để tiến bước).
  updateSelections: (id, payload) =>
    request(`/api/v1/projects/${id}/selections`, { method: "PUT", body: payload }),
  // Flow Bước 6: sinh nội dung các học liệu đã chọn (bản HS + bản GV).
  generateMaterials: (id, signal) =>
    request(`/api/v1/projects/${id}/generate-materials`, { method: "POST", signal }),
  // Streaming học liệu: sinh 1 học liệu (FE gọi tuần tự -> mỗi card hiện dần).
  generateMaterial: (id, body, signal) =>
    request(`/api/v1/projects/${id}/generate-material`, { method: "POST", body, signal }),
  // Flow Bước 7: duyệt / bỏ duyệt 1 học liệu.
  approveMaterial: (id, materialId, approved) =>
    request(`/api/v1/projects/${id}/materials/${materialId}/approve`, {
      method: "PUT",
      body: { approved },
    }),
  // Flow Bước 7: GV sửa TAY nội dung 1 học liệu (bản HS + bản GV).
  updateMaterial: (id, materialId, views) =>
    request(`/api/v1/projects/${id}/materials/${materialId}`, {
      method: "PUT",
      body: views,
    }),
  // Flow Bước 8: đồng bộ học liệu đã duyệt vào giáo án (mục II + III + phụ lục).
  syncGiaoAn: (id, signal) => request(`/api/v1/projects/${id}/sync`, { method: "POST", signal }),
  // Bước Kiểm tra: chấm chất lượng (rule checks chặn + LLM judge tư vấn).
  evaluate: (id) => request(`/api/v1/projects/${id}/evaluate`, { method: "POST" }),
  // "Cần rà soát": GV đánh dấu 1 flag = đã kiểm / bỏ qua / hoàn tác (giữ trạng thái + gom nhãn).
  flagFeedback: (id, flagId, status) =>
    request(`/api/v1/projects/${id}/flag-feedback`, {
      method: "POST",
      body: { flag_id: flagId, status },
    }),
  // FR-10: sinh lại đúng 1 cột của draft, giữ nguyên các cột khác.
  regenerateField: (id, payload) =>
    request(`/api/v1/projects/${id}/regenerate-field`, { method: "POST", body: payload }),
  // Sinh phiếu học tập cho 1 hoạt động (từ editor).
  generatePhieu: (id, payload) =>
    request(`/api/v1/projects/${id}/generate-phieu`, { method: "POST", body: payload }),
  // Sinh phân cấp 3 mức bài tập cho hoạt động Luyện tập (từ editor).
  generatePhanCap: (id, payload) =>
    request(`/api/v1/projects/${id}/generate-phan-cap`, { method: "POST", body: payload }),
  getDraft: (id) => request(`/api/v1/projects/${id}/draft`),
  updateDraft: (id, payload) =>
    request(`/api/v1/projects/${id}/draft`, { method: "PUT", body: payload }),
  recomputeChecklist: (id) =>
    request(`/api/v1/projects/${id}/checklist`, { method: "POST" }),

  // Tool Tạo slide bằng AI: sinh slide plan + input dán-được (Markdown/prompt) cho AI tạo slide.
  // force=false -> tái dùng plan đã lưu (mở lại tức thì); force=true -> "Tạo lại" bằng LLM.
  generateSlidePlan: (id, force = false) =>
    request(`/api/v1/projects/${id}/slide-plan${force ? "?force=true" : ""}`, { method: "POST" }),

  // Export cần cookie auth nên tải dạng blob rồi trigger download.
  exportDocx: (id) => downloadFile(`/api/v1/projects/${id}/export.docx`, `giao_an_${id}.docx`),
  // Flow Bước 10: tải trọn bộ ZIP (giáo án + phiếu HS + đáp án GV).
  exportBundle: (id) =>
    downloadFile(`/api/v1/projects/${id}/export-bundle.zip`, `giao_an_${id}_bo.zip`),
  // Xuất PDF in ở trình duyệt (window.print) nên gọi endpoint này để đánh dấu đã xuất.
  markExported: (id) =>
    request(`/api/v1/projects/${id}/mark-exported`, { method: "POST" }),
};

// Tải file qua cookie auth: fetch blob rồi trigger download trên trình duyệt.
async function downloadFile(path, filename) {
  const res = await safeFetch(`${BASE}${path}`, { credentials: "include" });
  if (res.status === 401) handleUnauthorized();
  if (!res.ok) await throwHttpError(res);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
