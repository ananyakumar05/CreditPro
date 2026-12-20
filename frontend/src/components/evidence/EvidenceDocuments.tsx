import { useRef, useState, type ChangeEvent } from "react";
import { AlertCircle, Download, FileText, Image as ImageIcon, Lock, Trash2, Upload } from "lucide-react";

import { ApiError } from "@/api/client";
import { evidenceApi } from "@/api/endpoints";
import { BASIS_EXPLANATION } from "@/components/evidence/EvidenceBadges";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DocumentResponse, EvidenceResponse } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const MAX_FILES = 3;
const MAX_BYTES = 5 * 1024 * 1024;
const ACCEPT = ".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg";
const ALLOWED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];

function formatSize(bytes: number): string {
  return bytes >= 1024 * 1024
    ? `${(bytes / (1024 * 1024)).toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export function EvidenceDocuments({
  record,
  canUpload,
  onChanged,
}: {
  record: EvidenceResponse;
  canUpload: boolean;
  onChanged: () => Promise<void>;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const documents: DocumentResponse[] = record.documents ?? [];
  const isPending = record.status === "PENDING";
  const slotsLeft = MAX_FILES - documents.length;

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(null);
    setNotice(null);
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      setError("Only PDF, PNG and JPG files are accepted.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setError("The file is larger than 5 MB.");
      return;
    }
    setBusy(true);
    try {
      const uploaded = await evidenceApi.uploadDocument(record.id, file);
      setNotice(
        uploaded.possible_duplicate
          ? "Uploaded. Note: the same file is already attached to another of your entries."
          : "Uploaded and stored encrypted.",
      );
      await onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(doc: DocumentResponse) {
    if (!window.confirm(`Remove "${doc.original_filename}" from this entry?`)) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await evidenceApi.deleteDocument(record.id, doc.id);
      await onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove the document.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Lock className="h-4 w-4 text-emerald-800" />
          Supporting documents ({documents.length}/{MAX_FILES})
        </CardTitle>
        <CardDescription>
          {BASIS_EXPLANATION} Files are stored encrypted and can only be opened by you and
          CreditPro administrators. PDF, PNG or JPG, up to 5 MB each.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}
        {notice && <Alert variant="info">{notice}</Alert>}

        {documents.length === 0 ? (
          <p className="text-sm text-slate-600">No documents attached. This entry is self-declared.</p>
        ) : (
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {documents.map((doc) => (
              <li key={doc.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
                <div className="flex min-w-0 items-center gap-2">
                  {doc.content_type === "application/pdf" ? (
                    <FileText className="h-4 w-4 shrink-0 text-slate-500" />
                  ) : (
                    <ImageIcon className="h-4 w-4 shrink-0 text-slate-500" />
                  )}
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900">{doc.original_filename}</p>
                    <p className="text-xs text-slate-500">
                      {formatSize(doc.size_bytes)} · uploaded {formatDateTime(doc.uploaded_at)}
                    </p>
                  </div>
                </div>
                <div className="flex gap-2">
                  <Button asChild variant="outline" size="sm">
                    <a href={evidenceApi.documentDownloadUrl(record.id, doc.id)} download>
                      <Download className="h-3.5 w-3.5" /> Download
                    </a>
                  </Button>
                  {isPending && (
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={busy}
                      onClick={() => handleDelete(doc)}
                      aria-label={`Remove ${doc.original_filename}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Remove
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}

        {isPending && slotsLeft > 0 && (
          <div>
            <input
              ref={inputRef}
              type="file"
              accept={ACCEPT}
              className="hidden"
              onChange={handleFile}
              data-testid="document-input"
            />
            <Button
              variant="secondary"
              disabled={!canUpload || busy}
              onClick={() => inputRef.current?.click()}
            >
              <Upload className="h-4 w-4" />
              {busy ? "Uploading…" : "Attach a document"}
            </Button>
            {!canUpload && (
              <p className="mt-1 text-xs text-slate-500">Restore core consent to attach documents.</p>
            )}
          </div>
        )}
        {!isPending && (
          <p className="text-xs text-slate-500">
            This entry is {record.status.toLowerCase()}, so its documents can no longer be changed.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
