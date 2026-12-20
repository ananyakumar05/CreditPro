import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "@/context/AuthContext";
import { AdminAssessmentPanel } from "@/components/assessment/AdminAssessmentPanel";
import { AssessmentPage } from "@/features/assessment/AssessmentPage";
import { ProfileEditPage } from "@/features/profile/ProfileEditPage";
import { AdminBorrowerDetailPage } from "@/features/admin/AdminBorrowerDetailPage";
import { AdminBorrowersPage } from "@/features/admin/AdminBorrowersPage";
import { AdminDashboardPage } from "@/features/admin/AdminDashboardPage";
import { AdminEvidenceReviewPage } from "@/features/admin/AdminEvidenceReviewPage";
import { AdminReviewQueuePage } from "@/features/admin/AdminReviewQueuePage";
import { ConsentCapturePage } from "@/features/auth/ConsentCapturePage";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { EvidenceDetailPage } from "@/features/evidence/EvidenceDetailPage";
import { EvidenceFormPage } from "@/features/evidence/EvidenceFormPage";
import { EvidenceListPage } from "@/features/evidence/EvidenceListPage";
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
            <Route path="/evidence" element={<EvidenceListPage />} />
            <Route path="/assessment" element={<AssessmentPage />} />
            <Route path="/profile" element={<ProfileEditPage />} />
            <Route path="/evidence/new" element={<EvidenceFormPage />} />
            <Route path="/evidence/:id" element={<EvidenceDetailPage />} />
            <Route path="/evidence/:id/edit" element={<EvidenceFormPage />} />
            <Route path="/evidence/:id/resubmit" element={<EvidenceFormPage mode="resubmit" />} />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={["ADMIN"]} />}>
            <Route path="/admin" element={<AdminDashboardPage />} />
            <Route path="/admin/reviews" element={<AdminReviewQueuePage />} />
            <Route path="/admin/borrowers" element={<AdminBorrowersPage />} />
            <Route
              path="/admin/borrowers/:profileId"
              element={
                <AdminBorrowerDetailPage
                  assessmentPanel={(profileId) => <AdminAssessmentPanel profileId={profileId} />}
                />
              }
            />
            <Route path="/admin/evidence/:id" element={<AdminEvidenceReviewPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
