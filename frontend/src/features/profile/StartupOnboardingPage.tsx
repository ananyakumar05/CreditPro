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
import type { StartupDetails } from "@/types/api";
import { INDIAN_STATES_AND_UTS } from "@/utils/indiaRegions";

export function StartupOnboardingPage() {
  const { refreshSession } = useAuth();
  const navigate = useNavigate();

  const [entityName, setEntityName] = useState("");
  const [state, setState] = useState<string>("Maharashtra");
  const [district, setDistrict] = useState("");
  const [sector, setSector] = useState("");
  const [yearsActive, setYearsActive] = useState("1");

  const [entityType, setEntityType] =
    useState<StartupDetails["entity_type"]>("private_limited");
  const [registrationStatus, setRegistrationStatus] =
    useState<StartupDetails["registration_status"]>("udyam_registered");
  const [operatingStage, setOperatingStage] =
    useState<StartupDetails["operating_stage"]>("early_revenue");
  const [teamSizeBand, setTeamSizeBand] =
    useState<StartupDetails["team_size_band"]>("3_10");
  const [revenueModel, setRevenueModel] =
    useState<StartupDetails["revenue_model"]>("b2b");

  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await borrowerApi.onboardStartup({
        entity_name: entityName.trim(),
        state,
        district: district.trim(),
        sector: sector.trim(),
        years_active: Number(yearsActive),
        details: {
          entity_type: entityType,
          registration_status: registrationStatus,
          operating_stage: operatingStage,
          team_size_band: teamSizeBand,
          revenue_model: revenueModel,
        },
      });
      await refreshSession();
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to complete startup onboarding.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AppShell
      title="Startup Profile Onboarding"
      subtitle="Provide your startup or MSME profile details to establish your business context."
      stepIndicator={{ current: 3, total: 3, label: "Startup Details" }}
    >
      <div className="mx-auto max-w-3xl">
        <Card>
          <CardHeader>
            <CardTitle>Business Identity & Operating Profile</CardTitle>
            <CardDescription>
              This profile shapes the revenue, invoice and operating-bill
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
                  <Label htmlFor="startup-name">Business / Startup Name</Label>
                  <Input
                    id="startup-name"
                    required
                    minLength={2}
                    maxLength={200}
                    placeholder="e.g., Narmada ColdChain Solutions Pvt Ltd"
                    value={entityName}
                    onChange={(e) => setEntityName(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="startup-state">State / UT</Label>
                  <Select
                    id="startup-state"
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
                  <Label htmlFor="startup-district">District / City</Label>
                  <Input
                    id="startup-district"
                    required
                    minLength={2}
                    maxLength={100}
                    placeholder="e.g., Pune"
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="startup-sector">Industry Sector</Label>
                  <Input
                    id="startup-sector"
                    required
                    minLength={2}
                    maxLength={255}
                    placeholder="e.g., AgriTech Supply Chain"
                    value={sector}
                    onChange={(e) => setSector(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="startup-years">Years Operating</Label>
                  <Input
                    id="startup-years"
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
                  Business Registration & Stage
                </h4>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="entity-type">Legal Entity Type</Label>
                    <Select
                      id="entity-type"
                      value={entityType}
                      onChange={(e) =>
                        setEntityType(
                          e.target.value as StartupDetails["entity_type"],
                        )
                      }
                    >
                      <option value="sole_proprietorship">
                        Sole Proprietorship
                      </option>
                      <option value="partnership">Partnership</option>
                      <option value="llp">LLP</option>
                      <option value="private_limited">Private Limited</option>
                      <option value="opc">One Person Company (OPC)</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="reg-status">Registration Status</Label>
                    <Select
                      id="reg-status"
                      value={registrationStatus}
                      onChange={(e) =>
                        setRegistrationStatus(
                          e.target
                            .value as StartupDetails["registration_status"],
                        )
                      }
                    >
                      <option value="unregistered_early">
                        Early Stage (Unregistered)
                      </option>
                      <option value="udyam_registered">
                        Udyam (MSME) Registered
                      </option>
                      <option value="dpiit_recognized">
                        DPIIT Recognized Startup
                      </option>
                      <option value="mca_incorporated">
                        MCA Incorporated
                      </option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="operating-stage">Operating Stage</Label>
                    <Select
                      id="operating-stage"
                      value={operatingStage}
                      onChange={(e) =>
                        setOperatingStage(
                          e.target.value as StartupDetails["operating_stage"],
                        )
                      }
                    >
                      <option value="pre_revenue">Pre-Revenue</option>
                      <option value="early_revenue">Early Revenue</option>
                      <option value="growth">Growth Stage</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="team-size">Team Size Band</Label>
                    <Select
                      id="team-size"
                      value={teamSizeBand}
                      onChange={(e) =>
                        setTeamSizeBand(
                          e.target.value as StartupDetails["team_size_band"],
                        )
                      }
                    >
                      <option value="1_2">1–2 Members</option>
                      <option value="3_10">3–10 Members</option>
                      <option value="11_50">11–50 Members</option>
                      <option value="50_plus">50+ Members</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="revenue-model">Primary Revenue Model</Label>
                    <Select
                      id="revenue-model"
                      value={revenueModel}
                      onChange={(e) =>
                        setRevenueModel(
                          e.target.value as StartupDetails["revenue_model"],
                        )
                      }
                    >
                      <option value="b2b">B2B</option>
                      <option value="b2c">B2C</option>
                      <option value="b2b2c">B2B2C</option>
                      <option value="saas">SaaS / Subscription</option>
                      <option value="marketplace">Marketplace</option>
                      <option value="d2c">D2C</option>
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
                    ? "Saving startup profile..."
                    : "Complete Startup Onboarding"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
