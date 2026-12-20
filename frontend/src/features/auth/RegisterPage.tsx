import { useMemo, useState, type FormEvent } from "react";
import { AlertCircle, ArrowRight, CheckCircle2, Circle } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { AuthShell } from "@/components/layout/AuthShell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { getDefaultRouteForSession } from "@/routes/RouteGuards";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const passwordChecks = useMemo(
    () => [
      { label: "10–128 characters", ok: password.length >= 10 && password.length <= 128 },
      { label: "Uppercase letter (A–Z)", ok: /[A-Z]/.test(password) },
      { label: "Lowercase letter (a–z)", ok: /[a-z]/.test(password) },
      { label: "Number (0–9)", ok: /[0-9]/.test(password) },
      { label: "Special character (!@#$...)", ok: /[^A-Za-z0-9]/.test(password) },
    ],
    [password],
  );

  const allChecksPass = passwordChecks.every((item) => item.ok);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!allChecksPass) {
      setError("Please satisfy all password security requirements.");
      return;
    }

    setIsSubmitting(true);
    try {
      const session = await register(fullName.trim(), email.trim(), password);
      navigate(getDefaultRouteForSession(session), { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Registration failed. Please check your details and try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AuthShell
      title="Create your borrower account"
      subtitle="Start building an evidence-backed creditworthiness profile for your farm or startup."
    >
      <Card>
        <CardContent className="pt-6">
          <form className="space-y-4" onSubmit={handleSubmit}>
            {error && (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </Alert>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="reg-name">Full name</Label>
              <Input
                id="reg-name"
                type="text"
                autoComplete="name"
                required
                minLength={2}
                maxLength={150}
                placeholder="e.g., Asha Deshmukh"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="reg-email">Email address</Label>
              <Input
                id="reg-email"
                type="email"
                autoComplete="email"
                required
                placeholder="name@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="reg-password">Password</Label>
              <Input
                id="reg-password"
                type="password"
                autoComplete="new-password"
                required
                placeholder="Create a strong password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />

              <div className="mt-2 grid grid-cols-1 gap-1.5 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:grid-cols-2">
                {passwordChecks.map((rule) => (
                  <div
                    key={rule.label}
                    className={`flex items-center gap-1.5 text-xs ${
                      rule.ok ? "text-emerald-800" : "text-slate-500"
                    }`}
                  >
                    {rule.ok ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    ) : (
                      <Circle className="h-3.5 w-3.5 shrink-0" />
                    )}
                    <span>{rule.label}</span>
                  </div>
                ))}
              </div>
            </div>

            <p className="text-xs text-slate-500">
              Public registration provisions a <strong>Borrower</strong> account.
              Administrator accounts are provisioned separately by authorized
              administrators.
            </p>

            <Button className="w-full" type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Creating account..." : "Continue to consent"}
              {!isSubmitting && <ArrowRight className="h-4 w-4" />}
            </Button>
          </form>
        </CardContent>
      </Card>

      <p className="text-center text-sm text-slate-600">
        Already registered?{" "}
        <Link
          to="/login"
          className="font-medium text-emerald-800 hover:underline"
        >
          Sign in
        </Link>
      </p>
    </AuthShell>
  );
}
