import { useEffect, useState } from "react";
import { apiRequest, formatNaira } from "../../api/client";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { Order, Payment, Refund } from "../../types";

export function AdminOrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [refunds, setRefunds] = useState<Refund[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    Promise.all([
      apiRequest<Order[]>(`/admin/orders${search ? `?search=${encodeURIComponent(search)}` : ""}`),
      apiRequest<Payment[]>("/admin/payments"),
      apiRequest<Refund[]>("/admin/refunds"),
    ])
      .then(([o, p, r]) => {
        setOrders(o);
        setPayments(p);
        setRefunds(r);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load records."));
  };

  useEffect(load, []);

  const verifyPayment = async (paymentId: number, action: "APPROVE" | "REJECT") => {
    setError(null);
    try {
      await apiRequest(`/admin/payments/${paymentId}/verify`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      setMsg(`Payment ${action === "APPROVE" ? "verified as PAID" : "marked FAILED"}.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify payment.");
    }
  };

  const updateOrderStatus = async (orderId: number, status: string) => {
    setError(null);
    try {
      await apiRequest(`/admin/orders/${orderId}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      setMsg(`Order moved to ${status}.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update order.");
    }
  };

  const completeRefund = async (refundId: number) => {
    const ref = window.prompt("Enter completed refund bank/transfer reference:");
    if (!ref) return;
    setError(null);
    try {
      await apiRequest(`/admin/refunds/${refundId}/complete`, {
        method: "POST",
        body: JSON.stringify({ refund_reference: ref }),
      });
      setMsg("Refund marked COMPLETED.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete refund.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Orders, Payments & Refunds
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Verify bank transfers against actual statement receipt before approving.
          </p>
        </div>
        <div className="flex gap-2">
          <input
            className="input w-56"
            placeholder="Search ref or student…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button onClick={load} className="btn-secondary">Search</button>
        </div>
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

      {/* Payments Queue */}
      <section className="card p-5">
        <h2 className="text-base font-bold text-slate-900">Payments queue</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-100 text-slate-500">
              <tr>
                <th className="py-2 pr-3">Payment Ref</th>
                <th className="py-2 pr-3">Bank/Provider Ref</th>
                <th className="py-2 pr-3">Amount</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {payments.map((p) => (
                <tr key={p.id}>
                  <td className="py-2.5 pr-3 font-mono font-semibold">{p.payment_reference}</td>
                  <td className="py-2.5 pr-3">{p.provider_reference || "—"}</td>
                  <td className="py-2.5 pr-3 font-semibold">{formatNaira(p.amount)}</td>
                  <td className="py-2.5 pr-3"><StatusBadge status={p.payment_status} /></td>
                  <td className="py-2.5">
                    {["PENDING", "VERIFYING"].includes(p.payment_status) && (
                      <div className="flex gap-1.5">
                        <button
                          onClick={() => verifyPayment(p.id, "APPROVE")}
                          className="btn-primary px-2.5 py-1 text-xs"
                        >
                          Approve PAID
                        </button>
                        <button
                          onClick={() => verifyPayment(p.id, "REJECT")}
                          className="btn-secondary px-2.5 py-1 text-xs text-rose-600"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Orders */}
      <section className="card p-5">
        <h2 className="text-base font-bold text-slate-900">Orders</h2>
        <div className="mt-3 space-y-3">
          {orders.map((o) => (
            <div
              key={o.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 text-xs"
            >
              <div>
                <p className="font-bold text-slate-900">
                  {o.order_reference} — {o.student_name} ({o.quantity}{o.unit} {o.product_name})
                </p>
                <p className="text-slate-500">
                  {formatNaira(o.total_amount)} · {o.cycle_title}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={o.order_status} />
                {o.order_status === "PAYMENT_VERIFIED" && (
                  <button
                    onClick={() => updateOrderStatus(o.id, "PROCUREMENT_CONFIRMED")}
                    className="btn-secondary px-2.5 py-1 text-xs"
                  >
                    Confirm Procurement
                  </button>
                )}
                {o.order_status === "PROCUREMENT_CONFIRMED" && (
                  <button
                    onClick={() => updateOrderStatus(o.id, "PROCESSING")}
                    className="btn-secondary px-2.5 py-1 text-xs"
                  >
                    Mark Processing
                  </button>
                )}
                {["PROCUREMENT_CONFIRMED", "PROCESSING"].includes(o.order_status) && (
                  <button
                    onClick={() => updateOrderStatus(o.id, "READY_FOR_PICKUP")}
                    className="btn-accent px-2.5 py-1 text-xs"
                  >
                    Ready for Pickup
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Refunds */}
      {refunds.length > 0 && (
        <section className="card p-5">
          <h2 className="text-base font-bold text-slate-900">Refunds</h2>
          <div className="mt-3 space-y-2">
            {refunds.map((r) => (
              <div key={r.id} className="flex items-center justify-between rounded-xl bg-slate-50 p-3 text-xs">
                <div>
                  <p className="font-semibold text-slate-900">
                    {r.order_reference} · {formatNaira(r.amount)}
                  </p>
                  <p className="text-slate-500">{r.reason}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={r.refund_status} />
                  {r.refund_status !== "COMPLETED" && (
                    <button
                      onClick={() => completeRefund(r.id)}
                      className="btn-primary px-2.5 py-1 text-xs"
                    >
                      Mark Completed
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
