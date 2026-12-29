import { humanStatus } from "../../api/client";

const STYLE_MAP: Record<string, string> = {
  REQUESTS_OPEN: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  OFFER_PUBLISHED: "bg-orange-50 text-orange-700 ring-orange-200",
  PAYMENT_OPEN: "bg-orange-50 text-orange-700 ring-orange-200",
  TARGET_REACHED: "bg-emerald-100 text-emerald-800 ring-emerald-300",
  PAID: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  PAYMENT_VERIFIED: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  READY_FOR_PICKUP: "bg-orange-50 text-orange-700 ring-orange-200",
  COLLECTED: "bg-emerald-100 text-emerald-800 ring-emerald-300",
  COMPLETED: "bg-emerald-100 text-emerald-800 ring-emerald-300",
  PENDING: "bg-amber-50 text-amber-700 ring-amber-200",
  VERIFYING: "bg-sky-50 text-sky-700 ring-sky-200",
  PAYMENT_PENDING: "bg-amber-50 text-amber-700 ring-amber-200",
  FAILED: "bg-rose-50 text-rose-700 ring-rose-200",
  CANCELLED: "bg-slate-100 text-slate-600 ring-slate-200",
  REFUND_PENDING: "bg-rose-50 text-rose-700 ring-rose-200",
  REFUNDED: "bg-slate-100 text-slate-700 ring-slate-200",
};

export function StatusBadge({ status }: { status?: string | null }) {
  const cls =
    (status && STYLE_MAP[status]) || "bg-slate-100 text-slate-700 ring-slate-200";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${cls}`}
    >
      {humanStatus(status)}
    </span>
  );
}
