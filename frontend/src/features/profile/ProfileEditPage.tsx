import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Lock } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { borrowerApi } from "@/api/endpoints";
import { ConsentRestrictionBanner, useHasCoreConsent } from "@/components/evidence/ConsentRestrictionBanner";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import type { BorrowerProfileResponse } from "@/types/api";
import { INDIAN_STATES_AND_UTS } from "@/utils/indiaRegions";
import { PROFILE_FIELD_LABELS, PROFILE_VALUE_LABELS } from "@/utils/profileLabels";

const SEASONS = ["Kharif", "Rabi", "Zaid", "Perennial"];
const SELECT_OPTIONS: Record<string, string[]> = {
  landholding_band: ["marginal_lt_1_ha", "small_1_2_ha", "medium_2_10_ha", "large_gt_10_ha", "leased_or_tenant"],
  irrigation_source: ["rainfed", "canal", "borewell", "drip_sprinkler", "mixed"],
  selling_channel: ["mandi_apmc", "fpo_cooperative", "direct_buyer", "contract_farming", "mixed"],
  entity_type: ["sole_proprietorship", "partnership", "llp", "private_limited", "opc"],
  registration_status: ["unregistered_early", "udyam_registered", "dpiit_recognized", "mca_incorporated"],
  operating_stage: ["pre_revenue", "early_revenue", "growth"],
  team_size_band: ["1_2", "3_10", "11_50", "50_plus"],
  revenue_model: ["b2b", "b2c", "b2b2c", "saas", "marketplace", "d2c"],
};
const FARMER_SELECTS = ["landholding_band", "irrigation_source", "selling_channel"];
const STARTUP_SELECTS = ["entity_type", "registration_status", "operating_stage", "team_size_band", "revenue_model"];

export function ProfileEditPage() {
  const navigate = useNavigate();
  const hasConsent = useHasCoreConsent();
  const [profile, setProfile] = useState<BorrowerProfileResponse | null>(null);
  const [entityName, setEntityName] = useState("");
  const [state, setState] = useState("");
  const [district, setDistrict] = useState("");
  const [activity, setActivity] = useState("");
  const [years, setYears] = useState("0");
  const [details, setDetails] = useState<Record<string, unknown>>({});
  const [crops, setCrops] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    borrowerApi
      .getMyProfile()
      .then((p) => {
        setProfile(p);
        setEntityName(p.entity_name);
        setState(p.state ?? "");
        setDistrict(p.district ?? "");
        setActivity(p.primary_activity ?? "");
        setYears(String(p.years_active ?? 0));
        setDetails(p.segment_details);
        setCrops(Array.isArray(p.segment_details.primary_crops) ? p.segment_details.primary_crops.join(", ") : "");
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load your profile."));
  }, []);

  const isFarmer = profile?.segment === "FARMER";
  const seasons = Array.isArray(details.cropping_seasons) ? (details.cropping_seasons as string[]) : [];

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    const segmentDetails = { ...details };
    if (isFarmer) {
      segmentDetails.primary_crops = crops.split(",").map((c) => c.trim()).filter(Boolean);
      if (seasons.length === 0) {
        setError("Select at least one cropping season.");
        return;
      }
    }
    setBusy(true);
    try {
      const updated = await borrowerApi.updateMyProfile({
        entity_name: entityName.trim(),
        state,
        district: district.trim(),
        primary_activity: activity.trim(),
        years_active: Number(years),
        segment_details: segmentDetails,
      });
      setProfile(updated);
      setSaved(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save your profile.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell title="My Profile" subtitle="Keep your profile accurate. Your segment cannot be changed after onboarding.">
      <div className="mx-auto max-w-3xl space-y-5">
        <ConsentRestrictionBanner />
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}
        {saved && (
          <Alert variant="info">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
            <span>Profile saved.</span>
          </Alert>
        )}
        {profile && (
          <form onSubmit={handleSubmit}>
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  Profile details
                  <Badge variant="secondary" className="gap-1">
                    <Lock className="h-3 w-3" /> {isFarmer ? "Farmer" : "Startup"}
                  </Badge>
                </CardTitle>
                <CardDescription>Only coarse location (state and district) is collected.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="p-entity">{isFarmer ? "Farm / agricultural entity name" : "Business name"}</Label>
                  <Input id="p-entity" required minLength={2} maxLength={200} value={entityName} disabled={!hasConsent} onChange={(e) => setEntityName(e.target.value)} />
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="p-state">State / UT</Label>
                    <Select id="p-state" required value={state} disabled={!hasConsent} onChange={(e) => setState(e.target.value)}>
                      {INDIAN_STATES_AND_UTS.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="p-district">District</Label>
                    <Input id="p-district" required minLength={2} maxLength={100} value={district} disabled={!hasConsent} onChange={(e) => setDistrict(e.target.value)} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="p-activity">{isFarmer ? "Primary agricultural activity" : "Sector"}</Label>
                    <Input id="p-activity" required minLength={2} maxLength={255} value={activity} disabled={!hasConsent} onChange={(e) => setActivity(e.target.value)} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="p-years">Years active</Label>
                    <Input id="p-years" type="number" min={0} max={100} required value={years} disabled={!hasConsent} onChange={(e) => setYears(e.target.value)} />
                  </div>
                </div>

                {isFarmer && (
                  <>
                    <div className="space-y-1.5">
                      <Label htmlFor="p-crops">Primary crops (comma-separated)</Label>
                      <Input id="p-crops" required value={crops} disabled={!hasConsent} onChange={(e) => setCrops(e.target.value)} />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Cropping seasons</Label>
                      <div className="flex flex-wrap gap-2">
                        {SEASONS.map((season) => {
                          const active = seasons.includes(season);
                          return (
                            <Button
                              key={season}
                              type="button"
                              size="sm"
                              variant={active ? "default" : "outline"}
                              disabled={!hasConsent}
                              aria-pressed={active}
                              onClick={() =>
                                setDetails((prev) => ({
                                  ...prev,
                                  cropping_seasons: active ? seasons.filter((s) => s !== season) : [...seasons, season],
                                }))
                              }
                            >
                              {season}
                            </Button>
                          );
                        })}
                      </div>
                    </div>
                  </>
                )}

                <div className="grid gap-4 sm:grid-cols-2">
                  {(isFarmer ? FARMER_SELECTS : STARTUP_SELECTS).map((key) => (
                    <div key={key} className="space-y-1.5">
                      <Label htmlFor={`p-${key}`}>{PROFILE_FIELD_LABELS[key]}</Label>
                      <Select
                        id={`p-${key}`}
                        value={String(details[key] ?? "")}
                        disabled={!hasConsent}
                        onChange={(e) => setDetails((prev) => ({ ...prev, [key]: e.target.value }))}
                      >
                        {SELECT_OPTIONS[key].map((value) => (
                          <option key={value} value={value}>
                            {PROFILE_VALUE_LABELS[value]}
                          </option>
                        ))}
                      </Select>
                    </div>
                  ))}
                </div>

                <div className="flex gap-3 pt-2">
                  <Button type="submit" disabled={!hasConsent || busy}>
                    {busy ? "Saving…" : "Save profile"}
                  </Button>
                  <Button type="button" variant="outline" onClick={() => navigate("/dashboard")}>
                    Back to dashboard
                  </Button>
                </div>
              </CardContent>
            </Card>
          </form>
        )}
      </div>
    </AppShell>
  );
}
