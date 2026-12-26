import { Navigate, Outlet, useLocation } from "react-router-dom";

import { BrandMark } from "@/components/BrandMark";
import { Spinner } from "@/components/ui/Feedback";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/features/auth/AuthProvider";
import { useNavigate } from "react-router-dom";

export function FullScreenLoader({ label = "Loading your workspace\u2026" }: { label?: string }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-5 bg-paper">
      <BrandMark size="lg" />
      <div className="flex items-center gap-2 text-[13px] text-muted">
        <Spinner />
        {label}
      </div>
    </div>
  );
}

/** Gate: only authenticated users may pass. */
export function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <FullScreenLoader />;
  if (status === "unauthenticated") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}

/** Gate: an authenticated user who lacks the role sees a polite refusal. */
export function RequirePermission({
  needs,
  children,
}: {
  needs: "write" | "admin";
  children: React.ReactNode;
}) {
  const { canWrite, isAdmin } = useAuth();
  const navigate = useNavigate();
  const allowed = needs === "admin" ? isAdmin : canWrite;

  if (allowed) return <>{children}</>;

  return (
    <div className="mx-auto max-w-md px-6 py-24 text-center">
      <h1 className="font-display text-[22px] font-semibold text-ink">You do not have access</h1>
      <p className="mt-2 text-[13px] text-muted">
        Your role in this company does not allow {needs === "admin" ? "administering settings" : "changing the books"}.
        Ask an administrator if you need this.
      </p>
      <Button className="mt-6" variant="outline" onClick={() => navigate("/")}>
        Back to dashboard
      </Button>
    </div>
  );
}
