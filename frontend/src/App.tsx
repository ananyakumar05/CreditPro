import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "@/context/AuthContext";
import { AdminDashboardPage } from "@/features/admin/AdminDashboardPage";
import { ConsentCapturePage } from "@/features/auth/ConsentCapturePage";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { BorrowerDashboardPage } from "@/features/profile/BorrowerDashboardPage";
import { FarmerOnboardingPage } from "@/features/profile/FarmerOnboardingPage";
import { SegmentSelectionPage } from "@/features/profile/SegmentSelectionPage";
import { StartupOnboardingPage } from "@/features/profile/StartupOnboardingPage";
import {
  ProfileOnboardingGuard,
  ProtectedRoute,
  PublicOnlyRoute,
} from "@/routes/RouteGuards";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<PublicOnlyRoute />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={["BORROWER"]} />}>
            <Route
              path="/onboarding/consent"
              element={<ConsentCapturePage />}
            />
          </Route>

          <Route element={<ProfileOnboardingGuard />}>
            <Route
              path="/onboarding/segment"
              element={<SegmentSelectionPage />}
            />
            <Route
              path="/onboarding/farmer"
              element={<FarmerOnboardingPage />}
            />
            <Route
              path="/onboarding/startup"
              element={<StartupOnboardingPage />}
            />
          </Route>

          <Route
            element={
              <ProtectedRoute
                allowedRoles={["BORROWER"]}
                requireCompletedOnboarding
              />
            }
          >
            <Route path="/dashboard" element={<BorrowerDashboardPage />} />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={["ADMIN"]} />}>
            <Route path="/admin" element={<AdminDashboardPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
