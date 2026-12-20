import { useEffect, useState } from "react";
import { AlertCircle, PauseCircle } from "lucide-react";
import { Link } from "react-router-dom";

import { ApiError } from "@/api/client";
import { verificationApi } from "@/api/endpoints";
import { EvidenceBasisBadge, FLOW_ROLE_LABELS } from "@/components/evidence/EvidenceBadges";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import type { CategorySpec, Page, QueueItem } from "@/types/api";
import { formatDateTime, formatINR, formatPeriod } from "@/utils/format";

const PAGE_SIZE = 25;

export function AdminReviewQueuePage() {
  const [page, setPage] = useState<Page<QueueItem> | null>(null);
  const [categories, setCategories] = useState<CategorySpec[]>([]);
  const [segment, setSegment] = useState("");
  const [category, setCategory] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    verificationApi.categories().then(setCategories).catch(() => setCategories([]));
  }, []);

  useEffect(() => {
    setError(null);
    verificationApi
      .reviewQueue({ segment, category, limit: PAGE_SIZE, offset })
      .then(setPage)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load the review queue."));
  }, [segment, category, offset]);

  return (
    <AppShell
      title="Review Queue"
      subtitle="Pending evidence, oldest first. Decisions are final and recorded in the audit trail."
    >
      <div className="space-y-5">
        <div className="flex flex-wrap gap-3">
          <div className="w-44">
            <label className="text-xs font-medium text-slate-600" htmlFor="queue-segment">
              Segment
            </label>
            <Select
              id="queue-segment"
              value={segment}
              onChange={(e) => {
                setSegment(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All segments</option>
              <option value="FARMER">Farmers</option>
              <option value="STARTUP">Startups</option>
            </Select>
          </div>
          <div className="w-64">
            <label className="text-xs font-medium text-slate-600" htmlFor="queue-category">
              Category
            </label>
            <Select
              id="queue-category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All categories</option>
              {categories.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.label}
                </option>
              ))}
            </Select>
          </div>
        </div>

        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {page && page.items.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-slate-600">
              No pending evidence {segment || category ? "matches these filters" : "to review"}.
            </CardContent>
          </Card>
        ) : (
          page && (
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Submitted</th>
                    <th className="px-4 py-3">Borrower</th>
                    <th className="px-4 py-3">Entry</th>
                    <th className="px-4 py-3 text-right">Amount</th>
                    <th className="px-4 py-3">Basis</th>
                    <th className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody>
                  {page.items.map((item) => (
                    <tr key={item.evidence_id} className="border-b border-slate-100 last:border-0">
                      <td className="px-4 py-3 text-slate-600">{formatDateTime(item.submitted_at)}</td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{item.borrower.entity_name}</div>
                        <div className="text-xs text-slate-500">
                          {item.borrower.segment === "FARMER" ? "Farmer" : "Startup"} · {item.borrower.full_name}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{item.title}</div>
                        <div className="text-xs text-slate-500">
                          {item.category_label} · {FLOW_ROLE_LABELS[item.flow_role]} ·{" "}
                          {formatPeriod(item.period_start, item.period_end)}
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {item.is_resubmission && <Badge variant="outline">Resubmission</Badge>}
                          {item.review_paused && (
                            <Badge variant="amber" className="gap-1">
                              <PauseCircle className="h-3 w-3" /> Review paused (consent withdrawn)
                            </Badge>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">{formatINR(item.amount)}</td>
                      <td className="px-4 py-3">
                        <EvidenceBasisBadge basis={item.evidence_basis} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button asChild size="sm" variant={item.review_paused ? "outline" : "default"}>
                          <Link to={`/admin/evidence/${item.evidence_id}`}>Review</Link>
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {page && page.total > PAGE_SIZE && (
          <div className="flex items-center justify-between text-sm text-slate-600">
            <span>
              {offset + 1}–{Math.min(offset + PAGE_SIZE, page.total)} of {page.total}
            </span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={offset + PAGE_SIZE >= page.total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
