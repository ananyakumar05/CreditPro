/** Display labels for borrower profile codes (same wording as the onboarding forms). */
export const PROFILE_VALUE_LABELS: Record<string, string> = {
  marginal_lt_1_ha: "Marginal (< 1 ha)",
  small_1_2_ha: "Small (1–2 ha)",
  medium_2_10_ha: "Medium (2–10 ha)",
  large_gt_10_ha: "Large (> 10 ha)",
  leased_or_tenant: "Leased / Tenant",
  rainfed: "Rainfed",
  canal: "Canal",
  borewell: "Borewell",
  drip_sprinkler: "Drip / Sprinkler",
  mixed: "Mixed",
  mandi_apmc: "Mandi / APMC",
  fpo_cooperative: "FPO / Cooperative",
  direct_buyer: "Direct Buyer",
  contract_farming: "Contract Farming",
  sole_proprietorship: "Sole Proprietorship",
  partnership: "Partnership",
  llp: "LLP",
  private_limited: "Private Limited",
  opc: "One Person Company (OPC)",
  unregistered_early: "Early Stage (Unregistered)",
  udyam_registered: "Udyam (MSME) Registered",
  dpiit_recognized: "DPIIT Recognized Startup",
  mca_incorporated: "MCA Incorporated",
  pre_revenue: "Pre-Revenue",
  early_revenue: "Early Revenue",
  growth: "Growth Stage",
  "1_2": "1–2 Members",
  "3_10": "3–10 Members",
  "11_50": "11–50 Members",
  "50_plus": "50+ Members",
  b2b: "B2B",
  b2c: "B2C",
  b2b2c: "B2B2C",
  saas: "SaaS / Subscription",
  marketplace: "Marketplace",
  d2c: "D2C",
};

export const PROFILE_FIELD_LABELS: Record<string, string> = {
  primary_crops: "Primary crops",
  cropping_seasons: "Cropping seasons",
  landholding_band: "Landholding",
  irrigation_source: "Irrigation source",
  selling_channel: "Selling channel",
  entity_type: "Entity type",
  registration_status: "Registration status",
  operating_stage: "Operating stage",
  team_size_band: "Team size",
  revenue_model: "Revenue model",
};

export function formatProfileValue(_key: string, value: unknown): string {
  if (Array.isArray(value)) return value.map((v) => PROFILE_VALUE_LABELS[String(v)] ?? String(v)).join(", ");
  if (value === null || value === undefined || value === "") return "—";
  return PROFILE_VALUE_LABELS[String(value)] ?? String(value);
}

export function profileFieldLabel(key: string): string {
  return PROFILE_FIELD_LABELS[key] ?? key.replace(/_/g, " ");
}
