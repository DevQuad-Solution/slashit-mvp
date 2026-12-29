import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  ClipboardCheck,
  LayoutDashboard,
  LogOut,
  Package,
  ShieldCheck,
  ShoppingBag,
  Users,
} from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const navItems =
    user?.role === "ADMIN"
      ? [
          { to: "/admin", label: "Overview", icon: LayoutDashboard },
          { to: "/admin/cycles", label: "Cycles & Pricing", icon: Package },
          { to: "/admin/orders", label: "Orders & Payments", icon: ShoppingBag },
          { to: "/admin/setup", label: "Setup & Staff", icon: Users },
        ]
      : user?.role === "ATTENDANT"
      ? [
          { to: "/attendant", label: "Pickup Queue", icon: ClipboardCheck },
        ]
      : [
          { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
          { to: "/offers", label: "Offers", icon: ShoppingBag },
          { to: "/orders", label: "My Orders", icon: Package },
          { to: "/notifications", label: "Updates", icon: Bell },
        ];

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#00DF82] text-base font-extrabold text-slate-950 shadow-sm">
              S
            </span>
            <div className="leading-tight">
              <div className="flex items-center gap-1.5 text-base font-extrabold tracking-tight text-slate-900">
                SlashIt
                {user?.role === "ADMIN" && (
                  <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[10px] font-bold uppercase text-white">
                    Admin
                  </span>
                )}
                {user?.role === "ATTENDANT" && (
                  <span className="rounded bg-[#FF8C00] px-1.5 py-0.5 text-[10px] font-bold uppercase text-white">
                    Pickup
                  </span>
                )}
              </div>
              <p className="text-[11px] font-medium text-slate-500">Buy Bulk, Pay Small.</p>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
                    active
                      ? "bg-[#E6FCF2] text-slate-900"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <span className="hidden text-xs font-medium text-slate-600 sm:inline">
              {user?.full_name}
            </span>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              title="Log out"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Log out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-24 pt-6 sm:px-6 md:pb-12">{children}</main>

      {/* Mobile-first bottom navigation */}
      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white md:hidden">
        <div className="flex items-center justify-around px-2 py-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`flex flex-col items-center gap-0.5 rounded-xl px-3 py-1.5 text-[11px] font-semibold ${
                  active ? "text-[#00B86B]" : "text-slate-500"
                }`}
              >
                <Icon className="h-5 w-5" />
                {item.label}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}

export function BrandBadge() {
  return (
    <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-[#E6FCF2] px-3 py-1 text-xs font-semibold text-slate-800">
      <ShieldCheck className="h-3.5 w-3.5 text-[#00B86B]" />
      OAU, Ile-Ife Pilot · DevQuad Solutions
    </div>
  );
}
