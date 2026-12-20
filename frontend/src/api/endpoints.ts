import { apiRequest } from "@/api/client";
import type {
  AdminAssessmentView,
  AssessmentResult,
  BorrowerProfileUpdatePayload,
  ProfileProgress,
  SnapshotDetail,
  SnapshotSummary,
  AdminEvidenceResponse,
  AuditLogEntry,
  BorrowerDetail,
  BorrowerListItem,
  Page,
  QueueItem,
  RejectionReasonOption,
  AdminOverviewResponse,
  AuthSessionResponse,
  BorrowerProfileResponse,
  ConsentPolicyItem,
  ConsentRecordResponse,
  ConsentType,
  CategorySpec,
  DocumentResponse,
  EvidenceCreatePayload,
  EvidencePayload,
  EvidenceResponse,
  EvidenceStatus,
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

  updateMyProfile: (payload: BorrowerProfileUpdatePayload) =>
    apiRequest<BorrowerProfileResponse>("/api/v1/borrowers/me", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  getMyProgress: () => apiRequest<ProfileProgress>("/api/v1/borrowers/me/progress"),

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

export const evidenceApi = {
  getCategories: () => apiRequest<CategorySpec[]>("/api/v1/evidence/categories"),

  list: (filters: { status?: EvidenceStatus; category?: string } = {}) => {
    const params = new URLSearchParams();
    if (filters.status) params.set("status", filters.status);
    if (filters.category) params.set("category", filters.category);
    const query = params.toString();
    return apiRequest<EvidenceResponse[]>(
      `/api/v1/evidence${query ? `?${query}` : ""}`,
    );
  },

  get: (id: string) => apiRequest<EvidenceResponse>(`/api/v1/evidence/${id}`),

  create: (payload: EvidenceCreatePayload) =>
    apiRequest<EvidenceResponse>("/api/v1/evidence", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  update: (id: string, payload: EvidencePayload) =>
    apiRequest<EvidenceResponse>(`/api/v1/evidence/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  withdraw: (id: string) =>
    apiRequest<EvidenceResponse>(`/api/v1/evidence/${id}/withdraw`, {
      method: "POST",
    }),

  resubmit: (id: string, payload: EvidencePayload) =>
    apiRequest<EvidenceResponse>(`/api/v1/evidence/${id}/resubmit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  uploadDocument: (evidenceId: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return apiRequest<DocumentResponse>(`/api/v1/evidence/${evidenceId}/documents`, {
      method: "POST",
      body,
    });
  },

  deleteDocument: (evidenceId: string, documentId: string) =>
    apiRequest<void>(`/api/v1/evidence/${evidenceId}/documents/${documentId}`, {
      method: "DELETE",
    }),

  /** Same-origin download URL; the browser sends the HttpOnly session cookie. */
  documentDownloadUrl: (evidenceId: string, documentId: string) =>
    `${import.meta.env.VITE_API_BASE_URL ?? ""}/api/v1/evidence/${evidenceId}/documents/${documentId}/download`,
};

function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const verificationApi = {
  reviewQueue: (filters: { segment?: string; category?: string; limit?: number; offset?: number } = {}) =>
    apiRequest<Page<QueueItem>>(`/api/v1/admin/review-queue${query(filters)}`),

  borrowers: (filters: {
    search?: string;
    segment?: string;
    has_pending?: boolean;
    limit?: number;
    offset?: number;
  } = {}) => apiRequest<Page<BorrowerListItem>>(`/api/v1/admin/borrowers${query(filters)}`),

  borrower: (profileId: string) =>
    apiRequest<BorrowerDetail>(`/api/v1/admin/borrowers/${profileId}`),

  borrowerEvidence: (profileId: string) =>
    apiRequest<EvidenceResponse[]>(`/api/v1/admin/borrowers/${profileId}/evidence`),

  categories: () => apiRequest<CategorySpec[]>("/api/v1/admin/evidence-categories"),

  rejectionReasons: () =>
    apiRequest<RejectionReasonOption[]>("/api/v1/admin/rejection-reasons"),

  evidence: (id: string) => apiRequest<AdminEvidenceResponse>(`/api/v1/admin/evidence/${id}`),

  verify: (id: string, note: string | null) =>
    apiRequest<AdminEvidenceResponse>(`/api/v1/admin/evidence/${id}/verify`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),

  reject: (id: string, reasonCode: string, note: string) =>
    apiRequest<AdminEvidenceResponse>(`/api/v1/admin/evidence/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason_code: reasonCode, note }),
    }),

  documentDownloadUrl: (evidenceId: string, documentId: string) =>
    `${import.meta.env.VITE_API_BASE_URL ?? ""}/api/v1/admin/evidence/${evidenceId}/documents/${documentId}/download`,

  auditLogs: (filters: { subject_user_id?: string; action?: string; limit?: number; offset?: number } = {}) =>
    apiRequest<Page<AuditLogEntry>>(`/api/v1/admin/audit-logs${query(filters)}`),
};

export const assessmentApi = {
  mine: () => apiRequest<AssessmentResult>("/api/v1/assessment/me"),
  mySnapshots: () => apiRequest<SnapshotSummary[]>("/api/v1/assessment/me/snapshots"),
  mySnapshot: (id: string) => apiRequest<SnapshotDetail>(`/api/v1/assessment/me/snapshots/${id}`),
  forBorrower: (profileId: string) =>
    apiRequest<AdminAssessmentView>(`/api/v1/admin/borrowers/${profileId}/assessment`),
  borrowerSnapshot: (profileId: string, id: string) =>
    apiRequest<SnapshotDetail>(`/api/v1/admin/borrowers/${profileId}/assessment/snapshots/${id}`),
};
