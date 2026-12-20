import { ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";

import { Alert } from "@/components/ui/alert";
import { useAuth } from "@/context/AuthContext";

export function useHasCoreConsent(): boolean {
  const { session } = useAuth();
  return Boolean(session?.onboarding.has_active_core_consent);
}

export function ConsentRestrictionBanner() {
  const hasConsent = useHasCoreConsent();
  if (hasConsent) return null;
  return (
    <Alert variant="warning">
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
      <span>
        Core processing consent is withdrawn, so you cannot add or edit evidence right now.
        Your existing entries are kept and you can still view or withdraw them.{" "}
        <Link to="/dashboard" className="font-medium underline">
          Restore consent on your dashboard
        </Link>
        .
      </span>
    </Alert>
  );
}
