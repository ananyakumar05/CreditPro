import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  ShieldPlus,
  Users,
} from "lucide-react";

import { Link } from "react-router-dom";

import { ApiError } from "@/api/client";
import { adminApi } from "@/api/endpoints";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { AdminOverviewResponse, UserPublic } from "@/types/api";

export function AdminDashboardPage() {
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [users, setUsers] = useState<UserPublic[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const [createSuccess, setCreateSuccess] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);

  const loadAdminData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [overviewRes, usersRes] = await Promise.all([
        adminApi.getOverview(),
        adminApi.listUsers(),
      ]);
      setOverview(overviewRes);
      setUsers(usersRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load administrator overview.",
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAdminData();
  }, [loadAdminData]);

  async function handleProvisionAdmin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreateError(null);
    setCreateSuccess(null);
    setIsCreating(true);
    try {
      const created = await adminApi.provisionAdmin({
        full_name: adminName.trim(),
        email: adminEmail.trim(),
        password: adminPassword,
      });
      setCreateSuccess(`Administrator account provisioned: ${created.email}`);
      setAdminName("");
      setAdminEmail("");
      setAdminPassword("");
      await loadAdminData();
    } catch (err) {
      setCreateError(
        err instanceof ApiError
          ? err.message
          : "Unable to provision administrator account.",
      );
    } finally {
      setIsCreating(false);
    }
  }

  return (
    <AppShell
      title="Administrator Console"
      subtitle="Platform oversight, evidence verification and administrator provisioning."
    >
      <div className="space-y-6">
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        )}

        {/* KPI Summary Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Total Accounts</CardDescription>
              <CardTitle className="text-2xl tabular-nums">
                {isLoading ? "—" : (overview?.total_users ?? 0)}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              {overview?.active_users ?? 0} active ·{" "}
              {overview?.admin_count ?? 0} admin(s)
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Registered Borrowers</CardDescription>
              <CardTitle className="text-2xl tabular-nums">
                {isLoading ? "—" : (overview?.borrower_count ?? 0)}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              Public self-registration role
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Farmer Profiles</CardDescription>
              <CardTitle className="text-2xl tabular-nums">
                {isLoading ? "—" : (overview?.farmer_profiles ?? 0)}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              Onboarded agricultural profiles
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Startup Profiles</CardDescription>
              <CardTitle className="text-2xl tabular-nums">
                {isLoading ? "—" : (overview?.startup_profiles ?? 0)}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-slate-500">
              Onboarded enterprise profiles
            </CardContent>
          </Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          {/* Users Table */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Users className="h-4 w-4 text-emerald-800" />
                Platform Accounts
              </CardTitle>
              <CardDescription>
                Active identities across Borrower and Administrator roles.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <p className="py-6 text-center text-sm text-slate-500">
                  Loading accounts...
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <th className="py-2 pr-4 font-medium">Name</th>
                        <th className="py-2 pr-4 font-medium">Email</th>
                        <th className="py-2 pr-4 font-medium">Role</th>
                        <th className="py-2 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {users.map((user) => (
                        <tr key={user.id}>
                          <td className="py-2.5 pr-4 font-medium text-slate-900">
                            {user.full_name}
                            {user.is_synthetic && (
                              <Badge variant="secondary" className="ml-2">
                                Synthetic
                              </Badge>
                            )}
                          </td>
                          <td className="py-2.5 pr-4 text-slate-600">
                            {user.email}
                          </td>
                          <td className="py-2.5 pr-4">
                            <Badge
                              variant={
                                user.role === "ADMIN" ? "amber" : "secondary"
                              }
                            >
                              {user.role}
                            </Badge>
                          </td>
                          <td className="py-2.5">
                            <Badge
                              variant={
                                user.is_active ? "default" : "destructive"
                              }
                            >
                              {user.is_active ? "Active" : "Inactive"}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Authorized Admin Provisioning */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldPlus className="h-4 w-4 text-emerald-800" />
                Provision Administrator
              </CardTitle>
              <CardDescription>
                Only existing administrators can create new ADMIN accounts.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form className="space-y-3" onSubmit={handleProvisionAdmin}>
                {createError && (
                  <Alert variant="destructive">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{createError}</span>
                  </Alert>
                )}
                {createSuccess && (
                  <Alert variant="info">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-800" />
                    <span>{createSuccess}</span>
                  </Alert>
                )}

                <div className="space-y-1.5">
                  <Label htmlFor="new-admin-name">Full name</Label>
                  <Input
                    id="new-admin-name"
                    required
                    minLength={2}
                    placeholder="Administrator Name"
                    value={adminName}
                    onChange={(e) => setAdminName(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="new-admin-email">Email address</Label>
                  <Input
                    id="new-admin-email"
                    type="email"
                    required
                    placeholder="admin@example.com"
                    value={adminEmail}
                    onChange={(e) => setAdminEmail(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="new-admin-password">Strong password</Label>
                  <Input
                    id="new-admin-password"
                    type="password"
                    required
                    minLength={10}
                    placeholder="10+ chars, mixed case, digit & symbol"
                    value={adminPassword}
                    onChange={(e) => setAdminPassword(e.target.value)}
                  />
                </div>

                <Button
                  className="w-full"
                  type="submit"
                  disabled={isCreating}
                >
                  {isCreating ? "Provisioning..." : "Create Admin Account"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-base">
                <ClipboardCheck className="h-4 w-4 text-emerald-800" />
                Evidence verification
              </CardTitle>
              <div className="flex gap-2">
                <Button asChild size="sm">
                  <Link to="/admin/reviews">Open review queue</Link>
                </Button>
                <Button asChild size="sm" variant="outline">
                  <Link to="/admin/borrowers">Browse borrowers</Link>
                </Button>
              </div>
            </div>
            <CardDescription>
              Review borrower evidence and supporting documents. Decisions are final and audited.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-4">
            {[
              { label: "Pending review", value: overview?.pending_reviews },
              { label: "Borrowers waiting", value: overview?.borrowers_with_pending },
              { label: "Verified entries", value: overview?.verified_evidence },
              { label: "Rejected entries", value: overview?.rejected_evidence },
            ].map((kpi) => (
              <div key={kpi.label} className="rounded-lg border border-slate-200 p-3">
                <p className="text-xs text-slate-500">{kpi.label}</p>
                <p className="text-2xl font-semibold tabular-nums text-slate-900">
                  {isLoading ? "—" : (kpi.value ?? 0)}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
