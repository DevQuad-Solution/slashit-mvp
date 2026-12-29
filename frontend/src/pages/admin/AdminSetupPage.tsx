import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import type { Campus, PickupLocation, Product, User } from "../../types";

export function AdminSetupPage() {
  const [campuses, setCampuses] = useState<Campus[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [locations, setLocations] = useState<PickupLocation[]>([]);
  const [attendants, setAttendants] = useState<User[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [prod, setProd] = useState({ name: "", category: "Grains", default_unit: "kg", description: "" });
  const [loc, setLoc] = useState({ name: "", address_or_description: "", assigned_attendant_id: "" });
  const [staff, setStaff] = useState({ full_name: "", email: "", phone: "", password: "", role: "ATTENDANT" });

  const load = () => {
    Promise.all([
      apiRequest<Campus[]>("/auth/campuses"),
      apiRequest<Product[]>("/admin/products"),
      apiRequest<PickupLocation[]>("/admin/pickup-locations"),
      apiRequest<User[]>("/admin/users?role=ATTENDANT"),
    ]).then(([c, p, l, a]) => {
      setCampuses(c);
      setProducts(p);
      setLocations(l);
      setAttendants(a);
    });
  };

  useEffect(load, []);

  const createProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/admin/products", { method: "POST", body: JSON.stringify(prod) });
      setProd({ name: "", category: "Grains", default_unit: "kg", description: "" });
      setMsg("Product created.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create product.");
    }
  };

  const createStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/admin/users", {
        method: "POST",
        body: JSON.stringify({ ...staff, campus_id: campuses[0]?.id || null }),
      });
      setStaff({ full_name: "", email: "", phone: "", password: "", role: "ATTENDANT" });
      setMsg("Staff account created.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create account.");
    }
  };

  const createLocation = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/admin/pickup-locations", {
        method: "POST",
        body: JSON.stringify({
          campus_id: campuses[0]?.id,
          name: loc.name,
          address_or_description: loc.address_or_description,
          assigned_attendant_id: loc.assigned_attendant_id ? Number(loc.assigned_attendant_id) : null,
        }),
      });
      setLoc({ name: "", address_or_description: "", assigned_attendant_id: "" });
      setMsg("Pickup location configured.");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create location.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">Setup & Staff</h1>
        <p className="mt-1 text-sm text-slate-500">
          Configure products, pickup locations, and authorised pickup attendant accounts.
        </p>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{msg}</div>}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="card p-5">
          <h2 className="text-base font-bold text-slate-900">Products</h2>
          <form onSubmit={createProduct} className="mt-3 space-y-2">
            <input required className="input" placeholder="Product name (e.g. Beans)" value={prod.name} onChange={(e) => setProd({ ...prod, name: e.target.value })} />
            <input required className="input" placeholder="Default unit (e.g. kg)" value={prod.default_unit} onChange={(e) => setProd({ ...prod, default_unit: e.target.value })} />
            <button className="btn-primary w-full">Add Product</button>
          </form>
          <ul className="mt-4 space-y-1.5 text-xs text-slate-700">
            {products.map((p) => (
              <li key={p.id} className="rounded-lg bg-slate-50 px-3 py-2 font-medium">
                {p.name} ({p.default_unit})
              </li>
            ))}
          </ul>
        </div>

        <div className="card p-5">
          <h2 className="text-base font-bold text-slate-900">Pickup Attendants</h2>
          <form onSubmit={createStaff} className="mt-3 space-y-2">
            <input required className="input" placeholder="Full name" value={staff.full_name} onChange={(e) => setStaff({ ...staff, full_name: e.target.value })} />
            <input required type="email" className="input" placeholder="Email" value={staff.email} onChange={(e) => setStaff({ ...staff, email: e.target.value })} />
            <input required className="input" placeholder="Phone" value={staff.phone} onChange={(e) => setStaff({ ...staff, phone: e.target.value })} />
            <input required type="password" minLength={8} className="input" placeholder="Temp password" value={staff.password} onChange={(e) => setStaff({ ...staff, password: e.target.value })} />
            <button className="btn-primary w-full">Create Attendant</button>
          </form>
          <ul className="mt-4 space-y-1.5 text-xs text-slate-700">
            {attendants.map((a) => (
              <li key={a.id} className="rounded-lg bg-slate-50 px-3 py-2">
                <strong>{a.full_name}</strong> · {a.email}
              </li>
            ))}
          </ul>
        </div>

        <div className="card p-5">
          <h2 className="text-base font-bold text-slate-900">Pickup Locations</h2>
          <form onSubmit={createLocation} className="mt-3 space-y-2">
            <input required className="input" placeholder="Location name" value={loc.name} onChange={(e) => setLoc({ ...loc, name: e.target.value })} />
            <input className="input" placeholder="Description / landmark" value={loc.address_or_description} onChange={(e) => setLoc({ ...loc, address_or_description: e.target.value })} />
            <select className="input" value={loc.assigned_attendant_id} onChange={(e) => setLoc({ ...loc, assigned_attendant_id: e.target.value })}>
              <option value="">Assign attendant (optional)</option>
              {attendants.map((a) => (
                <option key={a.id} value={a.id}>{a.full_name}</option>
              ))}
            </select>
            <button className="btn-primary w-full">Add Location</button>
          </form>
          <ul className="mt-4 space-y-1.5 text-xs text-slate-700">
            {locations.map((l) => (
              <li key={l.id} className="rounded-lg bg-slate-50 px-3 py-2 font-medium">
                {l.name}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
