import { Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import { IconButton } from "@/components/ui/Button";

import { OrgSwitcher } from "./OrgSwitcher";
import { SidebarBrand, SidebarNav } from "./Sidebar";
import { UserMenu } from "./UserMenu";

/**
 * The authenticated frame: a persistent ledger spine on the left, the working
 * surface on the right. On narrow screens the spine becomes a drawer.
 */
export function AppShell() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const location = useLocation();

  // Close the drawer whenever the route changes.
  useEffect(() => {
    setDrawerOpen(false);
  }, [location.pathname]);

  return (
    <div className="flex min-h-screen bg-paper">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-line bg-surface lg:flex">
        <SidebarBrand />
        <SidebarNav />
        <div className="mt-auto border-t border-line px-4 py-3 text-[11px] leading-relaxed text-faint">
          Double-entry core · GST-ready
        </div>
      </aside>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="absolute inset-0 bg-ink/40 backdrop-blur-[2px] animate-fade-in"
            onClick={() => setDrawerOpen(false)}
            aria-hidden
          />
          <div className="absolute left-0 top-0 flex h-full w-72 flex-col border-r border-line bg-surface shadow-pop animate-fade-in">
            <div className="flex items-center justify-between border-b border-line pr-2">
              <SidebarBrand />
              <IconButton label="Close navigation" onClick={() => setDrawerOpen(false)}>
                <X />
              </IconButton>
            </div>
            <SidebarNav onNavigate={() => setDrawerOpen(false)} />
          </div>
        </div>
      )}

      {/* Working surface */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-line bg-paper/85 px-3 backdrop-blur sm:px-5">
          <IconButton
            label="Open navigation"
            className="lg:hidden"
            onClick={() => setDrawerOpen(true)}
          >
            <Menu />
          </IconButton>

          <OrgSwitcher />

          <div className="ml-auto flex items-center gap-2">
            <UserMenu />
          </div>
        </header>

        <main className="flex-1 px-3 py-6 sm:px-5 lg:px-8 lg:py-8">
          <div className="mx-auto w-full max-w-[1400px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
