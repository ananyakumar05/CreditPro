import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Search } from "lucide-react";
import { Link } from "react-router-dom";

import { ApiError } from "@/api/client";
import { verificationApi } from "@/api/endpoints";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { BorrowerListItem, Page } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const PAGE_SIZE = 25;

export function AdminBorrowersPage() {
  const [page, setPage] = useState<Page<BorrowerListItem> | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [segment, setSegment] = useState("");
  const [pending, setPending] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(null);
    verificationApi
      .borrowers({
        search,
        segment,
        has_pending: pending === "" ? undefined : pending === "yes",
        limit: PAGE_SIZE,
        offset,
      })
      .then(setPage)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load borrowers."));
  }, [search, segment, pending, offset]);

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setOffset(0);
    setSearch(searchInput.trim());
  }

  return (
    <AppShell title="Borrowers" subtitle="Search borrower profiles and open their evidence, consent and assessment.">
      <div className="space-y-5">
        <div className="flex flex-wrap items-end gap-3">
          <form className="flex gap-2" onSubmit={handleSearch}>
            <div className="w-72">
              <label className="text-xs font-medium text-slate-600" htmlFor="borrower-search">
                Search
              </label>
              <Input
                id="borrower-search"
                value={searchInput}
                maxLength={100}
                placeholder="Name, email, entity or district"
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <Button type="submit" variant="outline" className="self-end">
              <Search className="h-4 w-4" /> Search
            </Button>
          </form>
          <div className="w-40">
            <label className="text-xs font-medium text-slate-600" htmlFor="borrower-segment">
              Segment
            </label>
            <Select
              id="borrower-segment"
              value={segment}
              onChange={(e) => {
                setSegment(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All</option>
              <option value="FARMER">Farmers</option>
              <option value="STARTUP">Startups</option>
            </Select>
          </div>
          <div className="w-48">
            <label className="text-xs font-medium text-slate-600" htmlFor="borrower-pending">
              Pending evidence
            </label>
            <Select
              id="borrower-pending"
              value={pending}
              onChange={(e) => {
                setPending(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">Any</option>
              <option value="yes">Has pending</option>
              <option value="no">No pending</option>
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
            <CardContent className="py-10 text-center text-sm text-slate-600">No borrowers match.</CardContent>
          </Card>
        ) : (
          page && (
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Borrower</th>
                    <th className="px-4 py-3">Region</th>
                    <th className="px-4 py-3">Evidence</th>
                    <th className="px-4 py-3">Last submission</th>
                    <th className="px-4 py-3">Consent</th>
                  </tr>
                </thead>
                <tbody>
                  {page.items.map(({ borrower, counts, last_submitted_at }) => (
                    <tr key={borrower.profile_id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <Link
                          to={`/admin/borrowers/${borrower.profile_id}`}
                          className="font-medium text-emerald-800 hover:underline"
                        >
                          {borrower.entity_name}
                        </Link>
                        <div className="text-xs text-slate-500">
                          {borrower.segment === "FARMER" ? "Farmer" : "Startup"} · {borrower.full_name} · {borrower.email}
                        </div>
                        {borrower.is_synthetic && (
                          <Badge variant="secondary" className="mt-1">
                            Synthetic
                          </Badge>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {[borrower.district, borrower.state].filter(Boolean).join(", ") || "—"}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        <span className="font-semibold text-amber-800">{counts.PENDING} pending</span> ·{" "}
                        {counts.VERIFIED} verified · {counts.REJECTED} rejected
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {last_submitted_at ? formatDateTime(last_submitted_at) : "—"}
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant={borrower.consent_active ? "default" : "amber"}>
                          {borrower.consent_active ? "Active" : "Withdrawn"}
                        </Badge>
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
