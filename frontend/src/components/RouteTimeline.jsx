import { Bell, CheckCircle2, Circle, Train } from "lucide-react";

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

/** @param {{stations: any[], boardingCode?: string, destCode?: string, nextStationCode?: string, alarmCode?: string, onSetAlarm?: (code: string) => void}} props */
export default function RouteTimeline({
  stations,
  boardingCode,
  destCode,
  nextStationCode,
  alarmCode,
  onSetAlarm,
}) {
  if (!stations || stations.length === 0) return null;

  return (
    <div className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-4 shadow-sm">
      <div className="flex items-center justify-between gap-2 mb-3">
        <h2 className="text-sm font-bold text-slate-900">Route Timeline &amp; Live Position</h2>
        <span className="text-[11px] text-slate-500">{stations.length} stops</span>
      </div>

      <ol className="relative border-l-2 border-slate-200 ml-3 space-y-4">
        {stations.map((st, idx) => {
          const delay = Number(st.delay_minutes || 0);
          const isBoarding = boardingCode && st.station_code === boardingCode;
          const isDest = destCode && st.station_code === destCode;
          const isNext = nextStationCode && st.station_code === nextStationCode;
          const isAlarm = alarmCode && st.station_code === alarmCode;

          return (
            <li
              key={`${st.station_code}-${idx}`}
              className={`ml-5 rounded-xl p-2.5 transition ${
                isBoarding
                  ? "bg-emerald-50/80 border border-emerald-200"
                  : isDest
                  ? "bg-indigo-50/80 border border-indigo-200"
                  : isNext
                  ? "bg-blue-50/80 border border-blue-200"
                  : "hover:bg-slate-50/80"
              }`}
            >
              <span className="absolute -left-[11px] flex items-center justify-center w-5 h-5 rounded-full bg-white shadow-sm">
                {isNext ? (
                  <Train className="w-4 h-4 text-blue-700 animate-pulse" />
                ) : st.has_departed ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                ) : (
                  <Circle className="w-4 h-4 text-slate-400" />
                )}
              </span>

              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="text-sm font-semibold text-slate-900">
                      {st.station_name || st.station_code}
                    </span>
                    <span className="font-mono text-[11px] text-slate-500">
                      ({st.station_code})
                    </span>
                    {isBoarding && (
                      <span className="px-1.5 py-0.5 rounded bg-emerald-600 text-white text-[9px] font-bold uppercase">
                        Boarding
                      </span>
                    )}
                    {isDest && (
                      <span className="px-1.5 py-0.5 rounded bg-indigo-600 text-white text-[9px] font-bold uppercase">
                        Destination
                      </span>
                    )}
                    {isNext && (
                      <span className="px-1.5 py-0.5 rounded bg-blue-700 text-white text-[9px] font-bold uppercase">
                        Next Stop • Train Approaching
                      </span>
                    )}
                  </div>

                  <div className="text-xs text-slate-600 mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                    <span>Arr: {fmtTime(st.expected_arrival || st.scheduled_arrival)}</span>
                    <span>•</span>
                    <span>Dep: {fmtTime(st.expected_departure || st.scheduled_departure)}</span>
                    {st.platform && (
                      <span className="px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-800 font-mono text-[10px] font-semibold">
                        PF {st.platform}
                      </span>
                    )}
                    {st.halt_minutes > 0 && (
                      <span className="text-[11px] text-slate-500">
                        • {st.halt_minutes}m halt
                      </span>
                    )}
                    {typeof st.distance_km === "number" && (
                      <span className="text-[11px] font-mono text-slate-400">
                        • {Math.round(st.distance_km)} km
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1.5 shrink-0">
                  {!st.has_departed && onSetAlarm && (
                    <button
                      type="button"
                      onClick={() => onSetAlarm(st.station_code)}
                      title="Set station wake-up alarm"
                      className={`p-1.5 rounded-lg border transition ${
                        isAlarm
                          ? "bg-amber-500 text-white border-amber-500"
                          : "bg-white text-slate-500 border-slate-200 hover:text-blue-700 hover:border-blue-300"
                      }`}
                    >
                      <Bell className="w-3.5 h-3.5" />
                    </button>
                  )}
                  <span
                    className={`text-[11px] font-medium px-2 py-0.5 rounded-full ${
                      delay > 0
                        ? "bg-amber-100 text-amber-800"
                        : delay < 0
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {delay === 0 ? "On time" : delay > 0 ? `+${delay}m` : `${delay}m`}
                  </span>
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
