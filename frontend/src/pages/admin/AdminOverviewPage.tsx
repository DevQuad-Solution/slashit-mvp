import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest, formatDate, formatNaira } from "../../api/client";
import type { FeedbackItem } from "../../types";

interface OverviewMetrics {
  total_students: number;
  total_requests: number;
  total_requested_quantity: string;
  active_cycles: number;
  total_confirmed_paid_quantity: string;
  demand_conversion_percent: number;
  total_paid_orders: number;
  unique_paying_customers: number;
  total_payment_value: string;
  payments_pending_verification: number;
  orders_awaiting_fulfilment: number;
  orders_ready_for_pickup: number;
  completed_orders: number;
  refunds_pending: number;
}

export function AdminOverviewPage() {
  const [metrics, setMetrics] = useState<OverviewMetrics | null>(null);
  const [feedback, setFeedback] = useState<FeedbackItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<OverviewMetrics>("/admin/overview"),
      apiRequest<FeedbackItem[]>("/admin/feedback"),
    ])
      .then(([m, f]) => {
        setMetrics(m);
        setFeedback(f);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load metrics."));
  }, []);

  const cards = metrics
    ? [
        { label: "Registered students", value: metrics.total_students },
        { label: "Product requests", value: metrics.total_requests },
        { label: "Active cycles", value: metrics.active_cycles },
        { label: "Confirmed paid qty", value: `${metrics.total_confirmed_paid_quantity} kg` },
        { label: "Request → Paid conversion", value: `${metrics.demand_conversion_percent}%` },
        { label: "Paid orders", value: metrics.total_paid_orders },
        { label: "Total payment value", value: formatNaira(metrics.total_payment_value) },
        { label: "Pending payment checks", value: metrics.payments_pending_verification },
        { label: "Awaiting fulfilment", value: metrics.orders_awaiting_fulfilment },
        { label: "Ready for pickup", value: metrics.orders_ready_for_pickup },
        { label: "Completed orders", value: metrics.completed_orders },
        { label: "Refunds pending", value: metrics.refunds_pending },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Admin Overview
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            All metrics are computed live from real database records.
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/admin/cycles" className="btn-primary">
            Manage Cycles & Pricing
          </Link>
          <Link to="/admin/orders" className="btn-accent">
            Verify Payments
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="card p-4">
            <p className="text-xs font-medium text-slate-500">{c.label}</p>
            <p className="mt-1.5 text-xl font-extrabold text-slate-900">{c.value}</p>
          </div>
        ))}
      </div>

      <section className="card p-5">
        <h2 className="text-base font-bold text-slate-900">Recent customer feedback</h2>
        <div className="mt-4 space-y-3">
          {feedback.length === 0 ? (
            <p className="text-sm text-slate-500">No feedback submitted yet.</p>
          ) : (
            feedback.slice(0, 6).map((f) => (
              <div key={f.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 text-xs">
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <span>
                    {f.student_name} · {f.order_reference}
                  </span>
                  <span>
                    Overall {f.overall_rating}/5 · Reorder: {f.would_reorder ? "Yes" : "No"}
                  </span>
                </div>
                {f.comment && <p className="mt-1 text-slate-600">{f.comment}</p>}
                <p className="mt-1 text-slate-400">{formatDate(f.created_at)}</p>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
