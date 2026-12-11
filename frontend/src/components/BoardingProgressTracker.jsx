import { useMemo } from "react";
import { Gauge, Navigation, Train } from "lucide-react";

/**
 * Live moving train tracker between user-selected Boarding and Destination stations.
 * @param {{
 *   status: any,
 *   trainMeta?: any,
 *   boardingCode: string,
 *   destCode: string,
 *   onChangeBoarding: (code: string) => void,
 *   onChangeDest: (code: string) => void,
 * }} props
 */
export default function BoardingProgressTracker({
  status,
  trainMeta,
  boardingCode,
  destCode,
  onChangeBoarding,
  onChangeDest,
}) {
  const stations = useMemo(() => status?.stations || [], [status]);

  const boardingIdx = useMemo(() => {
    const idx = stations.findIndex((s) => s.station_code === boardingCode);
    return idx >= 0 ? idx : 0;
  }, [stations, boardingCode]);

  const destIdx = useMemo(() => {
    const idx = stations.findIndex((s) => s.station_code === destCode);
    return idx > boardingIdx ? idx : Math.max(0, stations.length - 1);
  }, [stations, destCode, boardingIdx]);

  if (stations.length < 2) return null;

  const boardingStop = stations[boardingIdx];
  const destStop = stations[destIdx];
  const startKm = Number(boardingStop?.distance_km || 0);
  const endKm = Number(destStop?.distance_km || 0);
  const hasDistance = endKm > startKm;
  const segDist = Math.max(1, endKm - startKm);

  const coveredKm = Number(status?.distance_covered_km || 0);
  let lastDepartedIdx = -1;
  for (let i = 0; i < stations.length; i += 1) {
    if (stations[i]?.has_departed) lastDepartedIdx = i;
  }
  const nextCode = status?.next_station?.code;
  const nextIdx = nextCode ? stations.findIndex((s) => s.station_code === nextCode) : -1;

  let basePct = 0;
  if (status?.status === "terminated") {
    basePct = 100;
  } else if (status?.status === "not_started") {
    basePct = 0;
  } else if (hasDistance) {
    const rawPct = ((coveredKm - startKm) / segDist) * 100;
    basePct = Math.max(0, Math.min(100, Number.isFinite(rawPct) ? rawPct : 0));
  } else {
    const segSpan = Math.max(1, destIdx - boardingIdx);
    if (lastDepartedIdx >= destIdx) {
      basePct = 100;
    } else if (lastDepartedIdx < boardingIdx) {
      basePct = 0;
    } else {
      const fractionalStep = nextIdx > lastDepartedIdx && nextIdx <= destIdx ? 0.5 : 0;
      basePct = Math.max(
        0,
        Math.min(100, ((lastDepartedIdx - boardingIdx + fractionalStep) / segSpan) * 100)
      );
    }
  }

  const livePct = basePct;
  const remainingToDest = hasDistance ? Math.max(0, Math.round(endKm - coveredKm)) : null;
  const segmentStops = stations.slice(boardingIdx, destIdx + 1);
  const speed = Math.round(trainMeta?.avg_speed_kmph || 65);

  return (
    <div className="bg-gradient-to-br from-slate-900 via-blue-950 to-indigo-950 text-white rounded-2xl p-4 shadow-md border border-blue-800/50 space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Navigation className="w-4 h-4 text-sky-300" />
          <h2 className="text-sm font-bold tracking-tight">
            Live Moving Train Between Boarding &amp; Destination
          </h2>
        </div>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/10 text-[11px] font-semibold text-sky-200 capitalize">
          <span
            className={`w-2 h-2 rounded-full ${
              status?.status === "running"
                ? "bg-emerald-400 animate-pulse"
                : status?.status === "cancelled"
                ? "bg-red-400"
                : "bg-sky-300"
            }`}
          />
          {status?.status ? status.status.replace("_", " ") : "live"}
        </span>
      </div>

      {/* Boarding & Destination Selectors */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-blue-200/80 mb-1">
            Boarding Station
          </label>
          <select
            value={boardingStop?.station_code || ""}
            onChange={(e) => onChangeBoarding(e.target.value)}
            className="w-full px-3 py-1.5 rounded-xl bg-white/10 border border-white/20 text-xs text-white font-medium focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            {stations.slice(0, -1).map((s, idx) => (
              <option key={`b-${s.station_code}-${idx}`} value={s.station_code} className="text-slate-900">
                {s.station_name || s.station_code} ({s.station_code})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-blue-200/80 mb-1">
            Destination Station
          </label>
          <select
            value={destStop?.station_code || ""}
            onChange={(e) => onChangeDest(e.target.value)}
            className="w-full px-3 py-1.5 rounded-xl bg-white/10 border border-white/20 text-xs text-white font-medium focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            {stations.slice(boardingIdx + 1).map((s, idx) => (
              <option key={`d-${s.station_code}-${idx}`} value={s.station_code} className="text-slate-900">
                {s.station_name || s.station_code} ({s.station_code})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Animated Track & Moving Train */}
      <div className="pt-4 pb-2 px-2">
        <div className="relative h-2.5 bg-white/15 rounded-full">
          {/* Active progress fill */}
          <div
            className="h-full rounded-full bg-gradient-to-r from-emerald-400 via-sky-400 to-blue-400 transition-all duration-700"
            style={{ width: `${livePct}%` }}
          />

          {/* Intermediate station dots */}
          {segmentStops.map((st, idx) => {
            const stPct = hasDistance
              ? ((Number(st.distance_km || 0) - startKm) / segDist) * 100
              : (idx / Math.max(1, segmentStops.length - 1)) * 100;
            const clamped = Math.max(0, Math.min(100, stPct));
            const isNextDot = nextCode && st.station_code === nextCode;
            return (
              <span
                key={`dot-${st.station_code}-${idx}`}
                title={`${st.station_name || st.station_code} (${st.station_code})`}
                className={`absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-2.5 h-2.5 rounded-full border-2 ${
                  isNextDot
                    ? "bg-amber-400 border-white animate-pulse"
                    : st.has_departed
                    ? "bg-emerald-400 border-blue-950"
                    : "bg-white border-blue-900"
                }`}
                style={{ left: `${clamped}%` }}
              />
            );
          })}

          {/* Moving Train Marker */}
          <div
            className="absolute -top-4 -translate-x-1/2 flex flex-col items-center transition-all duration-700"
            style={{ left: `${livePct}%` }}
          >
            <div className="px-2 py-1 rounded-full bg-amber-400 text-slate-950 shadow-lg flex items-center gap-1 text-[10px] font-bold whitespace-nowrap">
              <Train className="w-3 h-3" />
              <span>{Math.round(livePct)}%</span>
            </div>
          </div>
        </div>

        <div className="flex justify-between items-center text-[11px] mt-3 text-blue-100">
          <div>
            <span className="font-mono font-bold text-emerald-300">{boardingStop?.station_code}</span>
            <span className="ml-1.5 text-blue-200/80 hidden sm:inline">
              {boardingStop?.station_name}
            </span>
          </div>
          <div className="flex items-center gap-3 text-[11px] text-sky-200 flex-wrap justify-center">
            <span className="inline-flex items-center gap-1">
              <Gauge className="w-3.5 h-3.5" />
              ~{speed} km/h
            </span>
            {remainingToDest !== null && <span>• {remainingToDest} km left</span>}
            {status?.next_station?.name && (
              <span>• Next: {status.next_station.name} ({status.next_station.code})</span>
            )}
          </div>
          <div className="text-right">
            <span className="text-blue-200/80 mr-1.5 hidden sm:inline">
              {destStop?.station_name}
            </span>
            <span className="font-mono font-bold text-indigo-300">{destStop?.station_code}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
