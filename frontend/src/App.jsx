import React, { Suspense, lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext.jsx";
import AppLayout from "./layouts/AppLayout.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import ForgotPasswordPage from "./pages/ForgotPasswordPage.jsx";
import ResetPasswordPage from "./pages/ResetPasswordPage.jsx";
import WorkspacesPage from "./pages/WorkspacesPage.jsx";
import WorkspaceDatasetsPage from "./pages/WorkspaceDatasetsPage.jsx";

// Lazy-load heavy routes (DatasetDetailPage bundles Plotly.js) for fast initial load
const DatasetDetailPage = lazy(() => import("./pages/DatasetDetailPage.jsx"));
const AdminPage = lazy(() => import("./pages/AdminPage.jsx"));

function PageLoader() {
  return (
    <div className="py-16 text-center text-sm text-muted">
      Loading workspace module...
    </div>
  );
}

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-paper text-sm text-muted">
        Loading session...
      </div>
    );
  }
  return user ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/workspaces" element={<WorkspacesPage />} />
        <Route path="/workspaces/:workspaceId" element={<WorkspaceDatasetsPage />} />
        <Route
          path="/datasets/:datasetId"
          element={
            <Suspense fallback={<PageLoader />}>
              <DatasetDetailPage />
            </Suspense>
          }
        />
        <Route
          path="/admin"
          element={
            <Suspense fallback={<PageLoader />}>
              <AdminPage />
            </Suspense>
          }
        />
        <Route path="/" element={<Navigate to="/workspaces" replace />} />
      </Route>
      <Route path="*" element={<Navigate to="/workspaces" replace />} />
    </Routes>
  );
}
