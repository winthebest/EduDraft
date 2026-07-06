import { useState } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import Shell from "./components/Shell.jsx";
import { GenerationProvider, GenerationPill } from "./generation.jsx";
import { OcrDraftProvider, OcrPill } from "./ocrDraft.jsx";
import { useAuth, isAnyAdmin } from "./auth.jsx";
import Landing from "./pages/Landing.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import LessonForm from "./pages/LessonForm.jsx";
import Editor from "./pages/Editor.jsx";
import SlideStudio from "./pages/SlideStudio.jsx";
import Settings from "./pages/Settings.jsx";
import Support from "./pages/Support.jsx";
import Feedback from "./pages/Feedback.jsx";
import MyMessages from "./pages/MyMessages.jsx";
import Groups from "./pages/Groups.jsx";
import GroupDetail from "./pages/GroupDetail.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";
import AdminUsers from "./pages/AdminUsers.jsx";
import AdminLessons from "./pages/AdminLessons.jsx";
import AdminAiUsage from "./pages/AdminAiUsage.jsx";
import AdminAiCosts from "./pages/AdminAiCosts.jsx";
import AdminAiErrors from "./pages/AdminAiErrors.jsx";
import AdminUserDetail from "./pages/AdminUserDetail.jsx";
import AdminAuditLogs from "./pages/AdminAuditLogs.jsx";
import AdminMessages from "./pages/AdminMessages.jsx";
import AdminResources from "./pages/AdminResources.jsx";
import AdminSettings from "./pages/AdminSettings.jsx";

function ProtectedLayout() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return (
    <Shell>
      <Outlet />
      <GenerationPill />
      <OcrPill />
    </Shell>
  );
}

// Trang gốc "/" — LUÔN hiện Landing (kể cả khi đã đăng nhập). Landing tự đổi CTA
// thành "Vào ứng dụng" cho người đã đăng nhập (admin -> bảng điều hành).
function Home() {
  return <Landing />;
}

// Banner báo cho tài khoản quyền-xem biết mình không thao tác được (hiện trên mọi trang admin).
function ViewerNotice() {
  const [show, setShow] = useState(true);
  if (!show) return null;
  return (
    <div className="viewer-banner" role="status">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <circle cx="12" cy="12" r="9" />
        <path d="M12 11v5" />
        <path d="M12 8h.01" />
      </svg>
      <span>
        Bạn đang ở <strong>chế độ chỉ xem</strong>. Có thể xem toàn bộ dữ liệu quản trị nhưng
        không thực hiện được các thao tác (chỉnh sửa, khóa/xóa, đặt hạn mức, trả lời tin nhắn…).
      </span>
      <button type="button" className="viewer-banner-close" onClick={() => setShow(false)} aria-label="Đóng thông báo">
        ✕
      </button>
    </div>
  );
}

// Guard chung cho mọi route /admin/* — admin toàn quyền & admin chỉ-xem đều vào được;
// user thường đá về trang chủ. Backend vẫn chặn song song (tài khoản chỉ-xem không gọi được route ghi).
function AdminLayout() {
  const { user } = useAuth();
  if (user && !isAnyAdmin(user)) return <Navigate to="/" replace />;
  return (
    <>
      {user?.role === "admin_viewer" && <ViewerNotice />}
      <Outlet />
    </>
  );
}

export default function App() {
  return (
    <GenerationProvider>
    <OcrDraftProvider>
    <Routes>
      {/* Public — landing + auth (no app chrome). "/" shows landing cho khách,
          redirect vào khu làm việc nếu đã đăng nhập. */}
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />

      {/* Everything else lives inside the sidebar + topbar shell. */}
      <Route element={<ProtectedLayout />}>
        <Route path="/app" element={<Dashboard />} />
        <Route path="/app/groups" element={<Groups />} />
        <Route path="/app/groups/:id" element={<GroupDetail />} />
        <Route path="/my-messages" element={<MyMessages />} />
        <Route path="/projects/new" element={<LessonForm />} />
        <Route path="/projects/:id" element={<Editor />} />
        <Route path="/projects/:id/slides" element={<SlideStudio />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/support" element={<Support />} />
        <Route path="/feedback" element={<Feedback />} />

        {/* Admin — Phương án 2 (bọc trong AdminLayout: chỉ admin) */}
        <Route element={<AdminLayout />}>
          <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="/admin/dashboard" element={<AdminDashboard />} />
          <Route path="/admin/users" element={<AdminUsers />} />
          <Route path="/admin/users/:userId" element={<AdminUserDetail />} />
          <Route path="/admin/lessons" element={<AdminLessons />} />
          <Route path="/admin/resources" element={<AdminResources />} />
          <Route path="/admin/messages" element={<AdminMessages />} />
          <Route path="/admin/ai/usage" element={<AdminAiUsage />} />
          <Route path="/admin/ai/costs" element={<AdminAiCosts />} />
          <Route path="/admin/ai/errors" element={<AdminAiErrors />} />
          <Route path="/admin/audit-logs" element={<AdminAuditLogs />} />
          <Route path="/admin/settings" element={<AdminSettings />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </OcrDraftProvider>
    </GenerationProvider>
  );
}
