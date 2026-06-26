import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import Shell from "./components/Shell.jsx";
import { useAuth } from "./auth.jsx";
import Landing from "./pages/Landing.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import LessonForm from "./pages/LessonForm.jsx";
import Editor from "./pages/Editor.jsx";
import Settings from "./pages/Settings.jsx";
import Support from "./pages/Support.jsx";
import Feedback from "./pages/Feedback.jsx";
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
    </Shell>
  );
}

// Trang gốc "/" — khách xem landing; đã đăng nhập thì vào thẳng khu làm việc.
// admin -> Bảng điều hành; giáo viên -> dashboard giáo án (/app).
function Home() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Landing />;
  return <Navigate to={user.role === "admin" ? "/admin/dashboard" : "/app"} replace />;
}

// Guard chung cho mọi route /admin/* — chỉ admin mới vào; user thường đá về trang chủ.
// Gom 1 chỗ để trang admin mới thêm sau này không thể quên kiểm quyền (backend vẫn chặn song song).
function AdminLayout() {
  const { user } = useAuth();
  if (user && user.role !== "admin") return <Navigate to="/" replace />;
  return <Outlet />;
}

export default function App() {
  return (
    <Routes>
      {/* Public — landing + auth (no app chrome). "/" shows landing cho khách,
          redirect vào khu làm việc nếu đã đăng nhập. */}
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />

      {/* Everything else lives inside the sidebar + topbar shell. */}
      <Route element={<ProtectedLayout />}>
        <Route path="/app" element={<Dashboard />} />
        <Route path="/projects/new" element={<LessonForm />} />
        <Route path="/projects/:id" element={<Editor />} />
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
  );
}
