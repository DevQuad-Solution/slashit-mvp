import React from "react";
import { BrowserRouter, HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AppShell } from "./components/layout/AppShell";
import { LoginPage } from "./pages/auth/LoginPage";
import { RegisterPage } from "./pages/auth/RegisterPage";
import { ForgotPasswordPage } from "./pages/auth/ForgotPasswordPage";
import { StudentDashboard } from "./pages/student/StudentDashboard";
import { OffersPage } from "./pages/student/OffersPage";
import { OrdersPage } from "./pages/student/OrdersPage";
import { NotificationsPage } from "./pages/student/NotificationsPage";
import { AdminOverviewPage } from "./pages/admin/AdminOverviewPage";
import { AdminCyclesPage } from "./pages/admin/AdminCyclesPage";
import { AdminOrdersPage } from "./pages/admin/AdminOrdersPage";
import { AdminSetupPage } from "./pages/admin/AdminSetupPage";
import { AttendantDashboard } from "./pages/attendant/AttendantDashboard";
import type { UserRole } from "./types";

const AppRouter = import.meta.env.DEV ? HashRouter : BrowserRouter;

function ProtectedRoute({
  children,
  roles,
}: {
  children: React.ReactNode;
  roles: UserRole[];
}) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-sm text-slate-500">
        Loading SlashIt…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) {
    if (user.role === "ADMIN") return <Navigate to="/admin" replace />;
    if (user.role === "ATTENDANT") return <Navigate to="/attendant" replace />;
    return <Navigate to="/dashboard" replace />;
  }
  return <AppShell>{children}</AppShell>;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-sm text-slate-500">
        Loading SlashIt…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "ADMIN") return <Navigate to="/admin" replace />;
  if (user.role === "ATTENDANT") return <Navigate to="/attendant" replace />;
  return <Navigate to="/dashboard" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <AppRouter>
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />

          {/* Student Routes */}
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute roles={["STUDENT"]}>
                <StudentDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/offers"
            element={
              <ProtectedRoute roles={["STUDENT"]}>
                <OffersPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/orders"
            element={
              <ProtectedRoute roles={["STUDENT"]}>
                <OrdersPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/notifications"
            element={
              <ProtectedRoute roles={["STUDENT", "ADMIN", "ATTENDANT"]}>
                <NotificationsPage />
              </ProtectedRoute>
            }
          />

          {/* Admin Routes */}
          <Route
            path="/admin"
            element={
              <ProtectedRoute roles={["ADMIN"]}>
                <AdminOverviewPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/cycles"
            element={
              <ProtectedRoute roles={["ADMIN"]}>
                <AdminCyclesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/orders"
            element={
              <ProtectedRoute roles={["ADMIN"]}>
                <AdminOrdersPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/setup"
            element={
              <ProtectedRoute roles={["ADMIN"]}>
                <AdminSetupPage />
              </ProtectedRoute>
            }
          />

          {/* Attendant Routes */}
          <Route
            path="/attendant"
            element={
              <ProtectedRoute roles={["ATTENDANT", "ADMIN"]}>
                <AttendantDashboard />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppRouter>
    </AuthProvider>
  );
}
