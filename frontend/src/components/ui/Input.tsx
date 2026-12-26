import { forwardRef, type InputHTMLAttributes, type TextareaHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

const BASE =
  "w-full rounded-md border border-line bg-surface px-3 text-sm text-ink placeholder:text-faint " +
  "transition-colors duration-150 hover:border-line-strong " +
  "focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/10 " +
  "disabled:cursor-not-allowed disabled:bg-paper-sunk disabled:text-muted " +
  "aria-[invalid=true]:border-danger aria-[invalid=true]:focus:ring-danger/15";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className, type = "text", ...props }, ref) {
    return (
      <input
        ref={ref}
        type={type}
        className={cn(BASE, "h-9", type === "date" && "font-mono text-[13px]", className)}
        {...props}
      />
    );
  },
);

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className, rows = 3, ...props }, ref) {
    return <textarea ref={ref} rows={rows} className={cn(BASE, "py-2 leading-relaxed", className)} {...props} />;
  },
);
