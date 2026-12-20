export type UserRole = "BORROWER" | "ADMIN";
export type BorrowerSegment = "FARMER" | "STARTUP";
export type OnboardingStep =
  | "ADMIN_READY"
  | "CONSENT_REQUIRED"
  | "PROFILE_REQUIRED"
  | "COMPLETED";

export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  is_synthetic: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface OnboardingStatus {
  step: OnboardingStep;
  has_active_core_consent: boolean;
  has_optional_sharing_consent: boolean;
  has_borrower_profile: boolean;
  segment: BorrowerSegment | null;
}

export interface AuthSessionResponse {
  user: UserPublic;
  onboarding: OnboardingStatus;
}

export type ConsentType =
  | "CORE_PLATFORM_PROCESSING"
  | "OPTIONAL_DATA_SHARING";

export interface ConsentPolicyItem {
  consent_type: ConsentType;
  policy_version: string;
  title: string;
  purpose: string;
  required: boolean;
  assessment_impact_note: string;
}

export interface ConsentRecordResponse {
  id: string;
  user_id: string;
  consent_type: ConsentType;
  policy_version: string;
  granted: boolean;
  is_active: boolean;
  purpose: string;
  granted_at: string;
  revoked_at: string | null;
  created_at: string;
}

export interface FarmerDetails {
  primary_crops: string[];
  cropping_seasons: string[];
  landholding_band:
    | "marginal_lt_1_ha"
    | "small_1_2_ha"
    | "medium_2_10_ha"
    | "large_gt_10_ha"
    | "leased_or_tenant";
  irrigation_source:
    | "rainfed"
    | "canal"
    | "borewell"
    | "drip_sprinkler"
    | "mixed";
  selling_channel:
    | "mandi_apmc"
    | "fpo_cooperative"
    | "direct_buyer"
    | "contract_farming"
    | "mixed";
}

export interface StartupDetails {
  entity_type:
    | "sole_proprietorship"
    | "partnership"
    | "llp"
    | "private_limited"
    | "opc";
  registration_status:
    | "unregistered_early"
    | "udyam_registered"
    | "dpiit_recognized"
    | "mca_incorporated";
  operating_stage: "pre_revenue" | "early_revenue" | "growth";
  team_size_band: "1_2" | "3_10" | "11_50" | "50_plus";
  revenue_model:
    | "b2b"
    | "b2c"
    | "b2b2c"
    | "saas"
    | "marketplace"
    | "d2c";
}

export interface FarmerOnboardingPayload {
  entity_name: string;
  state: string;
  district: string;
  primary_activity: string;
  years_active: number;
  details: FarmerDetails;
}

export interface StartupOnboardingPayload {
  entity_name: string;
  state: string;
  district: string;
  sector: string;
  years_active: number;
  details: StartupDetails;
}

export interface BorrowerProfileResponse {
  id: string;
  user_id: string;
  segment: BorrowerSegment;
  entity_name: string;
  state: string | null;
  district: string | null;
  primary_activity: string | null;
  years_active: number | null;
  segment_details: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface AdminOverviewResponse {
  total_users: number;
  active_users: number;
  borrower_count: number;
  admin_count: number;
  farmer_profiles: number;
  startup_profiles: number;
}

// ---------------------------------------------------------------------------
// Evidence (module M2)
// ---------------------------------------------------------------------------

export type EvidenceStatus = "PENDING" | "VERIFIED" | "REJECTED" | "WITHDRAWN";
export type EvidenceBasis = "SELF_DECLARED" | "DOCUMENT_SUPPORTED";
export type FlowRole =
  | "CASH_INFLOW"
  | "CASH_OUTFLOW"
  | "OBLIGATION"
  | "REPAYMENT"
  | "ACTIVITY"
  | "SUMMARY";

export interface FieldOption {
  value: string;
  label: string;
}

export interface FieldSpec {
  name: string;
  label: string;
  type: "text" | "integer" | "number" | "date" | "select" | "boolean" | "evidence_ref";
  required: boolean;
  default?: unknown;
  options?: FieldOption[] | null;
  ref_category?: string | null;
  min?: number | null;
  max?: number | null;
  min_length?: number | null;
  max_length?: number | null;
}

export interface CategorySpec {
  code: string;
  label: string;
  description: string;
  flow_role: FlowRole;
  flow_role_explanation: string;
  group: "INCOME" | "COSTS" | "ACTIVITY" | "RECURRING" | "CORROBORATION";
  amount_required: boolean;
  amount_label: string;
  period_hint: string;
  allows_future_period_end: boolean;
  details_version: number;
  fields: FieldSpec[];
}

export interface LinkedEvidenceSummary {
  id: string;
  category: string;
  title: string;
  amount: string | null;
  status: EvidenceStatus;
}

export interface InvoicePaymentSummary {
  linked_payments: LinkedEvidenceSummary[];
  linked_amount: string;
  coverage: "NO_LINKED_PAYMENTS" | "PARTLY_PAID" | "FULLY_PAID";
  note: string;
}

export interface DocumentResponse {
  id: string;
  evidence_id: string;
  original_filename: string;
  content_type: "application/pdf" | "image/png" | "image/jpeg";
  size_bytes: number;
  uploaded_at: string;
  possible_duplicate: boolean;
}

export interface EvidenceResponse {
  id: string;
  borrower_profile_id: string;
  category: string;
  category_label: string;
  flow_role: FlowRole;
  title: string;
  description: string | null;
  period_start: string;
  period_end: string;
  amount: string | null;
  currency: string;
  details: Record<string, unknown>;
  details_schema_version: number;
  status: EvidenceStatus;
  evidence_basis: EvidenceBasis;
  document_count: number;
  resubmission_of_id: string | null;
  submitted_at: string;
  status_changed_at: string;
  updated_at: string;
  can_edit: boolean;
  can_withdraw: boolean;
  linked_invoice?: LinkedEvidenceSummary | null;
  invoice_payments?: InvoicePaymentSummary | null;
  documents?: DocumentResponse[] | null;
}

export interface EvidencePayload {
  title: string;
  description: string | null;
  period_start: string;
  period_end: string;
  amount: string | null;
  details: Record<string, unknown>;
}

export interface EvidenceCreatePayload extends EvidencePayload {
  category: string;
}
