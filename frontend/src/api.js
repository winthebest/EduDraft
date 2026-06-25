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

async function request(path, { method = "GET", body, auth = true } = {}) {
  const headers = body !== undefined ? { "Content-Type": "application/json" } : {};
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers,
    credentials: "include",
    body: body !== undefined ? JSON.stringify(body) : undefined,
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
  logout: () => request("/api/v1/auth/logout", { method: "POST", auth: false }),

  listTemplates: () => request("/api/v1/templates"),

  listProjects: () => request("/api/v1/projects"),
  createProject: (data) => request("/api/v1/projects", { method: "POST", body: data }),
  getProject: (id) => request(`/api/v1/projects/${id}`),
  updateProject: (id, data) => request(`/api/v1/projects/${id}`, { method: "PUT", body: data }),
  deleteProject: (id) => request(`/api/v1/projects/${id}`, { method: "DELETE" }),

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

  generate: (id) => request(`/api/v1/projects/${id}/generate`, { method: "POST" }),
  // Flow Bước 2: sinh CHỈ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình).
  generateSkeleton: (id) =>
    request(`/api/v1/projects/${id}/generate-skeleton`, { method: "POST" }),
  // Flow Bước 3: AI đề xuất loại học liệu theo từng hoạt động (chưa sinh nội dung).
  proposeMaterials: (id) =>
    request(`/api/v1/projects/${id}/propose-materials`, { method: "POST" }),
  // Flow Bước 4: lưu lựa chọn học liệu của GV (kèm stage tùy chọn để tiến bước).
  updateSelections: (id, payload) =>
    request(`/api/v1/projects/${id}/selections`, { method: "PUT", body: payload }),
  // Flow Bước 6: sinh nội dung các học liệu đã chọn (bản HS + bản GV).
  generateMaterials: (id) =>
    request(`/api/v1/projects/${id}/generate-materials`, { method: "POST" }),
  // Flow Bước 7: duyệt / bỏ duyệt 1 học liệu.
  approveMaterial: (id, materialId, approved) =>
    request(`/api/v1/projects/${id}/materials/${materialId}/approve`, {
      method: "PUT",
      body: { approved },
    }),
  // Flow Bước 7: sinh lại 1 học liệu (kèm yêu cầu sửa của GV).
  regenerateMaterial: (id, materialId, instruction) =>
    request(`/api/v1/projects/${id}/materials/${materialId}/regenerate`, {
      method: "POST",
      body: { instruction },
    }),
  // Flow Bước 7: GV sửa TAY nội dung 1 học liệu (bản HS + bản GV).
  updateMaterial: (id, materialId, views) =>
    request(`/api/v1/projects/${id}/materials/${materialId}`, {
      method: "PUT",
      body: views,
    }),
  // Flow Bước 8: đồng bộ học liệu đã duyệt vào giáo án (mục II + III + phụ lục).
  syncGiaoAn: (id) => request(`/api/v1/projects/${id}/sync`, { method: "POST" }),
  // Flow Bước 9: kiểm tra trước xuất (thời lượng + cảnh báo mạng).
  precheck: (id) => request(`/api/v1/projects/${id}/precheck`, { method: "POST" }),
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
