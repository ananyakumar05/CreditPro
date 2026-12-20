import { FileCheck2, FilePen } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { EvidenceBasis, EvidenceStatus, FlowRole } from "@/types/api";

const STATUS_STYLE: Record<
  EvidenceStatus,
  { label: string; variant: "default" | "secondary" | "amber" | "destructive" | "outline" }
> = {
  PENDING: { label: "Pending review", variant: "amber" },
  VERIFIED: { label: "Verified", variant: "default" },
  REJECTED: { label: "Rejected", variant: "destructive" },
  WITHDRAWN: { label: "Withdrawn", variant: "secondary" },
};

export function EvidenceStatusBadge({ status }: { status: EvidenceStatus }) {
  const style = STATUS_STYLE[status];
  return <Badge variant={style.variant}>{style.label}</Badge>;
}

export function EvidenceBasisBadge({ basis }: { basis: EvidenceBasis }) {
  return basis === "DOCUMENT_SUPPORTED" ? (
    <Badge variant="outline" className="gap-1">
      <FileCheck2 className="h-3 w-3" /> Document-supported
    </Badge>
  ) : (
    <Badge variant="outline" className="gap-1">
      <FilePen className="h-3 w-3" /> Self-declared
    </Badge>
  );
}

export const FLOW_ROLE_LABELS: Record<FlowRole, string> = {
  CASH_INFLOW: "Income",
  CASH_OUTFLOW: "Spending",
  OBLIGATION: "Recurring obligation",
  REPAYMENT: "Loan repayment",
  ACTIVITY: "Activity (not counted as income)",
  SUMMARY: "Summary (not added to totals)",
};

/** Short labels for compact badges (category picker cards). */
export const FLOW_ROLE_SHORT_LABELS: Record<FlowRole, string> = {
  CASH_INFLOW: "Income",
  CASH_OUTFLOW: "Spending",
  OBLIGATION: "Obligation",
  REPAYMENT: "Repayment",
  ACTIVITY: "Activity",
  SUMMARY: "Summary",
};

export const STATUS_EXPLANATIONS: Record<EvidenceStatus, string> = {
  PENDING:
    "Waiting for an administrator to review it. You can still edit or withdraw it. Pending evidence does not affect any financial figures.",
  VERIFIED:
    "An administrator verified this entry. It is locked and can count in your assessment.",
  REJECTED:
    "An administrator rejected this entry. It is locked and does not count. You will be able to resubmit a corrected version.",
  WITHDRAWN: "You withdrew this entry. It is kept in your history but does not count.",
};

export const BASIS_EXPLANATION =
  "Self-declared entries have no supporting document. They can still be verified, but count for less towards profile confidence than document-supported entries. Document upload arrives in the next module.";
