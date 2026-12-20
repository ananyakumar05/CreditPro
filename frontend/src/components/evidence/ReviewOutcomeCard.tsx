import { CheckCircle2, XCircle } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AdminReviewInfo, ReviewOutcome } from "@/types/api";
import { formatDateTime } from "@/utils/format";

export function ReviewOutcomeCard({
  review,
  title = "Administrator decision",
}: {
  review: ReviewOutcome | AdminReviewInfo;
  title?: string;
}) {
  const verified = review.decision === "VERIFIED";
  const reviewer = "reviewer_email" in review ? review.reviewer_email : null;
  return (
    <Card className={verified ? "border-emerald-200" : "border-red-200"}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          {verified ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
          ) : (
            <XCircle className="h-4 w-4 text-red-600" />
          )}
          {title}: {verified ? "Verified" : "Rejected"}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-1.5 text-sm text-slate-700">
        {review.reason_label && (
          <p>
            <span className="font-medium text-slate-900">Reason:</span> {review.reason_label}
          </p>
        )}
        {review.note && (
          <p>
            <span className="font-medium text-slate-900">{verified ? "Note" : "Explanation"}:</span> {review.note}
          </p>
        )}
        <p className="text-xs text-slate-500">
          Decided {formatDateTime(review.decided_at)} ·{" "}
          {review.evidence_basis === "DOCUMENT_SUPPORTED" ? "document-supported" : "self-declared"} at review
          {reviewer ? ` · by ${reviewer}` : ""}
        </p>
      </CardContent>
    </Card>
  );
}
