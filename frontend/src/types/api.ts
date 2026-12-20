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
  pending_reviews: number;
  verified_evidence: number;
  rejected_evidence: number;
  borrowers_with_pending: number;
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

export interface ReviewOutcome {
  decision: "VERIFIED" | "REJECTED";
  reason_code: string | null;
  reason_label: string | null;
  note: string | null;
  evidence_basis: EvidenceBasis;
  decided_at: string;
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
  can_resubmit: boolean;
  resubmitted_as_id: string | null;
  review?: ReviewOutcome | null;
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

// ---------------------------------------------------------------------------
// Verification and administration (module M4)
// ---------------------------------------------------------------------------

export interface BorrowerSummary {
  profile_id: string;
  user_id: string;
  entity_name: string;
  segment: "FARMER" | "STARTUP";
  state: string | null;
  district: string | null;
  full_name: string;
  email: string;
  is_synthetic: boolean;
  consent_active: boolean;
}

export interface StatusCounts {
  PENDING: number;
  VERIFIED: number;
  REJECTED: number;
  WITHDRAWN: number;
}

export interface AdminReviewInfo extends ReviewOutcome {
  reviewer_email: string | null;
}

export interface AdminEvidenceResponse {
  evidence: EvidenceResponse;
  borrower: BorrowerSummary;
  review: AdminReviewInfo | null;
  review_paused: boolean;
  original_entry: LinkedEvidenceSummary | null;
  original_review: AdminReviewInfo | null;
}

export interface QueueItem {
  evidence_id: string;
  title: string;
  category: string;
  category_label: string;
  flow_role: FlowRole;
  amount: string | null;
  period_start: string;
  period_end: string;
  submitted_at: string;
  document_count: number;
  evidence_basis: EvidenceBasis;
  is_resubmission: boolean;
  borrower: BorrowerSummary;
  review_paused: boolean;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface BorrowerListItem {
  borrower: BorrowerSummary;
  counts: StatusCounts;
  last_submitted_at: string | null;
}

export interface BorrowerDetail {
  borrower: BorrowerSummary;
  profile: BorrowerProfileResponse;
  consents: ConsentRecordResponse[];
  counts: StatusCounts;
  account_created_at: string;
}

export interface RejectionReasonOption {
  code: string;
  label: string;
}

export interface AuditLogEntry {
  id: string;
  occurred_at: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  actor_user_id: string | null;
  actor_role: string;
  actor_email: string | null;
  subject_user_id: string | null;
  subject_email: string | null;
  details: Record<string, unknown>;
}

// ---------------------------------------------------------------------------
// Assessment and progress (module M5)
// ---------------------------------------------------------------------------

export interface ConfidenceComponent {
  key: string;
  label: string;
  points: number;
  max_points: number;
  explanation: string;
}

export interface ProfileConfidence {
  band: "LOW" | "MEDIUM" | "HIGH";
  points: number;
  max_points: number;
  components: ConfidenceComponent[];
  summary: string;
}

export interface PeriodAmount {
  period: string;
  inflow: string;
  outflow: string;
}

export interface FinancialActivity {
  status: "AVAILABLE" | "INSUFFICIENT_VERIFIED_EVIDENCE";
  window_start: string;
  window_end: string;
  total_inflows: string | null;
  operating_outflows: string;
  obligations_paid: string;
  repayments_paid: string;
  total_outflows: string;
  net_surplus: string | null;
  regularity: {
    label: "REGULAR" | "VARIABLE" | "IRREGULAR" | "INSUFFICIENT_DATA";
    basis: "MONTHLY" | "SEASONAL";
    explanation: string;
    metrics: Record<string, unknown>;
  };
  monthly: PeriodAmount[];
  seasonal: PeriodAmount[] | null;
  obligations: { entries: number; months_observed: number; total_paid: string; caveat: string };
  summary: string;
}

export interface RepaymentInfo {
  status: "UNAVAILABLE" | "OBSERVED";
  payments_recorded: number;
  on_or_before_due: number;
  after_due: number;
  explanation: string;
}

export interface AssessmentResult {
  as_of: string;
  calculation_version: string;
  rules_config_hash: string;
  disclaimer: string;
  profile_confidence: ProfileConfidence;
  financial_activity: FinancialActivity;
  repayment: RepaymentInfo;
  explanations: { topic: string; text: string }[];
  evidence_refs: { id: string; category: string; status: string; evidence_basis: string }[];
}

export interface SnapshotSummary {
  id: string;
  created_at: string;
  calculation_version: string;
  profile_confidence_band: "LOW" | "MEDIUM" | "HIGH";
  profile_confidence_points: number;
  financial_activity_status: string;
  repayment_status: string;
  trigger: string;
}

export interface SnapshotDetail extends SnapshotSummary {
  result: AssessmentResult;
}

export interface AdminAssessmentView {
  live: AssessmentResult | null;
  live_unavailable_reason: string | null;
  snapshots: SnapshotSummary[];
}

export interface GroupProgress {
  group: string;
  label: string;
  verified: number;
  pending: number;
  covered: boolean;
  fresh: boolean;
  suggested_categories: string[];
}

export interface ProfileProgress {
  profile_fields_filled: number;
  profile_fields_total: number;
  missing_profile_fields: string[];
  counts: Record<string, number>;
  groups: GroupProgress[];
  profile_confidence_band: "LOW" | "MEDIUM" | "HIGH" | null;
  next_steps: string[];
  consent_active: boolean;
}

export interface BorrowerProfileUpdatePayload {
  entity_name: string;
  state: string;
  district: string;
  primary_activity: string;
  years_active: number;
  segment_details: Record<string, unknown>;
}
