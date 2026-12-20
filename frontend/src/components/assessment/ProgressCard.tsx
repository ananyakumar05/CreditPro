import { CheckCircle2, Circle, Clock } from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ProfileProgress } from "@/types/api";

const BAND_LABEL = { LOW: "Low", MEDIUM: "Medium", HIGH: "High" } as const;

export function ProgressCard({ progress }: { progress: ProfileProgress }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base">Profile progress</CardTitle>
          {progress.profile_confidence_band && (
            <Badge variant={progress.profile_confidence_band === "LOW" ? "amber" : "default"}>
              Profile confidence: {BAND_LABEL[progress.profile_confidence_band]}
            </Badge>
          )}
        </div>
        <CardDescription>
          Profile {progress.profile_fields_filled}/{progress.profile_fields_total} complete ·{" "}
          {progress.counts.VERIFIED ?? 0} verified · {progress.counts.PENDING ?? 0} pending ·{" "}
          {progress.counts.REJECTED ?? 0} rejected
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ul className="grid gap-2 sm:grid-cols-2">
          {progress.groups.map((g) => (
            <li key={g.group} className="flex items-start gap-2 rounded-lg border border-slate-200 p-3 text-sm">
              {g.covered ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-label="Covered" />
              ) : g.pending > 0 ? (
                <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-label="Pending review" />
              ) : (
                <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-label="Not yet covered" />
              )}
              <span>
                <span className="font-medium text-slate-900">{g.label}</span>
                <span className="block text-xs text-slate-600">
                  {g.covered
                    ? `${g.verified} verified${g.fresh ? ", recent" : ", update needed"}`
                    : g.pending > 0
                      ? `${g.pending} pending review`
                      : `Not yet covered (e.g. ${g.suggested_categories.slice(0, 2).join(", ")})`}
                </span>
              </span>
            </li>
          ))}
        </ul>
        <div>
          <p className="text-sm font-medium text-slate-900">Next steps</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
            {progress.next_steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button asChild size="sm">
            <Link to="/assessment">View assessment</Link>
          </Button>
          <Button asChild size="sm" variant="outline">
            <Link to="/evidence">Manage evidence</Link>
          </Button>
        </div>
        <p className="text-xs text-slate-500">
          Missing evidence lowers profile confidence only; it is never treated as negative financial behaviour.
        </p>
      </CardContent>
    </Card>
  );
}
