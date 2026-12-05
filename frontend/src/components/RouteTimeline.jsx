import { CheckCircle2, Circle } from "lucide-react";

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

/** @param {{stations: any[]}} props */
export default function RouteTimeline({ stations }) {
  if (!stations || stations.length === 0) return null;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
      <h2 className="text-sm font-semibold text-slate-800 mb-3">Route Timeline</h2>
      <ol className="relative border-l border-slate-200 ml-2.5 space-y-4">
        {stations.map((st, idx) => {
          const delay = Number(st.delay_minutes || 0);
          return (
            <li key={`${st.station_code}-${idx}`} className="ml-5">
              <span className="absolute -left-2.5 flex items-center justify-center w-5 h-5 rounded-full bg-white">
                {st.has_departed ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                ) : (
                  <Circle className="w-4 h-4 text-blue-700" />
                )}
              </span>

              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {st.station_name || st.station_code}{" "}
                    <span className="text-xs font-normal text-slate-500">({st.station_code})</span>
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5 space-x-2">
                    <span>Arr: {fmtTime(st.expected_arrival || st.scheduled_arrival)}</span>
                    <span>•</span>
                    <span>Dep: {fmtTime(st.expected_departure || st.scheduled_departure)}</span>
                    {st.platform && (
                      <>
                        <span>•</span>
                        <span className="font-medium text-slate-700">PF {st.platform}</span>
                      </>
                    )}
                  </div>
                </div>
                <span
                  className={`text-[11px] font-medium px-2 py-0.5 rounded-full shrink-0 ${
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
            </li>
          );
        })}
      </ol>
    </div>
  );
}
