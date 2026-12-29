import { useEffect, useState } from "react";
import { Check } from "lucide-react";
import { apiRequest, formatDate } from "../../api/client";
import type { NotificationItem } from "../../types";

export function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    apiRequest<NotificationItem[]>("/student/notifications")
      .then(setItems)
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const markRead = async (id: number) => {
    await apiRequest(`/student/notifications/${id}/read`, { method: "POST" });
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">Updates</h1>
        <p className="mt-1 text-sm text-slate-500">
          Important notifications about your requests, offers, payments, and pickup.
        </p>
      </div>

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading updates…</div>
      ) : items.length === 0 ? (
        <div className="card p-10 text-center text-sm text-slate-500">No updates yet.</div>
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <div
              key={n.id}
              className={`card flex items-start justify-between gap-4 p-4 ${
                n.read_at ? "opacity-75" : "border-emerald-200 bg-emerald-50/30"
              }`}
            >
              <div>
                <p className="text-sm font-bold text-slate-900">{n.title}</p>
                <p className="mt-1 text-sm text-slate-600">{n.message}</p>
                <p className="mt-1.5 text-xs text-slate-400">{formatDate(n.created_at)}</p>
              </div>
              {!n.read_at && (
                <button onClick={() => markRead(n.id)} className="btn-secondary shrink-0 px-3 py-1.5 text-xs">
                  <Check className="h-3.5 w-3.5" />
                  Mark read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
