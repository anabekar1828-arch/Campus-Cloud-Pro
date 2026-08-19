import { Routes, Route, Navigate, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "./hooks/useAuth";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Project from "./pages/Project";
import ResourceDetail from "./pages/ResourceDetail";
import NewResource from "./pages/NewResource";
import { useEffect } from "react";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { data, isLoading } = useAuth();
  const location = useLocation();
  if (isLoading) return <div className="p-8 text-muted-foreground">Loading…</div>;
  if (!data?.authenticated) return <Navigate to="/login" state={{ from: location }} replace />;
  return <>{children}</>;
}

export default function App() {
  const navigate = useNavigate();
  const { data } = useAuth();

  // If already authed and on /login, bounce to dashboard.
  useEffect(() => {
    if (data?.authenticated && window.location.pathname === "/login") {
      navigate("/", { replace: true });
    }
  }, [data, navigate]);

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <Dashboard />
          </RequireAuth>
        }
      />
      <Route
        path="/projects/:projectId"
        element={
          <RequireAuth>
            <Project />
          </RequireAuth>
        }
      />
      <Route
        path="/projects/:projectId/new"
        element={
          <RequireAuth>
            <NewResource />
          </RequireAuth>
        }
      />
      <Route
        path="/resources/:resourceId"
        element={
          <RequireAuth>
            <ResourceDetail />
          </RequireAuth>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
