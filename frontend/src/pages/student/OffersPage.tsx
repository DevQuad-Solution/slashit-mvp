import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { apiRequest, formatDate, formatNaira } from "../../api/client";
import type { Offer } from "../../types";

export function OffersPage() {
  const navigate = useNavigate();
  const [offers, setOffers] = useState<Offer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Offer | null>(null);
  const [qty, setQty] = useState("10");
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiRequest<Offer[]>("/student/offers")
      .then(setOffers)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load offers."))
      .finally(() => setLoading(false));
  }, []);

  const handleAccept = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !confirmed) return;
    setSubmitting(true);
    setError(null);
    try {
      await apiRequest(`/student/offers/${selected.id}/accept`, {
        method: "POST",
        body: JSON.stringify({
          accepted_quantity: qty,
          payment_method: "BANK_TRANSFER",
          confirm_terms: true,
        }),
      });
      navigate("/orders");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not accept offer.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">Confirmed Offers</h1>
        <p className="mt-1 text-sm text-slate-500">
          Review the confirmed final price, quality details, and conditions before accepting.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading offers…</div>
      ) : offers.length === 0 ? (
        <div className="card p-10 text-center">
          <p className="text-sm font-medium text-slate-700">No published offers yet.</p>
          <p className="mt-1 text-xs text-slate-500">
            Once SlashIt confirms supplier quotations, final offers will appear here for your acceptance.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {offers.map((offer) => (
            <div key={offer.id} className="card flex flex-col justify-between p-5">
              <div className="space-y-3">
                <div className="flex items-start justify-between">
                  <div>
                    <span className="rounded-full bg-orange-50 px-2.5 py-0.5 text-xs font-semibold text-orange-700">
                      Offer v{offer.version}
                    </span>
                    <h2 className="mt-2 text-lg font-bold text-slate-900">{offer.cycle_title}</h2>
                    <p className="text-xs text-slate-500">{offer.product_name}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-xl font-extrabold text-slate-900">
                      {formatNaira(offer.selling_price_per_unit)}
                    </p>
                    <p className="text-xs text-slate-500">per {offer.unit}</p>
                  </div>
                </div>

                <div className="space-y-1.5 rounded-xl bg-slate-50 p-3.5 text-xs text-slate-600">
                  <p>
                    <strong>Quality / Grade:</strong>{" "}
                    {offer.quality_details || "Confirmed with cycle admin"}
                  </p>
                  <p>
                    <strong>Available quantity:</strong> {offer.available_quantity}
                    {offer.unit}
                  </p>
                  <p>
                    <strong>Payment deadline:</strong> {formatDate(offer.payment_deadline)}
                  </p>
                  {offer.pickup_info && (
                    <p>
                      <strong>Pickup:</strong> {offer.pickup_info}
                    </p>
                  )}
                  {offer.cancellation_conditions && (
                    <p>
                      <strong>Refund/cancellation:</strong> {offer.cancellation_conditions}
                    </p>
                  )}
                </div>
              </div>

              <button
                onClick={() => {
                  setSelected(offer);
                  setConfirmed(false);
                }}
                className="btn-accent mt-4 w-full"
              >
                <CheckCircle2 className="h-4 w-4" />
                Review & Accept Offer
              </button>
            </div>
          ))}
        </div>
      )}

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="card w-full max-w-md p-6">
            <h3 className="text-lg font-bold text-slate-900">
              Accept Offer v{selected.version}
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              {selected.cycle_title} — {formatNaira(selected.selling_price_per_unit)} per{" "}
              {selected.unit}
            </p>
            <form onSubmit={handleAccept} className="mt-4 space-y-4">
              <div>
                <label className="label">Quantity to order ({selected.unit})</label>
                <input
                  type="number"
                  step="0.5"
                  min="0.5"
                  max={selected.available_quantity}
                  required
                  className="input"
                  value={qty}
                  onChange={(e) => setQty(e.target.value)}
                />
                <p className="mt-1.5 text-sm font-bold text-slate-900">
                  Total due:{" "}
                  {formatNaira(Number(qty || 0) * Number(selected.selling_price_per_unit))}
                </p>
              </div>

              <label className="flex items-start gap-2.5 rounded-xl bg-slate-50 p-3 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={confirmed}
                  onChange={(e) => setConfirmed(e.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-[#00B86B]"
                />
                <span>
                  I explicitly accept Offer v{selected.version} at{" "}
                  <strong>
                    {formatNaira(selected.selling_price_per_unit)}/{selected.unit}
                  </strong>
                  . I understand payment is verified manually against actual bank receipt before my
                  order counts toward the target.
                </span>
              </label>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="btn-secondary flex-1"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!confirmed || submitting}
                  className="btn-primary flex-1"
                >
                  {submitting ? "Creating order…" : "Confirm & Create Order"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
