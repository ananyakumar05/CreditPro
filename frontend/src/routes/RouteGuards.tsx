import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";
import type { AuthSessionResponse, UserRole } from "@/types/api";

export function getDefaultRouteForSession(
  session: AuthSessionResponse,
): string {
  if (session.user.role === "ADMIN") {
    return "/admin";
  }
  if (session.onboarding.has_borrower_profile) {
    return "/dashboard";
  }
  if (!session.onboarding.has_active_core_consent) {
    return "/onboarding/consent";
  }
  return "/onboarding/segment";
}

function SessionLoadingScreen() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <div className="flex flex-col items-center gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-emerald-800 border-t-transparent" />
        <p className="text-sm font-medium text-slate-600">
          Verifying secure session...
        </p>
      </div>
    </div>
  );
}

export function PublicOnlyRoute() {
  const { session, isLoading } = useAuth();
  if (isLoading) {
    return <SessionLoadingScreen />;
  }
  if (session) {
    return <Navigate to={getDefaultRouteForSession(session)} replace />;
  }
  return <Outlet />;
}

export function ProtectedRoute({
  allowedRoles,
  requireCompletedOnboarding = false,
}: {
  allowedRoles?: UserRole[];
  requireCompletedOnboarding?: boolean;
}) {
  const { session, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <SessionLoadingScreen />;
  }

  if (!session) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(session.user.role)) {
    return <Navigate to={getDefaultRouteForSession(session)} replace />;
  }

  if (
    requireCompletedOnboarding &&
    session.user.role === "BORROWER" &&
    !session.onboarding.has_borrower_profile
  ) {
    return <Navigate to={getDefaultRouteForSession(session)} replace />;
  }

  return <Outlet />;
}

export function ProfileOnboardingGuard() {
  const { session, isLoading } = useAuth();
  if (isLoading) {
    return <SessionLoadingScreen />;
  }
  if (!session) {
    return <Navigate to="/login" replace />;
  }
  if (session.user.role !== "BORROWER") {
    return <Navigate to="/admin" replace />;
  }
  if (session.onboarding.has_borrower_profile) {
    return <Navigate to="/dashboard" replace />;
  }
  if (!session.onboarding.has_active_core_consent) {
    return <Navigate to="/onboarding/consent" replace />;
  }
  return <Outlet />;
}
