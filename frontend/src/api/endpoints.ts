import { apiRequest } from "@/api/client";
import type {
  AdminOverviewResponse,
  AuthSessionResponse,
  BorrowerProfileResponse,
  ConsentPolicyItem,
  ConsentRecordResponse,
  ConsentType,
  FarmerOnboardingPayload,
  StartupOnboardingPayload,
  UserPublic,
} from "@/types/api";

export const authApi = {
  register: (payload: { full_name: string; email: string; password: string }) =>
    apiRequest<AuthSessionResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    apiRequest<AuthSessionResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  logout: () =>
    apiRequest<{ detail: string }>("/api/v1/auth/logout", {
      method: "POST",
    }),

  me: () => apiRequest<AuthSessionResponse>("/api/v1/auth/me"),
};

export const consentApi = {
  getPolicies: () => apiRequest<ConsentPolicyItem[]>("/api/v1/consent/policy"),

  getMyHistory: () =>
    apiRequest<ConsentRecordResponse[]>("/api/v1/consent/me"),

  submitDecision: (payload: {
    consent_type: ConsentType;
    policy_version: string;
    granted: boolean;
  }) =>
    apiRequest<ConsentRecordResponse>("/api/v1/consent", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  revoke: (consentId: string) =>
    apiRequest<ConsentRecordResponse>(`/api/v1/consent/${consentId}/revoke`, {
      method: "POST",
    }),
};

export const borrowerApi = {
  getMyProfile: () =>
    apiRequest<BorrowerProfileResponse>("/api/v1/borrowers/me"),

  onboardFarmer: (payload: FarmerOnboardingPayload) =>
    apiRequest<BorrowerProfileResponse>("/api/v1/borrowers/onboarding/farmer", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  onboardStartup: (payload: StartupOnboardingPayload) =>
    apiRequest<BorrowerProfileResponse>(
      "/api/v1/borrowers/onboarding/startup",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),
};

export const adminApi = {
  getOverview: () =>
    apiRequest<AdminOverviewResponse>("/api/v1/admin/overview"),

  listUsers: () => apiRequest<UserPublic[]>("/api/v1/admin/users"),

  provisionAdmin: (payload: {
    full_name: string;
    email: string;
    password: string;
  }) =>
    apiRequest<UserPublic>("/api/v1/admin/admins", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
