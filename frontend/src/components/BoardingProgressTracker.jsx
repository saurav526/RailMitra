import { useEffect, useMemo, useState } from "react";
import { Gauge, Navigation, Pause, Play, Train } from "lucide-react";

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
  const [simPlaying, setSimPlaying] = useState(true);
  const [simTick, setSimTick] = useState(0);

  useEffect(() => {
    if (!simPlaying) return undefined;
    const timer = setInterval(() => {
      setSimTick((t) => (t + 1) % 24);
    }, 1500);
    return () => clearInterval(timer);
  }, [simPlaying]);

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
  const endKm = Number(destStop?.distance_km || startKm + 1);
  const segDist = Math.max(1, endKm - startKm);

  const coveredKm = Number(status?.distance_covered_km || 0);
  const rawPct = ((coveredKm - startKm) / segDist) * 100;
  const basePct = Math.max(0, Math.min(100, Number.isFinite(rawPct) ? rawPct : 0));
  // Subtle micro-motion in demo simulation when train is running
  const livePct =
    status?.status === "cancelled"
      ? basePct
      : simPlaying
      ? Math.min(100, Math.max(2, basePct + (simTick % 6) * 0.45))
      : basePct;

  const remainingToDest = Math.max(0, Math.round(endKm - coveredKm));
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
        <button
          type="button"
          onClick={() => setSimPlaying((v) => !v)}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white/10 hover:bg-white/20 text-[11px] font-semibold text-sky-200 transition"
        >
          {simPlaying ? <Pause className="w-3 h-3" /> : <Play className="w-3 h-3" />}
          {simPlaying ? "Live Motion On" : "Paused"}
        </button>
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
            {stations.slice(0, -1).map((s) => (
              <option key={`b-${s.station_code}`} value={s.station_code} className="text-slate-900">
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
            {stations.slice(boardingIdx + 1).map((s) => (
              <option key={`d-${s.station_code}`} value={s.station_code} className="text-slate-900">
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
          {segmentStops.map((st) => {
            const stPct = ((Number(st.distance_km || 0) - startKm) / segDist) * 100;
            const clamped = Math.max(0, Math.min(100, stPct));
            return (
              <span
                key={`dot-${st.station_code}`}
                title={`${st.station_name || st.station_code} (${st.station_code})`}
                className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-2.5 h-2.5 rounded-full bg-white border-2 border-blue-900"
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
          <div className="flex items-center gap-3 text-[11px] text-sky-200">
            <span className="inline-flex items-center gap-1">
              <Gauge className="w-3.5 h-3.5" />
              ~{speed} km/h
            </span>
            <span>• {remainingToDest} km left</span>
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
