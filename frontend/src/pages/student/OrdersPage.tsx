import React, { useEffect, useState } from "react";
import { apiRequest, formatDate, formatNaira } from "../../api/client";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { Order } from "../../types";

export function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const [payOrder, setPayOrder] = useState<Order | null>(null);
  const [transferRef, setTransferRef] = useState("");
  const [fbOrder, setFbOrder] = useState<Order | null>(null);
  const [fb, setFb] = useState({
    overall_rating: 5,
    quality_rating: 5,
    quantity_accuracy_rating: 5,
    pickup_rating: 5,
    would_reorder: true,
    comment: "",
  });

  const load = () => {
    setLoading(true);
    apiRequest<Order[]>("/student/orders")
      .then(setOrders)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load orders."))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const submitTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payOrder) return;
    setError(null);
    try {
      await apiRequest(`/student/orders/${payOrder.id}/submit-transfer`, {
        method: "POST",
        body: JSON.stringify({ provider_reference: transferRef.trim() }),
      });
      setPayOrder(null);
      setTransferRef("");
      setMsg("Transfer reference submitted. SlashIt will verify actual receipt in our bank account.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit reference.");
    }
  };

  const submitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fbOrder) return;
    setError(null);
    try {
      await apiRequest(`/student/orders/${fbOrder.id}/feedback`, {
        method: "POST",
        body: JSON.stringify(fb),
      });
      setFbOrder(null);
      setMsg("Thank you for your feedback!");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit feedback.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">My Orders</h1>
        <p className="mt-1 text-sm text-slate-500">
          Track payments, procurement status, pickup location, and share feedback after collection.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {msg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {msg}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading orders…</div>
      ) : orders.length === 0 ? (
        <div className="card p-10 text-center text-sm text-slate-500">
          You have no orders yet.
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <div key={o.id} className="card p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold text-slate-500">{o.cycle_title}</p>
                  <h2 className="text-lg font-bold text-slate-900">
                    {o.order_reference} — {o.quantity}
                    {o.unit} {o.product_name}
                  </h2>
                  <p className="text-sm font-semibold text-slate-800">
                    {formatNaira(o.total_amount)} ({formatNaira(o.unit_price)}/{o.unit})
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <StatusBadge status={o.order_status} />
                  <StatusBadge status={o.payment_status} />
                </div>
              </div>

              <div className="mt-4 grid gap-3 rounded-xl bg-slate-50 p-3.5 text-xs text-slate-600 sm:grid-cols-3">
                <div>
                  <span className="block text-slate-400">Payment ref</span>
                  <span className="font-mono font-semibold text-slate-900">
                    {o.payment_reference || "—"}
                  </span>
                </div>
                <div>
                  <span className="block text-slate-400">Pickup location</span>
                  <span className="font-semibold text-slate-900">
                    {o.pickup_location_name || "To be announced"}
                  </span>
                </div>
                <div>
                  <span className="block text-slate-400">Ordered / Collected</span>
                  <span className="font-semibold text-slate-900">
                    {formatDate(o.created_at)}
                    {o.collected_at ? ` · Collected ${formatDate(o.collected_at)}` : ""}
                  </span>
                </div>
              </div>

              {o.payment_instructions && (
                <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
                  <p className="font-semibold">Payment instructions (manual verification)</p>
                  {o.payment_instructions.configured ? (
                    <p className="mt-1">
                      Transfer <strong>{formatNaira(o.total_amount)}</strong> to{" "}
                      <strong>{o.payment_instructions.bank_name}</strong> —{" "}
                      {o.payment_instructions.account_name} (
                      <span className="font-mono">{o.payment_instructions.account_number}</span>).
                      Use ref <span className="font-mono">{o.payment_reference}</span>.
                    </p>
                  ) : (
                    <p className="mt-1">
                      Bank account details are not yet configured in environment settings. Contact
                      SlashIt admin before transferring funds.
                    </p>
                  )}
                  <p className="mt-1 text-amber-800">{o.payment_instructions.note}</p>
                </div>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                {o.payment_status === "PENDING" && (
                  <button
                    onClick={() => {
                      setPayOrder(o);
                      setTransferRef("");
                    }}
                    className="btn-accent"
                  >
                    I Have Sent Transfer
                  </button>
                )}
                {o.order_status === "COLLECTED" && !o.has_feedback && (
                  <button onClick={() => setFbOrder(o)} className="btn-primary">
                    Submit Feedback
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {payOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card w-full max-w-md p-6">
            <h3 className="text-lg font-bold text-slate-900">Submit transfer reference</h3>
            <p className="mt-1 text-xs text-slate-500">
              Order {payOrder.order_reference} · {formatNaira(payOrder.total_amount)}. Your order
              will move to VERIFYING until SlashIt confirms actual receipt.
            </p>
            <form onSubmit={submitTransfer} className="mt-4 space-y-4">
              <div>
                <label className="label">Bank transfer / session reference</label>
                <input
                  required
                  className="input"
                  placeholder="e.g. NIP-000123456"
                  value={transferRef}
                  onChange={(e) => setTransferRef(e.target.value)}
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setPayOrder(null)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
                <button type="submit" className="btn-primary flex-1">
                  Submit for Verification
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {fbOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card w-full max-w-md p-6">
            <h3 className="text-lg font-bold text-slate-900">Order feedback</h3>
            <p className="mt-1 text-xs text-slate-500">{fbOrder.order_reference}</p>
            <form onSubmit={submitFeedback} className="mt-4 space-y-3">
              {[
                ["overall_rating", "Overall experience (1–5)"],
                ["quality_rating", "Product quality (1–5)"],
                ["quantity_accuracy_rating", "Quantity accuracy (1–5)"],
                ["pickup_rating", "Collection experience (1–5)"],
              ].map(([key, label]) => (
                <div key={key} className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-slate-700">{label}</label>
                  <select
                    className="input w-20 py-1.5"
                    value={fb[key as keyof typeof fb] as number}
                    onChange={(e) => setFb({ ...fb, [key]: Number(e.target.value) })}
                  >
                    {[5, 4, 3, 2, 1].map((n) => (
                      <option key={n} value={n}>{n}</option>
                    ))}
                  </select>
                </div>
              ))}
              <label className="flex items-center gap-2 pt-1 text-xs font-semibold text-slate-700">
                <input
                  type="checkbox"
                  checked={fb.would_reorder}
                  onChange={(e) => setFb({ ...fb, would_reorder: e.target.checked })}
                  className="h-4 w-4 accent-[#00B86B]"
                />
                Would you buy from SlashIt again?
              </label>
              <div>
                <label className="label">Comment (optional)</label>
                <textarea
                  className="input"
                  rows={2}
                  value={fb.comment}
                  onChange={(e) => setFb({ ...fb, comment: e.target.value })}
                />
              </div>
              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setFbOrder(null)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
                <button type="submit" className="btn-primary flex-1">
                  Submit Feedback
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
