import { toast as sonnerToast, Toaster as SonnerToaster } from "sonner";

/**
 * Toasts for transient feedback. Errors surface the server's `code`/`message`
 * from the error envelope, so the wording always matches the backend.
 */
export const toast = {
  success(message: string, description?: string) {
    sonnerToast.success(message, { description });
  },
  error(message: string, description?: string) {
    sonnerToast.error(message, { description });
  },
  info(message: string, description?: string) {
    sonnerToast(message, { description });
  },
  message(message: string, description?: string) {
    sonnerToast(message, { description });
  },
};

export function Toaster() {
  return (
    <SonnerToaster
      position="bottom-right"
      gap={10}
      offset={20}
      closeButton
      toastOptions={{
        classNames: {
          toast:
            "group rounded-md border border-line bg-surface text-ink shadow-pop font-sans text-[13px] px-3.5 py-3",
          title: "font-medium text-ink",
          description: "text-muted text-[12.5px]",
          actionButton: "bg-primary text-white rounded-sm px-2 py-1 text-[12px]",
          cancelButton: "bg-paper-sunk text-muted rounded-sm px-2 py-1 text-[12px]",
          success: "[&_[data-icon]]:text-success",
          error: "[&_[data-icon]]:text-danger",
          closeButton: "border-line bg-surface text-muted hover:text-ink",
        },
      }}
    />
  );
}
