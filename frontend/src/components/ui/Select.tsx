import * as SelectPrimitive from "@radix-ui/react-select";
import { Check, ChevronDown } from "lucide-react";
import { forwardRef } from "react";

import { cn } from "@/lib/cn";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps {
  value?: string | null;
  onValueChange?: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
  /** Rendered when the value matches no option (Radix shows a blank otherwise). */
  emptyLabel?: string;
  "aria-invalid"?: boolean;
  "aria-label"?: string;
}

/**
 * A styled Radix select. Options can be long lists (e.g. the chart of accounts),
 * so the trigger scrolls the viewport button into view on open.
 */
export function Select({
  value,
  onValueChange,
  options,
  placeholder = "Select\u2026",
  disabled,
  id,
  className,
  emptyLabel,
  ...aria
}: SelectProps) {
  const stringValue = value ?? undefined;
  const hasValue = stringValue !== undefined && options.some((o) => o.value === stringValue);

  return (
    <SelectPrimitive.Root
      value={hasValue ? stringValue : undefined}
      onValueChange={onValueChange}
      disabled={disabled}
    >
      <SelectPrimitive.Trigger
        id={id}
        aria-invalid={aria["aria-invalid"]}
        aria-label={aria["aria-label"]}
        className={cn(
          "flex h-9 w-full items-center justify-between gap-2 rounded-md border border-line bg-surface px-3 text-left text-sm",
          "transition-colors duration-150 hover:border-line-strong",
          "data-[state=open]:border-primary data-[state=open]:ring-4 data-[state=open]:ring-primary/10",
          "focus:outline-none focus-visible:border-primary focus-visible:ring-4 focus-visible:ring-primary/10",
          "disabled:cursor-not-allowed disabled:bg-paper-sunk disabled:text-muted",
          "aria-[invalid=true]:border-danger",
          className,
        )}
      >
        <SelectPrimitive.Value placeholder={<span className="text-faint">{emptyLabel ?? placeholder}</span>} />
        <SelectPrimitive.Icon asChild>
          <ChevronDown className="h-4 w-4 shrink-0 text-faint" />
        </SelectPrimitive.Icon>
      </SelectPrimitive.Trigger>

      <SelectPrimitive.Portal>
        <SelectPrimitive.Content
          position="popper"
          sideOffset={4}
          className={cn(
            "z-50 max-h-72 min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-md border border-line",
            "bg-surface shadow-pop",
            "data-[state=open]:animate-scale-in",
          )}
        >
          <SelectPrimitive.Viewport className="max-h-72 overflow-y-auto p-1">
            {options.length === 0 && (
              <div className="px-2 py-3 text-center text-[13px] text-faint">No options</div>
            )}
            {options.map((option) => (
              <SelectPrimitive.Item
                key={option.value}
                value={option.value}
                disabled={option.disabled}
                className={cn(
                  "relative flex cursor-default select-none items-center rounded-sm py-1.5 pl-2 pr-8 text-sm text-ink-soft outline-none",
                  "data-[highlighted]:bg-primary-soft data-[highlighted]:text-primary",
                  "data-[disabled]:pointer-events-none data-[disabled]:opacity-50",
                )}
              >
                <SelectPrimitive.ItemText>{option.label}</SelectPrimitive.ItemText>
                <SelectPrimitive.ItemIndicator className="absolute right-2">
                  <Check className="h-3.5 w-3.5 text-primary" />
                </SelectPrimitive.ItemIndicator>
              </SelectPrimitive.Item>
            ))}
          </SelectPrimitive.Viewport>
        </SelectPrimitive.Content>
      </SelectPrimitive.Portal>
    </SelectPrimitive.Root>
  );
}

/** Grouping label inside a Select's list. */
export const SelectGroup = SelectPrimitive.Group;

export const SelectSeparator = forwardRef<HTMLDivElement, SelectPrimitive.SelectSeparatorProps>(
  function SelectSeparator({ className, ...props }, ref) {
    return <SelectPrimitive.Separator ref={ref} className={cn("-mx-1 my-1 h-px bg-line", className)} {...props} />;
  },
);
