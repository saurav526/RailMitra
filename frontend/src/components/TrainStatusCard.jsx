import { Link } from "react-router-dom";
import { AlertTriangle, Clock, Train } from "lucide-react";

function fmtTime(iso) {
  if (!iso) return "--";
  try {
    return new Date(iso).toLocaleTimeString("en-IN", {
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    });
  } catch {
    return "--";
  }
}

/** @param {{card: any, compact?: boolean}} props */
export default function TrainStatusCard({ card, compact = false }) {
  if (!card) return null;

  const isCancelled = card.status === "cancelled";
  const delay = Number(card.delay_minutes || 0);
  const delayLabel =
    delay === 0 ? "On Time" : delay > 0 ? `+${delay}m Late` : `${Math.abs(delay)}m Early`;
  const delayClass =
    isCancelled
      ? "bg-red-100 text-red-800"
      : delay > 15
      ? "bg-amber-100 text-amber-800"
      : delay > 0
      ? "bg-yellow-100 text-yellow-800"
      : "bg-emerald-100 text-emerald-800";

  const pct = Math.max(0, Math.min(100, Number(card.progress_percent || 0)));

  return (
    <div className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-4 shadow-sm space-y-3 text-slate-800">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Train className="w-4 h-4 text-blue-800 shrink-0" />
          <div className="truncate">
            <span className="font-bold text-sm text-blue-950">{card.train_no}</span>{" "}
            <span className="text-xs text-slate-600 truncate">{card.train_name}</span>
          </div>
        </div>
        <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold shrink-0 ${delayClass}`}>
          {isCancelled ? "CANCELLED" : delayLabel}
        </span>
      </div>

      {card.is_stale && (
        <div className="flex items-center gap-1.5 text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-2 py-1">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          <span>Cached update (live feed temporarily unavailable)</span>
        </div>
      )}

      {/* Route progress bar */}
      <div>
        <div className="flex justify-between text-[11px] text-slate-500 mb-1">
          <span>{card.last_crossed_station?.code || "Origin"}</span>
          <span>{Math.round(pct)}%</span>
          <span>{card.next_station?.code || "Dest"}</span>
        </div>
        <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${isCancelled ? "bg-red-400" : "bg-blue-700"}`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 text-xs">
        <div className="bg-slate-50 rounded-lg p-2">
          <div className="text-[10px] uppercase tracking-wide text-slate-400">Last Crossed</div>
          <div className="font-medium truncate">
            {card.last_crossed_station ? card.last_crossed_station.name : "Not started"}
          </div>
        </div>
        <div className="bg-slate-50 rounded-lg p-2">
          <div className="text-[10px] uppercase tracking-wide text-slate-400">Next Stop</div>
          <div className="font-medium truncate">
            {card.next_station ? card.next_station.name : "Completed"}
          </div>
          {card.next_station_eta && (
            <div className="text-[11px] text-blue-700 flex items-center gap-1 mt-0.5">
              <Clock className="w-3 h-3" />
              <span>ETA {fmtTime(card.next_station_eta)}</span>
              {card.expected_platform && <span>• PF {card.expected_platform}</span>}
            </div>
          )}
        </div>
      </div>

      {compact && (
        <div className="pt-0.5 text-right">
          <Link
            to={`/track?train=${encodeURIComponent(card.train_no)}`}
            className="text-xs font-medium text-blue-700 hover:underline"
          >
            Full timeline &amp; map →
          </Link>
        </div>
      )}
    </div>
  );
}
