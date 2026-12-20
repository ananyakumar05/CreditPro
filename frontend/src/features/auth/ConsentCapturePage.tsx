import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowRight, Info, ShieldCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { consentApi } from "@/api/endpoints";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { getDefaultRouteForSession } from "@/routes/RouteGuards";
import type { ConsentPolicyItem } from "@/types/api";

export function ConsentCapturePage() {
  const { refreshSession } = useAuth();
  const navigate = useNavigate();

  const [policies, setPolicies] = useState<ConsentPolicyItem[]>([]);
  const [coreAccepted, setCoreAccepted] = useState(false);
  const [optionalAccepted, setOptionalAccepted] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const list = await consentApi.getPolicies();
        if (active) {
          setPolicies(list);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError
              ? err.message
              : "Failed to load consent policies.",
          );
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const corePolicy = policies.find(
    (p) => p.consent_type === "CORE_PLATFORM_PROCESSING",
  );
  const optionalPolicy = policies.find(
    (p) => p.consent_type === "OPTIONAL_DATA_SHARING",
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!corePolicy) {
      setError("Consent policy definitions are unavailable.");
      return;
    }
    if (!coreAccepted) {
      setError(
        "Core profile & evidence processing consent is required to continue.",
      );
      return;
    }

    setIsSubmitting(true);
    try {
      await consentApi.submitDecision({
        consent_type: corePolicy.consent_type,
        policy_version: corePolicy.policy_version,
        granted: true,
      });

      if (optionalPolicy) {
        await consentApi.submitDecision({
          consent_type: optionalPolicy.consent_type,
          policy_version: optionalPolicy.policy_version,
          granted: optionalAccepted,
        });
      }

      const updatedSession = await refreshSession();
      if (updatedSession) {
        navigate(getDefaultRouteForSession(updatedSession), { replace: true });
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to record your consent preferences.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AppShell
      title="Data Consent & Privacy Preferences"
      subtitle="Review how CreditPro collects and processes your information before creating your borrower profile."
      stepIndicator={{ current: 1, total: 3, label: "Consent Capture" }}
    >
      <div className="mx-auto max-w-3xl space-y-6">
        <Alert variant="info">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-emerald-800" />
          <div className="space-y-1">
            <p className="font-medium">Your consent stays under your control</p>
            <p className="text-xs leading-relaxed text-emerald-900/90">
              CreditPro records every consent decision with its policy version
              and timestamp. You can withdraw consent anytime from your
              dashboard. Declining optional sharing will never count against
              your creditworthiness assessment.
            </p>
          </div>
        </Alert>

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {isLoading ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-slate-500">
              Loading consent policies...
            </CardContent>
          </Card>
        ) : (
          <form className="space-y-5" onSubmit={handleSubmit}>
            {corePolicy && (
              <Card className="border-slate-200">
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <ShieldCheck className="h-4 w-4 text-emerald-800" />
                      {corePolicy.title}
                    </CardTitle>
                    <div className="flex items-center gap-2">
                      <Badge variant="default">Required</Badge>
                      <Badge variant="secondary">
                        Policy {corePolicy.policy_version}
                      </Badge>
                    </div>
                  </div>
                  <CardDescription>{corePolicy.purpose}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
                    {corePolicy.assessment_impact_note}
                  </p>
                  <div className="flex items-start gap-3">
                    <Checkbox
                      id="core-consent"
                      checked={coreAccepted}
                      onCheckedChange={(checked) =>
                        setCoreAccepted(checked === true)
                      }
                    />
                    <Label
                      htmlFor="core-consent"
                      className="cursor-pointer text-sm font-normal leading-snug text-slate-800"
                    >
                      I explicitly consent to CreditPro collecting and
                      processing my borrower profile and future submitted
                      evidence under policy {corePolicy.policy_version}.
                    </Label>
                  </div>
                </CardContent>
              </Card>
            )}

            {optionalPolicy && (
              <Card className="border-slate-200">
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle className="text-base">
                      {optionalPolicy.title}
                    </CardTitle>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline">Optional</Badge>
                      <Badge variant="secondary">
                        Policy {optionalPolicy.policy_version}
                      </Badge>
                    </div>
                  </div>
                  <CardDescription>{optionalPolicy.purpose}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="rounded-md border border-emerald-200/70 bg-emerald-50/50 px-3 py-2 text-xs text-emerald-950">
                    {optionalPolicy.assessment_impact_note}
                  </p>
                  <div className="flex items-start gap-3">
                    <Checkbox
                      id="optional-consent"
                      checked={optionalAccepted}
                      onCheckedChange={(checked) =>
                        setOptionalAccepted(checked === true)
                      }
                    />
                    <Label
                      htmlFor="optional-consent"
                      className="cursor-pointer text-sm font-normal leading-snug text-slate-800"
                    >
                      Optional: I allow CreditPro to prepare my profile summary
                      for future opt-in partner discovery. (Leave unchecked to
                      decline.)
                    </Label>
                  </div>
                </CardContent>
              </Card>
            )}

            <div className="flex justify-end">
              <Button type="submit" size="lg" disabled={isSubmitting || !coreAccepted}>
                {isSubmitting
                  ? "Saving consent preferences..."
                  : "Save consent & select segment"}
                {!isSubmitting && <ArrowRight className="h-4 w-4" />}
              </Button>
            </div>
          </form>
        )}
      </div>
    </AppShell>
  );
}
