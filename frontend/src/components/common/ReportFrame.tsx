import { Printer } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";

export interface ReportFrameProps {
  eyebrow: string;
  title: string;
  description?: ReactNode;
  /** The filter bar, rendered under the masthead. */
  toolbar?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}

/**
 * Every report shares one frame: an editorial masthead, a filter bar, a print
 * affordance, then the numbers. Printing only the report body is handled by the
 * `print:hidden` on the header and the `print-*` utilities on the paper.
 */
export function ReportFrame({ eyebrow, title, description, toolbar, actions, children }: ReportFrameProps) {
  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <div className="print:hidden">
        <PageHeader
          eyebrow={eyebrow}
          title={title}
          description={description}
          toolbar={toolbar}
          actions={
            <>
              {actions}
              <Button
                variant="outline"
                size="sm"
                leftIcon={<Printer />}
                onClick={() => window.print()}
                title="Print this report"
              >
                Print
              </Button>
            </>
          }
        />
      </div>
      {children}
    </div>
  );
}
