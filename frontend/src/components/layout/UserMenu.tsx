import { KeyRound, LogOut, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/Badge";
import { ConfirmDialog } from "@/components/ui/Dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/DropdownMenu";
import { useAuth } from "@/features/auth/AuthProvider";
import { roleLabel, ROLE_DESCRIPTIONS, type Role } from "@/lib/permissions";

export function UserMenu() {
  const { user, role, logout } = useAuth();
  const navigate = useNavigate();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  const displayName = user?.full_name?.trim() || user?.email || "Account";

  async function handleLogout() {
    setSigningOut(true);
    try {
      await logout();
    } finally {
      setSigningOut(false);
      setConfirmOpen(false);
    }
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          aria-label="Account menu"
          className="flex items-center gap-2 rounded-md border border-line bg-surface px-2 py-1.5 transition-colors hover:border-line-strong focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/10"
        >
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-paper-sunk text-[11px] font-semibold text-ink-soft">
            {displayName.charAt(0).toUpperCase()}
          </span>
          <span className="hidden max-w-[9rem] truncate text-[13px] font-medium text-ink sm:block">
            {displayName}
          </span>
        </DropdownMenuTrigger>

        <DropdownMenuContent className="w-64">
          <DropdownMenuLabel>Signed in as</DropdownMenuLabel>
          <div className="px-2.5 pb-2">
            <div className="truncate text-[13px] font-medium text-ink">{displayName}</div>
            <div className="truncate text-[11px] text-faint">{user?.email}</div>
          </div>

          <DropdownMenuSeparator />
          <div className="px-2.5 py-2">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-3.5 w-3.5 text-accent" />
              <span className="text-[12px] font-medium text-ink-soft">
                {role ? roleLabel(role) : "No role"}
              </span>
            </div>
            {role && (
              <p className="mt-1 text-[11px] leading-snug text-faint">
                {ROLE_DESCRIPTIONS[role as Role]}
              </p>
            )}
          </div>

          <DropdownMenuSeparator />
          <DropdownMenuItem icon={<KeyRound />} onSelect={() => navigate("/account/change-password")}>
            Change password
          </DropdownMenuItem>
          <DropdownMenuItem
            icon={<LogOut />}
            destructive
            onSelect={(event) => {
              event.preventDefault();
              setConfirmOpen(true);
            }}
          >
            Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <ConfirmDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Sign out?"
        description="Your session will be ended on this device. Cached books are cleared."
        confirmLabel="Sign out"
        tone="danger"
        loading={signingOut}
        onConfirm={handleLogout}
      />
    </>
  );
}
