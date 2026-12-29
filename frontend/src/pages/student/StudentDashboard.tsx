import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Package, ShoppingBag, Trash2 } from "lucide-react";
import { apiRequest, formatDate, formatNaira } from "../../api/client";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { ProgressBar } from "../../components/ui/ProgressBar";
import type { Order, ProcurementCycle, Product, ProductRequest } from "../../types";

interface DashboardData {
  user: { id: number; full_name: string };
  active_cycles: ProcurementCycle[];
  available_products: Product[];
  my_requests: ProductRequest[];
  my_orders: Order[];
  unread_notifications_count: number;
}

export function StudentDashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedCycle, setSelectedCycle] = useState<ProcurementCycle | null>(null);
  const [qty, setQty] = useState("10");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    apiRequest<DashboardData>("/student/dashboard")
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dashboard."))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleRequestSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCycle) return;
    setSubmitting(true);
    setFeedbackMsg(null);
    try {
      await apiRequest("/student/requests", {
        method: "POST",
        body: JSON.stringify({
          cycle_id: selectedCycle.id,
          requested_quantity: qty,
          unit: selectedCycle.unit,
          note: note.trim() || undefined,
        }),
      });
      setSelectedCycle(null);
      setNote("");
      setFeedbackMsg("Request submitted! Remember: a request is not a confirmed purchase until you accept the final offer and pay.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit request.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelRequest = async (id: number) => {
    try {
      await apiRequest(`/student/requests/${id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not cancel request.");
    }
  };

  if (loading && !data) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading your dashboard…</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Welcome, {data?.user.full_name?.split(" ")[0] || "Student"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Request foodstuff, track confirmed paid group demand, and follow your orders.
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/offers" className="btn-accent">
            <ShoppingBag className="h-4 w-4" />
            Review Offers
          </Link>
          <Link to="/orders" className="btn-secondary">
            <Package className="h-4 w-4" />
            My Orders
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {feedbackMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {feedbackMsg}
        </div>
      )}

      {/* Active Procurement Cycles */}
      <section className="space-y-3">
        <h2 className="text-base font-bold text-slate-900">Active procurement cycles</h2>
        {!data?.active_cycles.length ? (
          <div className="card p-8 text-center">
            <p className="text-sm font-medium text-slate-700">No active procurement cycle yet.</p>
            <p className="mt-1 text-xs text-slate-500">
              When the admin opens the next rice procurement window, it will appear here.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {data.active_cycles.map((cycle) => (
              <div key={cycle.id} className="card flex flex-col justify-between p-5">
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-[#00B86B]">
                        {cycle.product_name} · {cycle.campus_name}
                      </p>
                      <h3 className="mt-0.5 text-lg font-bold text-slate-900">{cycle.title}</h3>
                    </div>
                    <StatusBadge status={cycle.status} />
                  </div>

                  {cycle.description && (
                    <p className="text-sm text-slate-600">{cycle.description}</p>
                  )}

                  <div className="rounded-xl bg-slate-50 p-3.5">
                    <ProgressBar
                      percent={cycle.progress_percent}
                      label={`Confirmed paid: ${cycle.confirmed_paid_quantity}${cycle.unit} / ${cycle.minimum_target_quantity}${cycle.unit}`}
                      sublabel={`Requested interest (unpaid): ${cycle.requested_quantity_total}${cycle.unit} from ${cycle.interested_students_count} student(s)`}
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-3 text-xs text-slate-600">
                    <div>
                      <span className="block text-slate-400">Final price</span>
                      <span className="font-semibold text-slate-900">
                        {cycle.active_offer_price
                          ? `${formatNaira(cycle.active_offer_price)}/${cycle.unit}`
                          : "Offer being prepared"}
                      </span>
                    </div>
                    <div>
                      <span className="block text-slate-400">Deadline</span>
                      <span className="font-semibold text-slate-900">
                        {formatDate(cycle.payment_deadline || cycle.request_close_at)}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  {cycle.status === "REQUESTS_OPEN" && (
                    <button
                      onClick={() => {
                        setSelectedCycle(cycle);
                        setQty("10");
                      }}
                      className="btn-primary flex-1"
                    >
                      Submit Request
                    </button>
                  )}
                  {cycle.active_offer_id && (
                    <Link to="/offers" className="btn-accent flex-1">
                      View Offer v{cycle.active_offer_version}
                      <ArrowRight className="h-4 w-4" />
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* My Requests & Recent Orders */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="text-base font-bold text-slate-900">My active requests</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Requests express interest only. You only pay after accepting a published offer.
          </p>
          <div className="mt-4 space-y-3">
            {!data?.my_requests.length ? (
              <p className="py-6 text-center text-sm text-slate-500">No requests submitted yet.</p>
            ) : (
              data.my_requests.map((r) => (
                <div
                  key={r.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3.5"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {r.requested_quantity}
                      {r.unit} {r.product_name}
                    </p>
                    <p className="text-xs text-slate-500">{r.cycle_title}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={r.request_status} />
                    {["SUBMITTED", "UPDATED"].includes(r.request_status) && (
                      <button
                        onClick={() => handleCancelRequest(r.id)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        title="Cancel request"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Recent orders</h2>
            <Link to="/orders" className="text-xs font-semibold text-[#00B86B] hover:underline">
              View all
            </Link>
          </div>
          <div className="mt-4 space-y-3">
            {!data?.my_orders.length ? (
              <p className="py-6 text-center text-sm text-slate-500">
                No orders yet. Accept a published offer to create an order.
              </p>
            ) : (
              data.my_orders.slice(0, 5).map((o) => (
                <Link
                  key={o.id}
                  to="/orders"
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 transition hover:border-slate-200"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {o.order_reference} · {o.quantity}
                      {o.unit} {o.product_name}
                    </p>
                    <p className="text-xs text-slate-500">{formatNaira(o.total_amount)}</p>
                  </div>
                  <StatusBadge status={o.order_status} />
                </Link>
              ))
            )}
          </div>
        </section>
      </div>

      {/* Request Modal */}
      {selectedCycle && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card w-full max-w-md p-6">
            <h3 className="text-lg font-bold text-slate-900">
              Submit request — {selectedCycle.product_name}
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Cycle: {selectedCycle.title}. Quantities must be specified in{" "}
              <strong>{selectedCycle.unit}</strong>. Submitting a request does not charge you.
            </p>
            <form onSubmit={handleRequestSubmit} className="mt-4 space-y-4">
              <div>
                <label className="label">Quantity ({selectedCycle.unit})</label>
                <input
                  type="number"
                  step="0.5"
                  min="0.5"
                  required
                  className="input"
                  value={qty}
                  onChange={(e) => setQty(e.target.value)}
                />
              </div>
              <div>
                <label className="label">Optional note</label>
                <textarea
                  className="input"
                  rows={2}
                  placeholder="Any preference or timing note"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedCycle(null)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
                <button type="submit" disabled={submitting} className="btn-primary flex-1">
                  {submitting ? "Submitting…" : "Submit Request"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
