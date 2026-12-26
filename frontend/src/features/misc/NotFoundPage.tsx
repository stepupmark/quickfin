import { useNavigate } from "react-router-dom";

import { BrandMark } from "@/components/BrandMark";
import { Button } from "@/components/ui/Button";

export default function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 bg-paper px-6 text-center">
      <BrandMark size="lg" />
      <div>
        <div className="font-display text-[64px] font-semibold leading-none text-primary">404</div>
        <h1 className="mt-3 font-display text-[22px] font-semibold text-ink">This page is not on the books.</h1>
        <p className="mx-auto mt-2 max-w-sm text-[13px] text-muted">
          The link you followed does not point anywhere in QuickFin.
        </p>
      </div>
      <Button variant="primary" onClick={() => navigate("/")}>
        Back to the dashboard
      </Button>
    </div>
  );
}
