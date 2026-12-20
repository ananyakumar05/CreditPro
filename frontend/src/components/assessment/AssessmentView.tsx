import { AlertTriangle, Gauge, Info, Landmark, Wallet } from "lucide-react";

import { MonthlyFlowChart } from "@/components/assessment/MonthlyFlowChart";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { AssessmentResult } from "@/types/api";
import { formatDate, formatINR } from "@/utils/format";

const BAND_STYLE = {
  LOW: { label: "Low", variant: "amber" as const },
  MEDIUM: { label: "Medium", variant: "secondary" as const },
  HIGH: { label: "High", variant: "default" as const },
};

const REGULARITY_LABEL = {
  REGULAR: "Regular",
  VARIABLE: "Variable",
  IRREGULAR: "Irregular",
  INSUFFICIENT_DATA: "Not enough data yet",
};

function Money({ label, value, note }: { label: string; value: string | null; note?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="break-words text-base font-semibold tabular-nums text-slate-900">{value === null ? "—" : formatINR(value)}</p>
      {note && <p className="text-[11px] text-slate-500">{note}</p>}
    </div>
  );
}

/** Profile Confidence and Financial Activity shown as two separate cards, never combined. */
export function AssessmentView({ result }: { result: AssessmentResult }) {
  const pc = result.profile_confidence;
  const fa = result.financial_activity;
  const band = BAND_STYLE[pc.band];
  const available = fa.status === "AVAILABLE";

  return (
    <div className="space-y-5">
      <Alert variant="warning">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <span>
          {result.disclaimer} Calculated on {formatDate(result.as_of)} from evidence between{" "}
          {formatDate(fa.window_start)} and {formatDate(fa.window_end)}.
        </span>
      </Alert>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between gap-2 text-base">
              <span className="flex items-center gap-2">
                <Gauge className="h-4 w-4 text-emerald-800" /> Profile Confidence
              </span>
              <Badge variant={band.variant} className="text-sm">
                {band.label}
              </Badge>
            </CardTitle>
            <CardDescription>
              How complete, verified, document-supported and recent your evidence is. It is about the evidence,
              not about your finances. Breakdown: {pc.points} of {pc.max_points} confidence points (an internal
              breakdown, not a credit score).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm text-slate-700">{pc.summary}</p>
            {pc.components.map((c) => (
              <div key={c.key} className="space-y-1">
                <div className="flex justify-between text-sm">
                  <span className="font-medium text-slate-800">{c.label}</span>
                  <span className="tabular-nums text-slate-600">
                    {c.points} / {c.max_points}
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-100" aria-hidden="true">
                  <div
                    className="h-1.5 rounded-full bg-emerald-700"
                    style={{ width: `${Math.min(100, (c.points / c.max_points) * 100)}%` }}
                  />
                </div>
                <p className="text-xs text-slate-600">{c.explanation}</p>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between gap-2 text-base">
              <span className="flex items-center gap-2">
                <Wallet className="h-4 w-4 text-emerald-800" /> Financial Activity
              </span>
              <Badge variant={available ? "default" : "secondary"}>
                {available ? "Verified evidence available" : "Not enough verified income evidence"}
              </Badge>
            </CardTitle>
            <CardDescription>
              What verified cash evidence from the last 12 months shows. Pending, rejected and withdrawn entries
              are never counted. There is no score here.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-slate-700">{fa.summary}</p>
            <div className="grid gap-3 sm:grid-cols-3">
              <Money label="Money in" value={fa.total_inflows} />
              <Money label="Money out" value={fa.total_outflows} note="incl. obligations & repayments" />
              <Money label="Net surplus" value={fa.net_surplus} />
            </div>
            <div className="rounded-lg border border-slate-200 p-3 text-sm">
              <p>
                <span className="font-medium text-slate-900">Regularity ({fa.regularity.basis === "SEASONAL" ? "by season" : "by month"}):</span>{" "}
                {REGULARITY_LABEL[fa.regularity.label]}
              </p>
              <p className="text-xs text-slate-600">{fa.regularity.explanation}</p>
            </div>
            {fa.seasonal && fa.seasonal.length > 0 ? (
              <MonthlyFlowChart data={fa.seasonal} title="Verified money in and out by season" />
            ) : (
              available && <MonthlyFlowChart data={fa.monthly} title="Verified money in and out by month" />
            )}
            <div className="rounded-lg border border-slate-200 p-3 text-sm">
              <p className="font-medium text-slate-900">
                Recurring obligations: {fa.obligations.entries} verified payment(s) across {fa.obligations.months_observed} month(s),{" "}
                {formatINR(fa.obligations.total_paid)}
              </p>
              <p className="text-xs text-slate-600">{fa.obligations.caveat}</p>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Landmark className="h-4 w-4 text-emerald-800" /> Repayment history
            <Badge variant={result.repayment.status === "OBSERVED" ? "default" : "secondary"}>
              {result.repayment.status === "OBSERVED" ? "Observed" : "Unavailable"}
            </Badge>
          </CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-slate-700">{result.repayment.explanation}</CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Info className="h-4 w-4 text-emerald-800" /> How this was worked out
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
            {result.explanations.map((e, i) => (
              <li key={i}>{e.text}</li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-slate-500">
            Rules {result.calculation_version} · configuration {result.rules_config_hash.slice(0, 12)} ·{" "}
            {result.evidence_refs.length} evidence entries considered
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
