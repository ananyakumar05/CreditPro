import { useEffect, useState, type ReactNode } from "react";
import { AlertCircle, ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ApiError } from "@/api/client";
import { verificationApi } from "@/api/endpoints";
import { EvidenceBasisBadge, EvidenceStatusBadge } from "@/components/evidence/EvidenceBadges";
import { DetailRow } from "@/components/evidence/EvidenceDetailsList";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AuditLogEntry, BorrowerDetail, EvidenceResponse } from "@/types/api";
import { formatDateTime, formatINR, formatPeriod } from "@/utils/format";
import { formatProfileValue, profileFieldLabel } from "@/utils/profileLabels";

type Tab = "profile" | "evidence" | "assessment" | "activity";

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-md px-3 py-1.5 text-sm font-medium ${
        active ? "bg-emerald-800 text-white" : "text-slate-600 hover:bg-slate-100"
      }`}
    >
      {children}
    </button>
  );
}

export function AdminBorrowerDetailPage({ assessmentPanel }: { assessmentPanel?: (profileId: string) => ReactNode }) {
  const { profileId } = useParams();
  const [detail, setDetail] = useState<BorrowerDetail | null>(null);
  const [evidence, setEvidence] = useState<EvidenceResponse[]>([]);
  const [activity, setActivity] = useState<AuditLogEntry[]>([]);
  const [tab, setTab] = useState<Tab>("profile");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!profileId) return;
    Promise.all([verificationApi.borrower(profileId), verificationApi.borrowerEvidence(profileId)])
      .then(([d, e]) => {
        setDetail(d);
        setEvidence(e);
        return verificationApi.auditLogs({ subject_user_id: d.borrower.user_id, limit: 50 });
      })
      .then((logs) => setActivity(logs.items))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load this borrower."));
  }, [profileId]);

  const b = detail?.borrower;

  return (
    <AppShell title={b?.entity_name ?? "Borrower"} subtitle={b ? `${b.full_name} · ${b.email}` : undefined}>
      <div className="mx-auto max-w-5xl space-y-5">
        <Link to="/admin/borrowers" className="inline-flex items-center gap-1 text-sm text-emerald-800 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to borrowers
        </Link>

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {detail && b && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Badge>{b.segment === "FARMER" ? "Farmer" : "Startup"}</Badge>
              <Badge variant={b.consent_active ? "default" : "amber"}>
                Core consent {b.consent_active ? "active" : "withdrawn"}
              </Badge>
              {b.is_synthetic && <Badge variant="secondary">Synthetic</Badge>}
              <span className="text-xs text-slate-600">
                {detail.counts.PENDING} pending · {detail.counts.VERIFIED} verified · {detail.counts.REJECTED} rejected ·{" "}
                {detail.counts.WITHDRAWN} withdrawn
              </span>
            </div>

            <div className="flex flex-wrap gap-1 rounded-lg border border-slate-200 bg-white p-1">
              <TabButton active={tab === "profile"} onClick={() => setTab("profile")}>
                Profile & consent
              </TabButton>
              <TabButton active={tab === "evidence"} onClick={() => setTab("evidence")}>
                Evidence ({evidence.length})
              </TabButton>
              {assessmentPanel && (
                <TabButton active={tab === "assessment"} onClick={() => setTab("assessment")}>
                  Assessment
                </TabButton>
              )}
              <TabButton active={tab === "activity"} onClick={() => setTab("activity")}>
                Activity
              </TabButton>
            </div>

            {tab === "profile" && (
              <div className="grid gap-5 md:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Profile</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <dl>
                      <DetailRow label="Entity">{detail.profile.entity_name}</DetailRow>
                      <DetailRow label="Region">
                        {[detail.profile.district, detail.profile.state].filter(Boolean).join(", ")}
                      </DetailRow>
                      <DetailRow label={b.segment === "FARMER" ? "Primary activity" : "Sector"}>
                        {detail.profile.primary_activity ?? "—"}
                      </DetailRow>
                      <DetailRow label="Years active">{detail.profile.years_active ?? "—"}</DetailRow>
                      {Object.entries(detail.profile.segment_details).map(([key, value]) => (
                        <DetailRow key={key} label={profileFieldLabel(key)}>
                          {formatProfileValue(key, value)}
                        </DetailRow>
                      ))}
                      <DetailRow label="Account created">{formatDateTime(detail.account_created_at)}</DetailRow>
                    </dl>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Consent history</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    {detail.consents.map((c) => (
                      <div key={c.id} className="flex justify-between gap-2 border-b border-slate-100 pb-2 last:border-0">
                        <span>
                          {c.consent_type === "CORE_PLATFORM_PROCESSING" ? "Core processing" : "Optional sharing"} (
                          {c.policy_version})
                          <span className="block text-xs text-slate-500">{formatDateTime(c.granted_at)}</span>
                        </span>
                        <Badge variant={c.is_active ? "default" : "secondary"}>
                          {c.is_active ? "Active" : c.revoked_at ? "Withdrawn" : "Declined"}
                        </Badge>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </div>
            )}

            {tab === "evidence" && (
              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
                {evidence.length === 0 ? (
                  <p className="p-6 text-center text-sm text-slate-600">No evidence submitted yet.</p>
                ) : (
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Entry</th>
                        <th className="px-4 py-3">Period</th>
                        <th className="px-4 py-3 text-right">Amount</th>
                        <th className="px-4 py-3">Basis</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {evidence.map((item) => (
                        <tr key={item.id} className="border-b border-slate-100 last:border-0">
                          <td className="px-4 py-3">
                            <Link to={`/admin/evidence/${item.id}`} className="font-medium text-emerald-800 hover:underline">
                              {item.title}
                            </Link>
                            <div className="text-xs text-slate-500">{item.category_label}</div>
                          </td>
                          <td className="px-4 py-3 text-slate-700">{formatPeriod(item.period_start, item.period_end)}</td>
                          <td className="px-4 py-3 text-right tabular-nums">{formatINR(item.amount)}</td>
                          <td className="px-4 py-3">
                            <EvidenceBasisBadge basis={item.evidence_basis} />
                          </td>
                          <td className="px-4 py-3">
                            <EvidenceStatusBadge status={item.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}

            {tab === "assessment" && assessmentPanel && profileId && assessmentPanel(profileId)}

            {tab === "activity" && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Audit trail (latest 50)</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  {activity.length === 0 ? (
                    <p className="text-slate-600">No recorded activity.</p>
                  ) : (
                    activity.map((log) => (
                      <div key={log.id} className="flex flex-wrap justify-between gap-2 border-b border-slate-100 pb-2 last:border-0">
                        <span>
                          <span className="font-medium text-slate-900">{log.action.replace(/_/g, " ").toLowerCase()}</span>
                          <span className="block text-xs text-slate-500">
                            by {log.actor_email ?? log.actor_role} ({log.actor_role.toLowerCase()})
                          </span>
                        </span>
                        <span className="text-xs text-slate-500">{formatDateTime(log.occurred_at)}</span>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
