import { cn } from "@/lib/cn";

export interface BrandMarkProps {
  className?: string;
  /** "light" for dark grounds, "dark" for light grounds. */
  tone?: "light" | "dark";
  showWordmark?: boolean;
  size?: "sm" | "md" | "lg";
}

const SIZES = {
  sm: { box: "h-7 w-7 rounded-md", text: "text-[15px]" },
  md: { box: "h-8 w-8 rounded-lg", text: "text-[17px]" },
  lg: { box: "h-10 w-10 rounded-xl", text: "text-[21px]" },
};

/** The QuickFin ledger-book mark and wordmark. */
export function BrandMark({ className, tone = "dark", showWordmark = true, size = "md" }: BrandMarkProps) {
  const dims = SIZES[size];
  const isLight = tone === "light";

  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <span
        className={cn(
          "inline-flex items-center justify-center",
          dims.box,
          isLight ? "bg-paper/12 ring-1 ring-paper/25" : "bg-primary",
        )}
      >
        <svg viewBox="0 0 32 32" className="h-[62%] w-[62%]" aria-hidden>
          <g
            stroke={isLight ? "#f7f5f0" : "#f7f5f0"}
            strokeWidth={2}
            strokeLinecap="round"
            opacity={0.95}
            fill="none"
          >
            <line x1="9" y1="10" x2="23" y2="10" />
            <line x1="9" y1="16" x2="23" y2="16" />
            <line x1="9" y1="22" x2="17" y2="22" />
          </g>
          <circle cx="23" cy="22" r="2.6" fill="#c9a227" />
        </svg>
      </span>
      {showWordmark && (
        <span className={cn("font-display font-semibold tracking-tight", dims.text, isLight ? "text-paper" : "text-ink")}>
          Quick<span className="text-accent">Fin</span>
        </span>
      )}
    </div>
  );
}
