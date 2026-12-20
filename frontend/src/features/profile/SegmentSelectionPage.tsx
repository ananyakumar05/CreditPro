import { ArrowRight, Building2, CheckCircle2, Sprout } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { BorrowerSegment } from "@/types/api";

export function SegmentSelectionPage() {
  const navigate = useNavigate();
  const [selected, setSelected] = useState<BorrowerSegment>("FARMER");

  function handleContinue() {
    if (selected === "FARMER") {
      navigate("/onboarding/farmer");
    } else {
      navigate("/onboarding/startup");
    }
  }

  return (
    <AppShell
      title="Select Your Borrower Segment"
      subtitle="Choose the profile structure that best matches your economic activity. CreditPro tailors evidence fields to your segment."
      stepIndicator={{ current: 2, total: 3, label: "Borrower Segment" }}
    >
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="grid gap-5 md:grid-cols-2">
          <button
            type="button"
            onClick={() => setSelected("FARMER")}
            className="text-left focus:outline-none"
          >
            <Card
              className={`h-full transition-all cursor-pointer ${
                selected === "FARMER"
                  ? "border-emerald-700 ring-2 ring-emerald-700/20 shadow-sm"
                  : "border-slate-200 hover:border-slate-300"
              }`}
            >
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-800">
                    <Sprout className="h-6 w-6" />
                  </div>
                  {selected === "FARMER" ? (
                    <Badge variant="default">
                      <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                      Selected
                    </Badge>
                  ) : (
                    <Badge variant="secondary">Agricultural</Badge>
                  )}
                </div>
                <CardTitle className="pt-2">Farmer & Agri-Producer</CardTitle>
                <CardDescription>
                  For individual farmers, tenant cultivators, and FPO-linked
                  growers building a seasonal financial profile.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <p className="font-medium text-slate-800">
                  Initial profile captures:
                </p>
                <ul className="list-disc space-y-1 pl-4">
                  <li>Farm or agricultural enterprise details & region</li>
                  <li>Primary crops & seasonal cycles (Kharif, Rabi, Zaid)</li>
                  <li>Landholding band, irrigation source & selling channel</li>
                </ul>
              </CardContent>
            </Card>
          </button>

          <button
            type="button"
            onClick={() => setSelected("STARTUP")}
            className="text-left focus:outline-none"
          >
            <Card
              className={`h-full transition-all cursor-pointer ${
                selected === "STARTUP"
                  ? "border-emerald-700 ring-2 ring-emerald-700/20 shadow-sm"
                  : "border-slate-200 hover:border-slate-300"
              }`}
            >
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-slate-800">
                    <Building2 className="h-6 w-6" />
                  </div>
                  {selected === "STARTUP" ? (
                    <Badge variant="default">
                      <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                      Selected
                    </Badge>
                  ) : (
                    <Badge variant="secondary">Business / MSME</Badge>
                  )}
                </div>
                <CardTitle className="pt-2">Startup & Early Enterprise</CardTitle>
                <CardDescription>
                  For early-stage startups and emerging businesses with limited
                  conventional credit history.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <p className="font-medium text-slate-800">
                  Initial profile captures:
                </p>
                <ul className="list-disc space-y-1 pl-4">
                  <li>Registered or operating business name, sector & region</li>
                  <li>Entity structure, Udyam / DPIIT / MCA status</li>
                  <li>Operating stage, team band & revenue model</li>
                </ul>
              </CardContent>
            </Card>
          </button>
        </div>

        <div className="flex justify-end">
          <Button size="lg" onClick={handleContinue} type="button">
            Continue to {selected === "FARMER" ? "Farmer" : "Startup"} Profile
            <ArrowRight className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </AppShell>
  );
}
