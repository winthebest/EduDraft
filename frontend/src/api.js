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

async function request(path, { method = "GET", body, auth = true, signal } = {}) {
  const headers = body !== undefined ? { "Content-Type": "application/json" } : {};
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers,
    credentials: "include",
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!res.ok) {
    // 401 trên request đã đăng nhập -> phiên hỏng, dọn dẹp + chuyển về login.
    if (res.status === 401 && auth) handleUnauthorized();
    let detail = `${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  if (res.status === 204) return null;
  return res.json();
}

// One-shot streaming (SSE) qua fetch + ReadableStream (POST + cookie auth, không dùng
// EventSource vì nó chỉ GET/không gửi header). Gọi onStage cho mỗi sự kiện tiến trình,
// trả payload 'done'. Có IDLE TIMEOUT: không nhận byte nào trong idleMs -> coi như đứt kết
// nối và báo lỗi (chứ không treo vô hạn); mỗi lần có dữ liệu thì reset đồng hồ.
const SSE_IDLE_MS = 180000; // 3 phút không có tín hiệu -> bỏ (1 LLM call timeout server = 120s)

async function streamGenerate(id, { signal, onStage } = {}) {
  const ctrl = new AbortController();
  const onExtAbort = () => ctrl.abort();
  signal?.addEventListener("abort", onExtAbort);
  let timedOut = false;
  let idleTimer;
  const resetIdle = () => {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      timedOut = true;
      ctrl.abort();
    }, SSE_IDLE_MS);
  };

  try {
    resetIdle();
    const res = await fetch(`${BASE}/api/v1/projects/${id}/generate/stream`, {
      method: "POST",
      headers: { Accept: "text/event-stream" },
      credentials: "include",
      signal: ctrl.signal,
    });
    if (!res.ok) {
      if (res.status === 401) handleUnauthorized();
      let detail = `${res.status}`;
      try {
        const data = await res.json();
        detail = data.detail || detail;
      } catch {
        /* ignore */
      }
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    let result = null;
    let errDetail = null;

    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      resetIdle();
      buf += decoder.decode(value, { stream: true });
      let sep;
      // Sự kiện SSE ngăn nhau bằng dòng trống (\n\n).
      while ((sep = buf.indexOf("\n\n")) >= 0) {
        const block = buf.slice(0, sep);
        buf = buf.slice(sep + 2);
        let event = "message";
        let dataRaw = "";
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) dataRaw += line.slice(5).trim();
        }
        if (!dataRaw) continue;
        let data;
        try {
          data = JSON.parse(dataRaw);
        } catch {
          continue;
        }
        if (event === "stage") onStage?.(data);
        else if (event === "done") result = data;
        else if (event === "error") errDetail = data?.detail || "Sinh giáo án thất bại.";
      }
    }

    if (errDetail) throw new Error(errDetail);
    if (!result) throw new Error("Mất kết nối khi đang sinh giáo án. Vui lòng thử lại.");
    return result;
  } catch (e) {
    if (timedOut) throw new Error("Quá thời gian chờ phản hồi. Vui lòng thử lại.");
    throw e;
  } finally {
    clearTimeout(idleTimer);
    signal?.removeEventListener("abort", onExtAbort);
  }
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
  changePassword: (currentPassword, newPassword) =>
    request("/api/v1/auth/change-password", {
      method: "POST",
      body: { current_password: currentPassword, new_password: newPassword },
    }),

  // Quản trị (chỉ admin): liệt kê / đổi vai trò + khóa-mở / xóa user.
  listUsers: (q = "") =>
    request(`/api/v1/admin/users${q ? `?q=${encodeURIComponent(q)}` : ""}`),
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
  async extractPdf(file) {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${BASE}/api/v1/documents/extract-pdf`, {
      method: "POST",
      credentials: "include",
      body: form,
    });
    if (!res.ok) {
      if (res.status === 401) handleUnauthorized();
      let detail = `${res.status}`;
      try {
        detail = (await res.json()).detail || detail;
      } catch {
        /* ignore */
      }
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return res.json();
  },

  generate: (id, signal) => request(`/api/v1/projects/${id}/generate`, { method: "POST", signal }),
  // One-shot có tiến trình THẬT (SSE). opts = { signal, onStage }. Trả payload 'done'.
  generateStream: (id, opts) => streamGenerate(id, opts),
  // Flow Bước 2: sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).
  generateSkeleton: (id, signal) =>
    request(`/api/v1/projects/${id}/generate-skeleton`, { method: "POST", signal }),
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
};

// Tải file qua cookie auth: fetch blob rồi trigger download trên trình duyệt.
async function downloadFile(path, filename) {
  const res = await fetch(`${BASE}${path}`, { credentials: "include" });
  if (res.status === 401) {
    handleUnauthorized();
    throw new Error("Phiên đăng nhập đã hết hạn");
  }
  if (!res.ok) throw new Error("Tải file thất bại");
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
