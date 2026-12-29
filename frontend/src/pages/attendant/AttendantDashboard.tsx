import { useEffect, useState } from "react";
import { CheckCircle2, AlertTriangle, Search } from "lucide-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { Order, PickupLocation } from "../../types";

export function AttendantDashboard() {
  const [locations, setLocations] = useState<PickupLocation[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = (q = "") => {
    Promise.all([
      apiRequest<PickupLocation[]>("/attendant/locations"),
      apiRequest<Order[]>(`/attendant/orders${q ? `?search=${encodeURIComponent(q)}` : ""}`),
    ])
      .then(([locs, ords]) => {
        setLocations(locs);
        setOrders(ords);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load queue."));
  };

  useEffect(() => {
    load();
  }, []);

  const confirmCollect = async (orderId: number) => {
    setError(null);
    setMsg(null);
    try {
      await apiRequest(`/attendant/orders/${orderId}/collect`, {
        method: "POST",
        body: JSON.stringify({ notes: "Identity and order reference verified." }),
      });
      setMsg("Collection confirmed! Duplicate collection is blocked.");
      load(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not confirm collection.");
    }
  };

  const reportIssue = async (orderId: number) => {
    const notes = window.prompt("Describe the collection issue:");
    if (!notes) return;
    setError(null);
    try {
      await apiRequest(`/attendant/orders/${orderId}/issue`, {
        method: "POST",
        body: JSON.stringify({ notes }),
      });
      setMsg("Collection issue recorded.");
      load(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not report issue.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">Pickup Queue</h1>
        <p className="mt-1 text-sm text-slate-500">
          Assigned location(s):{" "}
          <strong>{locations.map((l) => l.name).join(", ") || "None assigned yet"}</strong>
        </p>
      </div>

      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search by order ref (SLI-…), name, or phone"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <button onClick={() => load(search)} className="btn-primary">Search</button>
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

      <div className="space-y-3">
        {orders.length === 0 ? (
          <div className="card p-10 text-center text-sm text-slate-500">
            No orders ready for collection matching your search.
          </div>
        ) : (
          orders.map((o) => (
            <div key={o.id} className="card flex flex-wrap items-center justify-between gap-4 p-5">
              <div>
                <p className="font-mono text-sm font-extrabold text-slate-900">
                  {o.order_reference}
                </p>
                <p className="text-sm font-semibold text-slate-800">
                  {o.student_name} · {o.student_phone}
                </p>
                <p className="text-xs text-slate-500">
                  {o.quantity}{o.unit} {o.product_name} · {o.pickup_location_name}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={o.order_status} />
                {o.order_status === "READY_FOR_PICKUP" && (
                  <>
                    <button onClick={() => confirmCollect(o.id)} className="btn-primary">
                      <CheckCircle2 className="h-4 w-4" />
                      Confirm Collection
                    </button>
                    <button onClick={() => reportIssue(o.id)} className="btn-secondary">
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                      Issue
                    </button>
                  </>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
