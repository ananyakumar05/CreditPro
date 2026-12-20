import { useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { borrowerApi } from "@/api/endpoints";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/context/AuthContext";
import type { FarmerDetails } from "@/types/api";
import { INDIAN_STATES_AND_UTS } from "@/utils/indiaRegions";

const SEASON_OPTIONS = ["Kharif", "Rabi", "Zaid", "Perennial"] as const;

export function FarmerOnboardingPage() {
  const { refreshSession } = useAuth();
  const navigate = useNavigate();

  const [entityName, setEntityName] = useState("");
  const [state, setState] = useState<string>("Karnataka");
  const [district, setDistrict] = useState("");
  const [primaryActivity, setPrimaryActivity] = useState("");
  const [yearsActive, setYearsActive] = useState("3");
  const [cropsInput, setCropsInput] = useState("");
  const [seasons, setSeasons] = useState<string[]>(["Kharif"]);
  const [landholdingBand, setLandholdingBand] =
    useState<FarmerDetails["landholding_band"]>("small_1_2_ha");
  const [irrigationSource, setIrrigationSource] =
    useState<FarmerDetails["irrigation_source"]>("rainfed");
  const [sellingChannel, setSellingChannel] =
    useState<FarmerDetails["selling_channel"]>("fpo_cooperative");

  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  function toggleSeason(season: string) {
    setSeasons((prev) =>
      prev.includes(season)
        ? prev.filter((item) => item !== season)
        : [...prev, season],
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const primaryCrops = cropsInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    if (primaryCrops.length === 0) {
      setError("Enter at least one primary crop (comma-separated).");
      return;
    }
    if (seasons.length === 0) {
      setError("Select at least one cropping season.");
      return;
    }

    setIsSubmitting(true);
    try {
      await borrowerApi.onboardFarmer({
        entity_name: entityName.trim(),
        state,
        district: district.trim(),
        primary_activity: primaryActivity.trim(),
        years_active: Number(yearsActive),
        details: {
          primary_crops: primaryCrops,
          cropping_seasons: seasons,
          landholding_band: landholdingBand,
          irrigation_source: irrigationSource,
          selling_channel: sellingChannel,
        },
      });
      await refreshSession();
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to complete farmer onboarding.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AppShell
      title="Farmer Profile Onboarding"
      subtitle="Provide your agricultural profile details. Only coarse region information (State and District) is collected."
      stepIndicator={{ current: 3, total: 3, label: "Farmer Details" }}
    >
      <div className="mx-auto max-w-3xl">
        <Card>
          <CardHeader>
            <CardTitle>Agricultural Activity & Regional Profile</CardTitle>
            <CardDescription>
              This profile shapes the seasonal crop, input-cost and harvest-sale
              evidence you can add after onboarding.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form className="space-y-6" onSubmit={handleSubmit}>
              {error && (
                <Alert variant="destructive">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </Alert>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="farm-name">Farm / Agricultural Entity Name</Label>
                  <Input
                    id="farm-name"
                    required
                    minLength={2}
                    maxLength={200}
                    placeholder="e.g., Kaveri Millet Farm"
                    value={entityName}
                    onChange={(e) => setEntityName(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="farm-state">State / UT</Label>
                  <Select
                    id="farm-state"
                    value={state}
                    onChange={(e) => setState(e.target.value)}
                  >
                    {INDIAN_STATES_AND_UTS.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="farm-district">District</Label>
                  <Input
                    id="farm-district"
                    required
                    minLength={2}
                    maxLength={100}
                    placeholder="e.g., Mysuru"
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="farm-activity">
                    Primary Agricultural Activity
                  </Label>
                  <Input
                    id="farm-activity"
                    required
                    minLength={2}
                    maxLength={255}
                    placeholder="e.g., Rainfed millet and pulses cultivation"
                    value={primaryActivity}
                    onChange={(e) => setPrimaryActivity(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="farm-years">Years Active in Farming</Label>
                  <Input
                    id="farm-years"
                    type="number"
                    min={0}
                    max={100}
                    required
                    value={yearsActive}
                    onChange={(e) => setYearsActive(e.target.value)}
                  />
                </div>
              </div>

              <div className="border-t border-slate-200 pt-5 space-y-4">
                <h4 className="text-sm font-semibold text-slate-900">
                  Agricultural Profile Details
                </h4>

                <div className="space-y-1.5">
                  <Label htmlFor="farm-crops">
                    Primary Crops (comma-separated)
                  </Label>
                  <Input
                    id="farm-crops"
                    required
                    placeholder="e.g., Ragi, Tur Dal, Groundnut"
                    value={cropsInput}
                    onChange={(e) => setCropsInput(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label>Cropping Seasons</Label>
                  <div className="flex flex-wrap gap-2">
                    {SEASON_OPTIONS.map((season) => {
                      const active = seasons.includes(season);
                      return (
                        <button
                          key={season}
                          type="button"
                          onClick={() => toggleSeason(season)}
                          className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                            active
                              ? "border-emerald-800 bg-emerald-800 text-white"
                              : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                          }`}
                        >
                          {season}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="landholding">Landholding Band</Label>
                    <Select
                      id="landholding"
                      value={landholdingBand}
                      onChange={(e) =>
                        setLandholdingBand(
                          e.target.value as FarmerDetails["landholding_band"],
                        )
                      }
                    >
                      <option value="marginal_lt_1_ha">
                        Marginal (&lt; 1 ha)
                      </option>
                      <option value="small_1_2_ha">Small (1–2 ha)</option>
                      <option value="medium_2_10_ha">Medium (2–10 ha)</option>
                      <option value="large_gt_10_ha">Large (&gt; 10 ha)</option>
                      <option value="leased_or_tenant">
                        Leased / Tenant
                      </option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="irrigation">Irrigation Source</Label>
                    <Select
                      id="irrigation"
                      value={irrigationSource}
                      onChange={(e) =>
                        setIrrigationSource(
                          e.target.value as FarmerDetails["irrigation_source"],
                        )
                      }
                    >
                      <option value="rainfed">Rainfed</option>
                      <option value="canal">Canal</option>
                      <option value="borewell">Borewell</option>
                      <option value="drip_sprinkler">Drip / Sprinkler</option>
                      <option value="mixed">Mixed</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="selling">Primary Selling Channel</Label>
                    <Select
                      id="selling"
                      value={sellingChannel}
                      onChange={(e) =>
                        setSellingChannel(
                          e.target.value as FarmerDetails["selling_channel"],
                        )
                      }
                    >
                      <option value="mandi_apmc">Mandi / APMC</option>
                      <option value="fpo_cooperative">FPO / Cooperative</option>
                      <option value="direct_buyer">Direct Buyer</option>
                      <option value="contract_farming">Contract Farming</option>
                      <option value="mixed">Mixed</option>
                    </Select>
                  </div>
                </div>
              </div>

              <div className="flex flex-col-reverse gap-3 border-t border-slate-200 pt-5 sm:flex-row sm:justify-between">
                <Button variant="outline" asChild>
                  <Link to="/onboarding/segment">
                    <ArrowLeft className="h-4 w-4" />
                    Change segment
                  </Link>
                </Button>
                <Button type="submit" size="lg" disabled={isSubmitting}>
                  <CheckCircle2 className="h-4 w-4" />
                  {isSubmitting
                    ? "Saving farmer profile..."
                    : "Complete Farmer Onboarding"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
