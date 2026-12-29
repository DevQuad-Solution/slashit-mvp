export function ProgressBar({
  percent,
  label,
  sublabel,
}: {
  percent: number;
  label: string;
  sublabel?: string;
}) {
  const safe = Math.max(0, Math.min(100, percent));
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-xs font-semibold">
        <span className="text-slate-700">{label}</span>
        <span className="text-slate-900">{safe.toFixed(1)}%</span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-[#00DF82] transition-all duration-500"
          style={{ width: `${safe}%` }}
        />
      </div>
      {sublabel && <p className="mt-1.5 text-xs text-slate-500">{sublabel}</p>}
    </div>
  );
}
