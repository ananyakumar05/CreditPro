import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { SnapshotSummary } from "@/types/api";
import { formatDateTime } from "@/utils/format";

export function SnapshotHistory({
  snapshots,
  selectedId,
  onSelect,
}: {
  snapshots: SnapshotSummary[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Assessment history</CardTitle>
        <CardDescription>
          A dated snapshot is saved whenever an administrator's decision changes the result. The live view can
          differ because time passing affects how recent your evidence is.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-1">
        <button
          type="button"
          onClick={() => onSelect(null)}
          className={`w-full rounded-md px-3 py-2 text-left text-sm ${selectedId === null ? "bg-emerald-50 font-medium text-emerald-900" : "hover:bg-slate-50"}`}
        >
          Live (today)
        </button>
        {snapshots.length === 0 && <p className="px-3 py-2 text-xs text-slate-500">No snapshots yet.</p>}
        {snapshots.map((s) => (
          <button
            type="button"
            key={s.id}
            onClick={() => onSelect(s.id)}
            className={`flex w-full items-center justify-between gap-2 rounded-md px-3 py-2 text-left text-sm ${selectedId === s.id ? "bg-emerald-50 font-medium text-emerald-900" : "hover:bg-slate-50"}`}
          >
            <span>{formatDateTime(s.created_at)}</span>
            <span className="flex gap-1">
              <Badge variant="outline">Confidence {s.profile_confidence_band.toLowerCase()}</Badge>
              <Badge variant="outline">
                {s.financial_activity_status === "AVAILABLE" ? "Activity available" : "Activity: not enough"}
              </Badge>
            </span>
          </button>
        ))}
      </CardContent>
    </Card>
  );
}
