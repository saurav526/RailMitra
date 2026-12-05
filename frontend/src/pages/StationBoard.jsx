import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { api } from "../api/client.js";
import { useStrings } from "../i18n/index.js";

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

export default function StationBoard() {
  const [searchText, setSearchText] = useState("");
  const [selectedCode, setSelectedCode] = useState("PUNE");
  const t = useStrings();

  const searchQuery = useQuery({
    queryKey: ["station-search", searchText],
    queryFn: () => api.searchStations(searchText),
    enabled: searchText.trim().length >= 2,
  });

  const boardQuery = useQuery({
    queryKey: ["station-board", selectedCode],
    queryFn: () => api.getStationBoard(selectedCode, 6),
    enabled: Boolean(selectedCode),
    refetchInterval: 60_000,
  });

  return (
    <div className="max-w-2xl mx-auto space-y-3 pb-16">
      <div className="relative">
        <div className="flex items-center bg-white border border-slate-300 rounded-lg px-3 py-2 gap-2">
          <Search className="w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder={t.stationHint}
            className="flex-1 text-sm focus:outline-none"
          />
        </div>
        {searchQuery.data && searchQuery.data.length > 0 && searchText.trim().length >= 2 && (
          <ul className="absolute z-10 w-full mt-1 bg-white border border-slate-200 rounded-lg shadow-lg divide-y divide-slate-100">
            {searchQuery.data.map((m) => (
              <li key={m.station.code}>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedCode(m.station.code);
                    setSearchText("");
                  }}
                  className="w-full text-left px-3 py-2 text-sm hover:bg-blue-50 flex justify-between"
                >
                  <span className="font-medium">{m.station.name}</span>
                  <span className="text-xs font-mono text-blue-700">{m.station.code}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {boardQuery.isLoading && (
        <div className="bg-white border border-slate-200 rounded-xl p-6 text-center text-sm text-slate-500">
          Loading station board...
        </div>
      )}

      {boardQuery.data && (
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex justify-between items-center">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                {boardQuery.data.station_name} ({boardQuery.data.station_code})
              </h2>
              <p className="text-xs text-slate-500">Next {boardQuery.data.window_hours} hours</p>
            </div>
          </div>

          {boardQuery.data.trains.length === 0 ? (
            <div className="p-6 text-center text-sm text-slate-500">
              No trains scheduled in this window.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {boardQuery.data.trains.map((item) => (
                <div key={item.train_no} className="px-4 py-3 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-slate-900 truncate">
                      {item.train_no} {item.train_name}
                    </div>
                    <div className="text-xs text-slate-500">
                      Arr {fmtTime(item.expected_arrival || item.scheduled_arrival)} • Dep{" "}
                      {fmtTime(item.expected_departure || item.scheduled_departure)}
                      {item.platform ? ` • PF ${item.platform}` : ""}
                    </div>
                  </div>
                  <span
                    className={`text-xs font-medium px-2 py-0.5 rounded-full shrink-0 ${
                      item.delay_minutes > 0
                        ? "bg-amber-100 text-amber-800"
                        : "bg-emerald-100 text-emerald-800"
                    }`}
                  >
                    {item.delay_minutes === 0 ? "On time" : `+${item.delay_minutes}m`}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
