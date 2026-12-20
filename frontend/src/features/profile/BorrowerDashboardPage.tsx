import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Building2,
  FileText,
  Gauge,
  ShieldAlert,
  ShieldCheck,
  Sprout,
} from "lucide-react";

import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { borrowerApi, consentApi } from "@/api/endpoints";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import type {
  BorrowerProfileResponse,
  ConsentRecordResponse,
  ConsentType,
  ProfileProgress,
} from "@/types/api";
import { ProgressCard } from "@/components/assessment/ProgressCard";
import { formatProfileValue, profileFieldLabel } from "@/utils/profileLabels";

export function BorrowerDashboardPage() {
  const navigate = useNavigate();
  const { session, refreshSession } = useAuth();
  const [profile, setProfile] = useState<BorrowerProfileResponse | null>(null);
  const [consents, setConsents] = useState<ConsentRecordResponse[]>([]);
  const [progress, setProgress] = useState<ProfileProgress | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [profileData, consentHistory, progressData] = await Promise.all([
        borrowerApi.getMyProfile(),
        consentApi.getMyHistory(),
        borrowerApi.getMyProgress(),
      ]);
      setProfile(profileData);
      setConsents(consentHistory);
      setProgress(progressData);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load borrower dashboard data.",
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleRevoke(consentId: string, confirmMessage?: string) {
    if (confirmMessage && !window.confirm(confirmMessage)) {
      return;
    }
    setActionBusyId(consentId);
    setError(null);
    try {
      await consentApi.revoke(consentId);
      await Promise.all([refreshSession(), loadData()]);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to withdraw consent.",
      );
    } finally {
      setActionBusyId(null);
    }
  }

  async function handleGrant(consentType: ConsentType) {
    setActionBusyId(`grant-${consentType}`);
    setError(null);
    try {
      await consentApi.submitDecision({
        consent_type: consentType,
        policy_version: "v1.0",
        granted: true,
      });
      await Promise.all([refreshSession(), loadData()]);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to update consent.",
      );
    } finally {
      setActionBusyId(null);
    }
  }

  const activeOptionalConsent = consents.find(
    (c) => c.consent_type === "OPTIONAL_DATA_SHARING" && c.is_active,
  );
  const activeCoreConsent = consents.find(
    (c) => c.consent_type === "CORE_PLATFORM_PROCESSING" && c.is_active,
  );

  return (
    <AppShell
      title="Borrower Workspace"
      subtitle="Your profile, evidence progress, assessment and consent controls."
    >
      <div className="space-y-6">
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {session && !session.onboarding.has_active_core_consent && (
          <Alert variant="warning">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <span>
              Core processing consent is withdrawn. While it is withdrawn you
              cannot edit your profile or submit new evidence, and no new
              assessment will be produced. Your existing records and history are
              kept. Restore consent in Consent Management to continue.
            </span>
          </Alert>
        )}

        {isLoading ? (
          <Card>
            <CardContent className="py-12 text-center text-sm text-slate-500">
              Loading borrower profile...
            </CardContent>
          </Card>
        ) : (
          <>
            <div className="grid gap-6 lg:grid-cols-3">
              {/* Borrower Profile Summary */}
              <Card className="lg:col-span-2">
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-800">
                        {profile?.segment === "FARMER" ? (
                          <Sprout className="h-5 w-5" />
                        ) : (
                          <Building2 className="h-5 w-5" />
                        )}
                      </div>
                      <div>
                        <CardTitle>{profile?.entity_name}</CardTitle>
                        <CardDescription>
                          {profile?.district}, {profile?.state}
                        </CardDescription>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="default">
                        {profile?.segment === "FARMER" ? "Farmer" : "Startup"}
                      </Badge>
                      <Button asChild size="sm" variant="outline">
                        <Link to="/profile">Edit profile</Link>
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-4 rounded-lg border border-slate-200 bg-slate-50/70 p-4 sm:grid-cols-3">
                    <div>
                      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                        {profile?.segment === "STARTUP"
                          ? "Sector"
                          : "Primary Activity"}
                      </p>
                      <p className="mt-1 text-sm font-medium text-slate-900">
                        {profile?.primary_activity}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                        Years Active
                      </p>
                      <p className="mt-1 text-sm font-medium text-slate-900">
                        {profile?.years_active ?? "—"} years
                      </p>
                    </div>
                    <div>
                      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                        Account Holder
                      </p>
                      <p className="mt-1 text-sm font-medium text-slate-900">
                        {session?.user.full_name}
                      </p>
                    </div>
                  </div>

                  {profile && (
                    <div>
                      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Segment Profile Attributes
                      </p>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {Object.entries(profile.segment_details).map(
                          ([key, value]) => (
                            <div
                              key={key}
                              className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm"
                            >
                              <span className="text-slate-600">
                                {profileFieldLabel(key)}
                              </span>
                              <span className="font-medium text-slate-900">
                                {formatProfileValue(key, value)}
                              </span>
                            </div>
                          ),
                        )}
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Consent Controls */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <ShieldCheck className="h-4 w-4 text-emerald-800" />
                    Consent Management
                  </CardTitle>
                  <CardDescription>
                    Manage active permissions and inspect your consent history.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="rounded-lg border border-slate-200 p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-800">
                        Core Platform Processing
                      </span>
                      <Badge
                        variant={activeCoreConsent ? "default" : "destructive"}
                      >
                        {activeCoreConsent ? "Active" : "Withdrawn"}
                      </Badge>
                    </div>
                    {activeCoreConsent && (
                      <Button
                        variant="outline"
                        size="sm"
                        className="w-full"
                        disabled={actionBusyId === activeCoreConsent.id}
                        onClick={() =>
                          handleRevoke(
                            activeCoreConsent.id,
                            "Withdraw core processing consent? You will not be able to edit your profile or submit new evidence until you restore it. Existing records are kept.",
                          )
                        }
                      >
                        Withdraw Core Consent
                      </Button>
                    )}
                    {!activeCoreConsent && (
                      <Button
                        size="sm"
                        className="w-full"
                        disabled={
                          actionBusyId === "grant-CORE_PLATFORM_PROCESSING"
                        }
                        onClick={() => handleGrant("CORE_PLATFORM_PROCESSING")}
                      >
                        Restore Core Consent (v1.0)
                      </Button>
                    )}
                  </div>

                  <div className="rounded-lg border border-slate-200 p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-800">
                        Optional Partner Sharing
                      </span>
                      <Badge
                        variant={activeOptionalConsent ? "default" : "secondary"}
                      >
                        {activeOptionalConsent ? "Enabled" : "Declined"}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-500">
                      Declining optional sharing never reduces your profile
                      assessment.
                    </p>
                    {activeOptionalConsent ? (
                      <Button
                        variant="outline"
                        size="sm"
                        className="w-full"
                        disabled={actionBusyId === activeOptionalConsent.id}
                        onClick={() => handleRevoke(activeOptionalConsent.id)}
                      >
                        Withdraw Optional Sharing
                      </Button>
                    ) : (
                      <Button
                        variant="secondary"
                        size="sm"
                        className="w-full"
                        disabled={actionBusyId === "grant-OPTIONAL_DATA_SHARING"}
                        onClick={() => handleGrant("OPTIONAL_DATA_SHARING")}
                      >
                        Enable Optional Sharing
                      </Button>
                    )}
                  </div>

                  <div className="border-t border-slate-200 pt-3">
                    <p className="mb-2 text-xs font-medium text-slate-600">
                      Recorded Consent Events ({consents.length})
                    </p>
                    <div className="max-h-36 space-y-1.5 overflow-y-auto pr-1">
                      {consents.map((item) => (
                        <div
                          key={item.id}
                          className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5 text-xs"
                        >
                          <span className="truncate font-medium text-slate-700">
                            {item.consent_type === "CORE_PLATFORM_PROCESSING"
                              ? "Core Processing"
                              : "Optional Sharing"}{" "}
                            ({item.policy_version})
                          </span>
                          <span
                            className={
                              item.is_active
                                ? "text-emerald-700"
                                : "text-slate-500"
                            }
                          >
                            {item.is_active
                              ? "Active"
                              : item.revoked_at
                                ? "Revoked"
                                : "Declined"}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Upcoming Phase Placeholders */}
            <div className="grid gap-5 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <FileText className="h-4 w-4 text-emerald-800" />
                    Evidence
                  </CardTitle>
                  <CardDescription>
                    Submit income, cost, activity and recurring-payment records
                    for administrator review. Only verified evidence counts
                    towards financial figures.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-3">
                  <Button size="sm" onClick={() => navigate("/evidence")}>
                    View my evidence
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!activeCoreConsent}
                    onClick={() => navigate("/evidence/new")}
                  >
                    Add evidence
                  </Button>
                </CardContent>
              </Card>

              {progress ? (
                <ProgressCard progress={progress} />
              ) : (
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Gauge className="h-4 w-4 text-emerald-800" />
                      Profile progress
                    </CardTitle>
                  </CardHeader>
                </Card>
              )}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
