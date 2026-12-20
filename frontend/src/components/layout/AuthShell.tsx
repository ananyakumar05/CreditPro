import type { ReactNode } from "react";
import { ShieldCheck, Sprout, Building2, LockKeyhole } from "lucide-react";

export function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-slate-50 lg:grid lg:grid-cols-12">
      {/* Left Brand Panel */}
      <aside className="hidden bg-emerald-950 text-white lg:col-span-5 lg:flex lg:flex-col lg:justify-between lg:p-10">
        <div className="space-y-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-700/60 ring-1 ring-emerald-500/40">
              <ShieldCheck className="h-5 w-5 text-emerald-200" />
            </div>
            <div>
              <span className="text-lg font-semibold tracking-tight">
                CreditPro
              </span>
              <p className="text-xs text-emerald-300/80">
                Alternative Creditworthiness Profile Platform
              </p>
            </div>
          </div>

          <div className="space-y-4 pt-6">
            <h1 className="text-3xl font-semibold leading-snug tracking-tight text-white">
              Transparent financial profiles built from real economic activity.
            </h1>
            <p className="text-sm leading-relaxed text-emerald-100/80">
              Designed for Indian farmers and early-stage startups with limited
              conventional credit history. Build verifiable evidence over time
              with explicit consent and full control over your records.
            </p>
          </div>

          <div className="grid gap-4 pt-4">
            <div className="flex items-start gap-3 rounded-xl border border-emerald-800/70 bg-emerald-900/40 p-4">
              <Sprout className="mt-0.5 h-5 w-5 shrink-0 text-emerald-300" />
              <div>
                <p className="text-sm font-medium text-white">
                  Agricultural & Seasonal Profiles
                </p>
                <p className="text-xs text-emerald-200/75">
                  Structured onboarding for crop cycles, input costs, and
                  produce sales.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 rounded-xl border border-emerald-800/70 bg-emerald-900/40 p-4">
              <Building2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-300" />
              <div>
                <p className="text-sm font-medium text-white">
                  Startup & MSME Readiness
                </p>
                <p className="text-xs text-emerald-200/75">
                  Capture sector, registration stage, and operating cadence
                  transparently.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 rounded-xl border border-emerald-800/70 bg-emerald-900/40 p-4">
              <LockKeyhole className="mt-0.5 h-5 w-5 shrink-0 text-emerald-300" />
              <div>
                <p className="text-sm font-medium text-white">
                  Consent-First Architecture
                </p>
                <p className="text-xs text-emerald-200/75">
                  Explicit consent before collection, and declining optional
                  sharing never penalizes your profile.
                </p>
              </div>
            </div>
          </div>
        </div>

        <p className="border-t border-emerald-800/80 pt-6 text-xs leading-relaxed text-emerald-200/70">
          Regulatory Disclosure: CreditPro is an alternative financial profile
          platform, not a bank or NBFC. CreditPro does not lend money, approve
          loans, or guarantee credit approval.
        </p>
      </aside>

      {/* Right Form Panel */}
      <main className="flex min-h-screen flex-col justify-between px-4 py-8 sm:px-8 lg:col-span-7 lg:px-16 lg:py-12">
        <div className="flex items-center justify-between lg:hidden">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-800" />
            <span className="font-semibold text-slate-900">CreditPro</span>
          </div>
          <span className="text-xs font-medium text-slate-500">
            Profile Platform
          </span>
        </div>

        <div className="mx-auto my-auto w-full max-w-md space-y-6 py-8">
          <div className="space-y-1.5">
            <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
              {title}
            </h2>
            <p className="text-sm text-slate-600">{subtitle}</p>
          </div>

          {children}
        </div>

        <p className="mx-auto w-full max-w-md text-center text-xs text-slate-500">
          CreditPro is not a lender and does not issue or guarantee loans.
        </p>
      </main>
    </div>
  );
}
