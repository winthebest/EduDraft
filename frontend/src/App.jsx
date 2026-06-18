import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import Shell from "./components/Shell.jsx";
import { useAuth } from "./auth.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import LessonForm from "./pages/LessonForm.jsx";
import Editor from "./pages/Editor.jsx";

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

export default function App() {
  return (
    <Routes>
      {/* Login is a full-bleed page with its own branding and footer — no app chrome. */}
      <Route path="/login" element={<Login />} />

      {/* Everything else lives inside the sidebar + topbar shell. */}
      <Route element={<ProtectedLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/projects/new" element={<LessonForm />} />
        <Route path="/projects/:id" element={<Editor />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
