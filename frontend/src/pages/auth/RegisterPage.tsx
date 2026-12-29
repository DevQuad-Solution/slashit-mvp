import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";
import { BrandBadge } from "../../components/layout/AppShell";
import type { Campus } from "../../types";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [campuses, setCampuses] = useState<Campus[]>([]);
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    confirm_password: "",
    campus_id: "",
    department: "",
    level: "100L",
  });

  useEffect(() => {
    apiRequest<Campus[]>("/auth/campuses")
      .then((list) => {
        setCampuses(list);
        if (list.length > 0) {
          setForm((f) => ({ ...f, campus_id: String(list[0].id) }));
        }
      })
      .catch(() => setError("Unable to load available campuses right now."));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      await register({
        ...form,
        campus_id: Number(form.campus_id),
      });
      navigate("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F8FAFC] px-4 py-10">
      <div className="mb-6 text-center">
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#00DF82] text-xl font-extrabold text-slate-950 shadow-sm">
          S
        </div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">Join SlashIt</h1>
        <p className="mt-1 text-sm text-slate-500">Pool demand with fellow OAU students and pay less.</p>
        <div className="mt-3">
          <BrandBadge />
        </div>
      </div>

      <div className="card w-full max-w-lg p-6 sm:p-8">
        {error && (
          <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="full_name" className="label">Full name</label>
            <input
              id="full_name"
              className="input"
              required
              placeholder="e.g. Adebayo Ogunleye"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="email" className="label">Email address</label>
              <input
                id="email"
                type="email"
                className="input"
                required
                placeholder="you@example.com"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="phone" className="label">Phone number</label>
              <input
                id="phone"
                type="tel"
                className="input"
                required
                placeholder="08012345678"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label htmlFor="campus_id" className="label">Campus</label>
            <select
              id="campus_id"
              className="input"
              required
              value={form.campus_id}
              onChange={(e) => setForm({ ...form, campus_id: e.target.value })}
            >
              {campuses.length === 0 && <option value="">Loading campuses…</option>}
              {campuses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} — {c.city}
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="department" className="label">Department</label>
              <input
                id="department"
                className="input"
                required
                placeholder="e.g. Computer Science"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="level" className="label">Level</label>
              <select
                id="level"
                className="input"
                value={form.level}
                onChange={(e) => setForm({ ...form, level: e.target.value })}
              >
                {["100L", "200L", "300L", "400L", "500L", "600L", "Postgraduate"].map((lvl) => (
                  <option key={lvl} value={lvl}>{lvl}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="password" className="label">Password</label>
              <div className="relative">
                <input
                  id="password"
                  type={showPw ? "text" : "password"}
                  className="input pr-10"
                  required
                  minLength={8}
                  placeholder="Min 8 chars, letters & numbers"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400"
                  aria-label="Toggle password visibility"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
            <div>
              <label htmlFor="confirm_password" className="label">Confirm password</label>
              <input
                id="confirm_password"
                type={showPw ? "text" : "password"}
                className="input"
                required
                placeholder="Re-enter password"
                value={form.confirm_password}
                onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
              />
            </div>
          </div>

          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? "Creating account…" : "Create student account"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-[#00B86B] hover:underline">
            Log in
          </Link>
        </p>
      </div>
    </div>
  );
}
