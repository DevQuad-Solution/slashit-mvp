import React, { useEffect, useState } from "react";
import { Download, Plus } from "lucide-react";
import { apiRequest, formatNaira, TOKEN_KEY } from "../../api/client";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { ProgressBar } from "../../components/ui/ProgressBar";
import type {
  Campus,
  PickupLocation,
  ProcurementCycle,
  Product,
  SupplierQuotation,
} from "../../types";

interface PricingResult {
  snapshot_id: number | null;
  total_variable_cost: string;
  unit_variable_cost: string;
  contribution_per_unit: string;
  expected_revenue: string;
  expected_contribution: string;
  is_negative_contribution: boolean;
}

export function AdminCyclesPage() {
  const [cycles, setCycles] = useState<ProcurementCycle[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [campuses, setCampuses] = useState<Campus[]>([]);
  const [locations, setLocations] = useState<PickupLocation[]>([]);
  const [selectedCycle, setSelectedCycle] = useState<ProcurementCycle | null>(null);
  const [quotes, setQuotes] = useState<SupplierQuotation[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const [newCycle, setNewCycle] = useState({
    title: "",
    product_id: "",
    campus_id: "",
    minimum_target_quantity: "150",
    unit: "kg",
    pickup_location_id: "",
    description: "",
  });

  const [quoteForm, setQuoteForm] = useState({
    supplier_name: "",
    product_grade: "",
    quoted_quantity: "150",
    product_cost: "",
    transport_cost: "0",
    other_costs: "0",
  });

  const [pricingForm, setPricingForm] = useState({
    supplier_product_cost: "0",
    transport_cost: "0",
    packaging_cost: "0",
    handling_labour_cost: "0",
    payment_charges: "0",
    expected_losses_cost: "0",
    other_variable_costs: "0",
    fixed_operating_costs: "0",
    saleable_quantity: "150",
    selling_price_per_unit: "0",
    override_negative_margin: false,
    override_reason: "",
  });
  const [pricingResult, setPricingResult] = useState<PricingResult | null>(null);

  const [offerForm, setOfferForm] = useState({
    selling_price_per_unit: "",
    available_quantity: "150",
    quality_details: "",
    cancellation_conditions: "Full refund if cycle target is not met and you opt out.",
  });

  const loadAll = async () => {
    try {
      const [c, p, cam, loc] = await Promise.all([
        apiRequest<ProcurementCycle[]>("/admin/cycles"),
        apiRequest<Product[]>("/admin/products"),
        apiRequest<Campus[]>("/auth/campuses"),
        apiRequest<PickupLocation[]>("/admin/pickup-locations"),
      ]);
      setCycles(c);
      setProducts(p);
      setCampuses(cam);
      setLocations(loc);
      if (p.length && !newCycle.product_id) {
        setNewCycle((f) => ({ ...f, product_id: String(p[0].id), unit: p[0].default_unit }));
      }
      if (cam.length && !newCycle.campus_id) {
        setNewCycle((f) => ({ ...f, campus_id: String(cam[0].id) }));
      }
      if (selectedCycle) {
        const updated = c.find((x) => x.id === selectedCycle.id) || null;
        setSelectedCycle(updated);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load procurement data.");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    if (!selectedCycle) {
      setQuotes([]);
      return;
    }
    apiRequest<SupplierQuotation[]>(`/admin/quotations?cycle_id=${selectedCycle.id}`)
      .then(setQuotes)
      .catch(() => {});
  }, [selectedCycle?.id]);

  const handleCreateCycle = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      const created = await apiRequest<ProcurementCycle>("/admin/cycles", {
        method: "POST",
        body: JSON.stringify({
          ...newCycle,
          product_id: Number(newCycle.product_id),
          campus_id: Number(newCycle.campus_id),
          pickup_location_id: newCycle.pickup_location_id
            ? Number(newCycle.pickup_location_id)
            : null,
        }),
      });
      setNewCycle((f) => ({ ...f, title: "", description: "" }));
      setMsg(`Cycle "${created.title}" created as DRAFT.`);
      loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create cycle.");
    }
  };

  const transitionStatus = async (cycleId: number, status: string) => {
    setError(null);
    setMsg(null);
    try {
      await apiRequest(`/admin/cycles/${cycleId}/status`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      setMsg(`Cycle moved to ${status}.`);
      loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid transition.");
    }
  };

  const exportCsv = async (cycleId: number) => {
    const token = localStorage.getItem(TOKEN_KEY);
    const base = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
    const res = await fetch(`${base}/admin/requests/export-csv?cycle_id=${cycleId}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `slashit-cycle-${cycleId}-demand.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const addQuotation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCycle) return;
    setError(null);
    try {
      await apiRequest("/admin/quotations", {
        method: "POST",
        body: JSON.stringify({
          cycle_id: selectedCycle.id,
          ...quoteForm,
          unit: selectedCycle.unit,
        }),
      });
      setQuoteForm((f) => ({ ...f, supplier_name: "", product_grade: "", product_cost: "" }));
      const q = await apiRequest<SupplierQuotation[]>(
        `/admin/quotations?cycle_id=${selectedCycle.id}`
      );
      setQuotes(q);
      setMsg("Supplier quotation recorded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record quotation.");
    }
  };

  const runPricing = async (saveSnapshot: boolean) => {
    if (!selectedCycle) return;
    setError(null);
    try {
      const res = await apiRequest<PricingResult>("/admin/pricing/calculate", {
        method: "POST",
        body: JSON.stringify({
          cycle_id: selectedCycle.id,
          ...pricingForm,
          save_snapshot: saveSnapshot,
        }),
      });
      setPricingResult(res);
      if (saveSnapshot) {
        setOfferForm((f) => ({
          ...f,
          selling_price_per_unit: pricingForm.selling_price_per_unit,
          available_quantity: pricingForm.saleable_quantity,
        }));
        setMsg(`Pricing snapshot #${res.snapshot_id} saved.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not calculate pricing.");
    }
  };

  const publishOffer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCycle) return;
    setError(null);
    try {
      await apiRequest("/admin/offers/publish", {
        method: "POST",
        body: JSON.stringify({
          cycle_id: selectedCycle.id,
          ...offerForm,
          pricing_snapshot_id: pricingResult?.snapshot_id || null,
          override_negative_margin: pricingForm.override_negative_margin,
          override_reason: pricingForm.override_reason || null,
        }),
      });
      setMsg("Confirmed offer published and students notified!");
      loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not publish offer.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
          Procurement Cycles & Pricing
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Create cycles, track demand vs confirmed paid quantities, record quotations, check unit
          economics, and publish versioned offers.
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

      {/* Create Cycle Form */}
      <form onSubmit={handleCreateCycle} className="card p-5">
        <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
          <Plus className="h-4 w-4 text-[#00B86B]" /> Create procurement cycle
        </h2>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            required
            className="input sm:col-span-2"
            placeholder="Cycle title (e.g. OAU Rice Cycle 1)"
            value={newCycle.title}
            onChange={(e) => setNewCycle({ ...newCycle, title: e.target.value })}
          />
          <select
            className="input"
            value={newCycle.product_id}
            onChange={(e) => setNewCycle({ ...newCycle, product_id: e.target.value })}
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>{p.name} ({p.default_unit})</option>
            ))}
          </select>
          <input
            required
            type="number"
            min="1"
            className="input"
            placeholder="Target qty (e.g. 150)"
            value={newCycle.minimum_target_quantity}
            onChange={(e) =>
              setNewCycle({ ...newCycle, minimum_target_quantity: e.target.value })
            }
          />
          <select
            className="input"
            value={newCycle.pickup_location_id}
            onChange={(e) => setNewCycle({ ...newCycle, pickup_location_id: e.target.value })}
          >
            <option value="">Pickup location (optional)</option>
            {locations.map((l) => (
              <option key={l.id} value={l.id}>{l.name}</option>
            ))}
          </select>
          <input
            className="input sm:col-span-2"
            placeholder="Cycle description (optional)"
            value={newCycle.description}
            onChange={(e) => setNewCycle({ ...newCycle, description: e.target.value })}
          />
          <button type="submit" className="btn-primary">Create Cycle</button>
        </div>
      </form>

      {/* Cycles List */}
      <div className="grid gap-4 md:grid-cols-2">
        {cycles.map((c) => (
          <div
            key={c.id}
            onClick={() => setSelectedCycle(c)}
            className={`card cursor-pointer p-5 transition ${
              selectedCycle?.id === c.id ? "ring-2 ring-[#00DF82]" : "hover:border-slate-300"
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-[#00B86B]">{c.product_name}</p>
                <h3 className="text-base font-bold text-slate-900">{c.title}</h3>
              </div>
              <StatusBadge status={c.status} />
            </div>
            <div className="mt-3">
              <ProgressBar
                percent={c.progress_percent}
                label={`Paid: ${c.confirmed_paid_quantity}${c.unit} / ${c.minimum_target_quantity}${c.unit}`}
                sublabel={`Unpaid requested: ${c.requested_quantity_total}${c.unit} (${c.interested_students_count} students)`}
              />
            </div>
            <div className="mt-4 flex flex-wrap gap-2" onClick={(e) => e.stopPropagation()}>
              {c.status === "DRAFT" && (
                <button
                  onClick={() => transitionStatus(c.id, "REQUESTS_OPEN")}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  Open Requests
                </button>
              )}
              {c.status === "REQUESTS_OPEN" && (
                <button
                  onClick={() => transitionStatus(c.id, "DEMAND_REVIEW")}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  Move to Demand Review
                </button>
              )}
              {c.status === "OFFER_PUBLISHED" && (
                <button
                  onClick={() => transitionStatus(c.id, "PAYMENT_OPEN")}
                  className="btn-accent px-3 py-1.5 text-xs"
                >
                  Open Payment Window
                </button>
              )}
              {c.status === "PAYMENT_OPEN" && (
                <button
                  onClick={() => transitionStatus(c.id, "TARGET_REACHED")}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  Mark Target Reached
                </button>
              )}
              <button
                onClick={() => exportCsv(c.id)}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" /> Demand CSV
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Selected Cycle Operations */}
      {selectedCycle && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Quotations */}
          <div className="card p-5">
            <h3 className="text-base font-bold text-slate-900">
              Supplier quotations — {selectedCycle.title}
            </h3>
            <form onSubmit={addQuotation} className="mt-3 grid gap-2 sm:grid-cols-2">
              <input
                required
                className="input"
                placeholder="Supplier name"
                value={quoteForm.supplier_name}
                onChange={(e) => setQuoteForm({ ...quoteForm, supplier_name: e.target.value })}
              />
              <input
                className="input"
                placeholder="Grade / type"
                value={quoteForm.product_grade}
                onChange={(e) => setQuoteForm({ ...quoteForm, product_grade: e.target.value })}
              />
              <input
                required
                type="number"
                className="input"
                placeholder={`Quoted qty (${selectedCycle.unit})`}
                value={quoteForm.quoted_quantity}
                onChange={(e) => setQuoteForm({ ...quoteForm, quoted_quantity: e.target.value })}
              />
              <input
                required
                type="number"
                className="input"
                placeholder="Product cost (NGN)"
                value={quoteForm.product_cost}
                onChange={(e) => setQuoteForm({ ...quoteForm, product_cost: e.target.value })}
              />
              <input
                type="number"
                className="input"
                placeholder="Transport cost (NGN)"
                value={quoteForm.transport_cost}
                onChange={(e) => setQuoteForm({ ...quoteForm, transport_cost: e.target.value })}
              />
              <button type="submit" className="btn-secondary">Save Quotation</button>
            </form>

            <div className="mt-4 space-y-2">
              {quotes.map((q) => (
                <div key={q.id} className="rounded-xl bg-slate-50 p-3 text-xs">
                  <div className="flex justify-between font-semibold text-slate-900">
                    <span>{q.supplier_name} ({q.product_grade || "Standard"})</span>
                    <span>{formatNaira(q.product_cost)} + {formatNaira(q.transport_cost)} trans.</span>
                  </div>
                  <p className="text-slate-500">
                    {q.quoted_quantity}{q.unit}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Unit Economics & Offer Publication */}
          <div className="card p-5">
            <h3 className="text-base font-bold text-slate-900">
              Unit economics & Offer publication
            </h3>
            <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
              {[
                ["supplier_product_cost", "Supplier cost"],
                ["transport_cost", "Transport"],
                ["packaging_cost", "Packaging"],
                ["handling_labour_cost", "Handling/labour"],
                ["payment_charges", "Payment charges"],
                ["expected_losses_cost", "Expected losses"],
                ["saleable_quantity", `Saleable qty (${selectedCycle.unit})`],
                ["selling_price_per_unit", `Selling price / ${selectedCycle.unit}`],
              ].map(([key, label]) => (
                <div key={key}>
                  <label className="label">{label}</label>
                  <input
                    type="number"
                    className="input py-1.5"
                    value={pricingForm[key as keyof typeof pricingForm] as string}
                    onChange={(e) => setPricingForm({ ...pricingForm, [key]: e.target.value })}
                  />
                </div>
              ))}
            </div>

            <div className="mt-3 flex gap-2">
              <button onClick={() => runPricing(false)} className="btn-secondary flex-1">
                Preview Math
              </button>
              <button onClick={() => runPricing(true)} className="btn-primary flex-1">
                Save Snapshot
              </button>
            </div>

            {pricingResult && (
              <div
                className={`mt-3 rounded-xl p-3 text-xs ${
                  pricingResult.is_negative_contribution
                    ? "border border-rose-200 bg-rose-50 text-rose-800"
                    : "border border-emerald-200 bg-emerald-50 text-emerald-900"
                }`}
              >
                <p>Total variable cost: <strong>{formatNaira(pricingResult.total_variable_cost)}</strong></p>
                <p>Unit variable cost: <strong>{formatNaira(pricingResult.unit_variable_cost)}</strong></p>
                <p>Contribution / unit: <strong>{formatNaira(pricingResult.contribution_per_unit)}</strong></p>
                <p>Expected contribution: <strong>{formatNaira(pricingResult.expected_contribution)}</strong></p>
                {pricingResult.is_negative_contribution && (
                  <div className="mt-2 space-y-2">
                    <p className="font-bold">Warning: Negative contribution margin!</p>
                    <label className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={pricingForm.override_negative_margin}
                        onChange={(e) =>
                          setPricingForm({ ...pricingForm, override_negative_margin: e.target.checked })
                        }
                      />
                      Override warning (logged to audit trail)
                    </label>
                    <input
                      className="input py-1.5"
                      placeholder="Required override reason"
                      value={pricingForm.override_reason}
                      onChange={(e) =>
                        setPricingForm({ ...pricingForm, override_reason: e.target.value })
                      }
                    />
                  </div>
                )}
              </div>
            )}

            <form onSubmit={publishOffer} className="mt-5 space-y-2 border-t border-slate-100 pt-4">
              <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                Publish versioned offer
              </p>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  type="number"
                  className="input"
                  placeholder={`Final price / ${selectedCycle.unit}`}
                  value={offerForm.selling_price_per_unit}
                  onChange={(e) =>
                    setOfferForm({ ...offerForm, selling_price_per_unit: e.target.value })
                  }
                />
                <input
                  required
                  type="number"
                  className="input"
                  placeholder="Available qty"
                  value={offerForm.available_quantity}
                  onChange={(e) =>
                    setOfferForm({ ...offerForm, available_quantity: e.target.value })
                  }
                />
              </div>
              <input
                className="input"
                placeholder="Quality / grade details"
                value={offerForm.quality_details}
                onChange={(e) => setOfferForm({ ...offerForm, quality_details: e.target.value })}
              />
              <button type="submit" className="btn-accent w-full">
                Publish Confirmed Offer
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
