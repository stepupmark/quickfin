import { NavLink } from "react-router-dom";

import { BrandMark } from "@/components/BrandMark";
import { useAuth } from "@/features/auth/AuthProvider";
import { cn } from "@/lib/cn";

import { NAV_SECTIONS, type NavItem } from "@/app/nav";

function itemAllowed(item: NavItem, canWrite: boolean, isAdmin: boolean): boolean {
  if (!item.needs) return true;
  if (item.needs === "write") return canWrite;
  return isAdmin;
}

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const { canWrite, isAdmin } = useAuth();

  return (
    <nav className="flex h-full flex-col gap-6 overflow-y-auto px-3 py-5">
      {NAV_SECTIONS.map((section) => {
        const items = section.items.filter((item) => itemAllowed(item, canWrite, isAdmin));
        if (items.length === 0) return null;

        return (
          <div key={section.id}>
            <div className="px-2.5 pb-2 text-[10.5px] font-semibold uppercase tracking-[0.18em] text-faint">
              {section.label}
            </div>
            <ul className="flex flex-col gap-0.5">
              {items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      cn(
                        "group flex items-center gap-2.5 rounded-md px-2.5 py-[7px] text-[13px] font-medium transition-colors",
                        "[&>svg]:h-[15px] [&>svg]:w-[15px] [&>svg]:shrink-0",
                        isActive
                          ? "bg-primary text-paper shadow-card [&>svg]:text-accent"
                          : "text-ink-soft hover:bg-paper-sunk hover:text-ink [&>svg]:text-faint group-hover:[&>svg]:text-muted",
                      )
                    }
                  >
                    {item.icon}
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </nav>
  );
}

export function SidebarBrand() {
  return (
    <div className="flex h-14 shrink-0 items-center border-b border-line px-4">
      <BrandMark size="md" />
    </div>
  );
}
