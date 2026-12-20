import type { ReactNode } from "react";
import { LogOut, ShieldCheck } from "lucide-react";
import { NavLink, useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";

export function AppShell({
  title,
  subtitle,
  stepIndicator,
  children,
}: {
  title: string;
  subtitle?: string;
  stepIndicator?: { current: number; total: number; label: string };
  children: ReactNode;
}) {
  const { session, logout } = useAuth();
  const navigate = useNavigate();

  const navItems =
    session?.user.role === "ADMIN"
      ? [
          { to: "/admin", label: "Overview" },
          { to: "/admin/reviews", label: "Review queue" },
          { to: "/admin/borrowers", label: "Borrowers" },
        ]
      : session?.user.role === "BORROWER" && session.onboarding.has_borrower_profile
        ? [
            { to: "/dashboard", label: "Dashboard" },
            { to: "/evidence", label: "Evidence" },
            { to: "/assessment", label: "Assessment" },
            { to: "/profile", label: "Profile" },
          ]
        : [];

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-800 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-semibold tracking-tight text-slate-900">
                  CreditPro
                </span>
                {session && (
                  <Badge
                    variant={
                      session.user.role === "ADMIN" ? "amber" : "default"
                    }
                  >
                    {session.user.role}
                  </Badge>
                )}
              </div>
              <p className="hidden text-xs text-slate-500 sm:block">
                Alternative Creditworthiness Profile Platform
              </p>
            </div>
          </div>

          {navItems.length > 0 && (
            <nav className="hidden items-center gap-1 md:flex" aria-label="Main navigation">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/dashboard" || item.to === "/admin"}
                  className={({ isActive }) =>
                    `rounded-md px-3 py-1.5 text-sm font-medium ${
                      isActive
                        ? "bg-emerald-50 text-emerald-900"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          )}

          {session && (
            <div className="flex items-center gap-3">
              <div className="hidden text-right sm:block">
                <p className="text-sm font-medium text-slate-800">
                  {session.user.full_name}
                </p>
                <p className="text-xs text-slate-500">{session.user.email}</p>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={handleLogout}
                type="button"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </Button>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-1">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              {title}
            </h1>
            {subtitle && (
              <p className="text-sm text-slate-600">{subtitle}</p>
            )}
          </div>

          {stepIndicator && (
            <div className="flex flex-col items-start gap-1.5 sm:items-end">
              <span className="text-xs font-semibold uppercase tracking-wider text-emerald-800">
                Step {stepIndicator.current} of {stepIndicator.total} ·{" "}
                {stepIndicator.label}
              </span>
              <div className="flex gap-1.5">
                {Array.from({ length: stepIndicator.total }, (_, idx) => (
                  <span
                    key={idx}
                    className={`h-1.5 w-10 rounded-full ${
                      idx + 1 <= stepIndicator.current
                        ? "bg-emerald-800"
                        : "bg-slate-200"
                    }`}
                  />
                ))}
              </div>
            </div>
          )}
        </div>

        {children}
      </main>

      <footer className="border-t border-slate-200 bg-white py-4">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 text-xs text-slate-500 sm:flex-row sm:px-6">
          <span>
            CreditPro is not a lender and does not approve loans or guarantee
            loan approval.
          </span>
          <span>Pre-ML MVP · Rule-based, not a validated credit score</span>
        </div>
      </footer>
    </div>
  );
}
