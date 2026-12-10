import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronUp,
  Compass,
  GitBranch,
  MapPin,
  Radio,
  Route as RouteIcon,
  Search,
  Train,
} from "lucide-react";
import { api } from "../api/client.js";

const DAY_LABELS = ["M", "T", "W", "T", "F", "S", "S"];

const TRAIN_TYPE_COLORS = {
  Rajdhani: "bg-rose-100 text-rose-800 border-rose-200",
  Shatabdi: "bg-sky-100 text-sky-800 border-sky-200",
  "Vande Bharat": "bg-indigo-100 text-indigo-800 border-indigo-200",
  Duronto: "bg-emerald-100 text-emerald-800 border-emerald-200",
  Superfast: "bg-amber-100 text-amber-800 border-amber-200",
  Express: "bg-blue-100 text-blue-800 border-blue-200",
  Passenger: "bg-slate-100 text-slate-700 border-slate-200",
};

function formatTime(value) {
  if (!value) return "—";
  return String(value).slice(0, 5);
}

function TrainRoutePanel({ trainNumber }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["train-route", trainNumber],
    queryFn: () => api.getTrainRoute(trainNumber),
    staleTime: 5 * 60_000,
  });

  if (isLoading) {
    return (
      <div className="mt-3 p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500">
        Loading full route &amp; platforms for {trainNumber}...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="mt-3 p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
        Could not load route for {trainNumber}.
      </div>
    );
  }

  return (
    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50/90 overflow-hidden">
      <div className="px-3 py-2 bg-slate-100/90 border-b border-slate-200 flex items-center justify-between text-[11px] font-semibold text-slate-700">
        <span>
          Complete Route ({data.stops.length} stops) &amp; Station/Junction Platforms
        </span>
        <Link
          to={`/track?train=${trainNumber}`}
          className="text-blue-700 hover:underline inline-flex items-center gap-1"
        >
          <Radio className="w-3 h-3" />
          Live Track →
        </Link>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-white/80 text-[10px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
            <tr>
              <th className="py-2 px-2.5">#</th>
              <th className="py-2 px-2.5">Station / Junction</th>
              <th className="py-2 px-2.5">Platform</th>
              <th className="py-2 px-2.5">Arr</th>
              <th className="py-2 px-2.5">Dep</th>
              <th className="py-2 px-2.5">Day</th>
              <th className="py-2 px-2.5">Halt</th>
              <th className="py-2 px-2.5 text-right">Dist</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 bg-white/75">
            {data.stops.map((stop) => (
              <tr key={`${trainNumber}-${stop.stop_sequence}`} className="hover:bg-blue-50/50">
                <td className="py-2 px-2.5 font-mono text-slate-500">{stop.stop_sequence}</td>
                <td className="py-2 px-2.5">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="font-mono font-semibold text-blue-900">
                      {stop.station_code}
                    </span>
                    <span className="text-slate-800 font-medium">{stop.station_name}</span>
                    {stop.is_junction && (
                      <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-200 text-[10px] font-semibold">
                        <GitBranch className="w-2.5 h-2.5" />
                        JN
                      </span>
                    )}
                  </div>
                </td>
                <td className="py-2 px-2.5">
                  {stop.default_platform ? (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-indigo-100 text-indigo-800 border border-indigo-200 font-mono text-[11px] font-semibold">
                      PF {stop.default_platform}
                    </span>
                  ) : (
                    <span className="text-slate-400">—</span>
                  )}
                </td>
                <td className="py-2 px-2.5 font-mono text-slate-700">
                  {formatTime(stop.arrival_time)}
                </td>
                <td className="py-2 px-2.5 font-mono text-slate-700">
                  {formatTime(stop.departure_time)}
                </td>
                <td className="py-2 px-2.5 text-slate-600">D{stop.day_offset + 1}</td>
                <td className="py-2 px-2.5 text-slate-600">
                  {stop.halt_minutes > 0 ? `${stop.halt_minutes}m` : "—"}
                </td>
                <td className="py-2 px-2.5 text-right font-mono text-slate-600">
                  {Math.round(stop.distance_km)} km
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function Directory() {
  const [activeTab, setActiveTab] = useState("trains");
  const [trainQuery, setTrainQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [expandedTrain, setExpandedTrain] = useState("12951");
  const [trainVisibleLimit, setTrainVisibleLimit] = useState(50);

  const [stationQuery, setStationQuery] = useState("");
  const [junctionsOnly, setJunctionsOnly] = useState(false);
  const [zoneFilter, setZoneFilter] = useState("ALL");
  const [stationVisibleLimit, setStationVisibleLimit] = useState(60);

  const [fromStn, setFromStn] = useState("PNBE");
  const [toStn, setToStn] = useState("NDLS");
  const [betweenSearch, setBetweenSearch] = useState({ from: "PNBE", to: "NDLS" });

  const betweenQuery = useQuery({
    queryKey: ["trains-between", betweenSearch.from, betweenSearch.to],
    queryFn: () => api.getTrainsBetween(betweenSearch.from, betweenSearch.to),
    enabled: activeTab === "between" && Boolean(betweenSearch.from && betweenSearch.to),
  });

  const {
    data: trains = [],
    isLoading: trainsLoading,
    error: trainsError,
  } = useQuery({
    queryKey: ["all-trains"],
    queryFn: () => api.listTrains(3000),
    staleTime: 5 * 60_000,
  });

  const {
    data: stations = [],
    isLoading: stationsLoading,
    error: stationsError,
  } = useQuery({
    queryKey: ["all-stations"],
    queryFn: () => api.listStations(false, 7000),
    staleTime: 5 * 60_000,
  });

  const stationByCode = useMemo(() => {
    const map = {};
    for (const s of stations) map[s.code] = s;
    return map;
  }, [stations]);

  const trainTypes = useMemo(() => {
    const set = new Set(trains.map((t) => t.type));
    return ["ALL", ...Array.from(set)];
  }, [trains]);

  const zones = useMemo(() => {
    const set = new Set(stations.map((s) => s.zone).filter(Boolean));
    return ["ALL", ...Array.from(set).sort()];
  }, [stations]);

  const junctionCount = useMemo(
    () => stations.filter((s) => s.is_junction).length,
    [stations]
  );

  const filteredTrains = useMemo(() => {
    const q = trainQuery.trim().toLowerCase();
    return trains.filter((t) => {
      if (typeFilter !== "ALL" && t.type !== typeFilter) return false;
      if (!q) return true;
      const srcName = stationByCode[t.source_code]?.name?.toLowerCase() || "";
      const dstName = stationByCode[t.destination_code]?.name?.toLowerCase() || "";
      return (
        t.number.toLowerCase().includes(q) ||
        t.name.toLowerCase().includes(q) ||
        (t.name_hi && t.name_hi.toLowerCase().includes(q)) ||
        t.source_code.toLowerCase().includes(q) ||
        t.destination_code.toLowerCase().includes(q) ||
        srcName.includes(q) ||
        dstName.includes(q)
      );
    });
  }, [trains, trainQuery, typeFilter, stationByCode]);

  const filteredStations = useMemo(() => {
    const q = stationQuery.trim().toLowerCase();
    return stations.filter((s) => {
      if (junctionsOnly && !s.is_junction) return false;
      if (zoneFilter !== "ALL" && s.zone !== zoneFilter) return false;
      if (!q) return true;
      return (
        s.code.toLowerCase().includes(q) ||
        s.name.toLowerCase().includes(q) ||
        (s.name_hi && s.name_hi.toLowerCase().includes(q)) ||
        (s.name_mr && s.name_mr.toLowerCase().includes(q)) ||
        s.state.toLowerCase().includes(q) ||
        s.zone.toLowerCase().includes(q)
      );
    });
  }, [stations, stationQuery, junctionsOnly, zoneFilter]);

  return (
    <div className="max-w-4xl mx-auto space-y-4 pb-4">
      {/* Hero Summary Banner */}
      <div className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-4 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h1 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Compass className="w-5 h-5 text-blue-700" />
              Indian Railways Network Explorer
            </h1>
            <p className="text-xs text-slate-600 mt-0.5">
              Browse every train number, train name, station, junction, route, and platform.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="bg-blue-50 border border-blue-100 rounded-xl px-3 py-1.5">
              <div className="text-sm font-bold text-blue-900">{trains.length || "—"}</div>
              <div className="text-[10px] font-medium text-blue-700">Trains</div>
            </div>
            <div className="bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5">
              <div className="text-sm font-bold text-slate-900">{stations.length || "—"}</div>
              <div className="text-[10px] font-medium text-slate-600">Stations</div>
            </div>
            <div className="bg-amber-50 border border-amber-200 rounded-xl px-3 py-1.5">
              <div className="text-sm font-bold text-amber-900">{junctionCount || "—"}</div>
              <div className="text-[10px] font-medium text-amber-700">Junctions</div>
            </div>
          </div>
        </div>

        {/* Sub-navigation Tabs */}
        <div className="flex flex-wrap gap-2 mt-4 pt-3 border-t border-slate-200/80">
          <button
            type="button"
            onClick={() => setActiveTab("trains")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              activeTab === "trains"
                ? "bg-blue-900 text-white shadow-sm"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            <Train className="w-3.5 h-3.5" />
            All Trains &amp; Routes ({filteredTrains.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("between")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              activeTab === "between"
                ? "bg-blue-900 text-white shadow-sm"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            <RouteIcon className="w-3.5 h-3.5" />
            Find Trains (From → To)
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("stations")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              activeTab === "stations"
                ? "bg-blue-900 text-white shadow-sm"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            <MapPin className="w-3.5 h-3.5" />
            Stations &amp; Junctions ({filteredStations.length})
          </button>
        </div>
      </div>

      {/* TRAINS & ROUTES TAB */}
      {activeTab === "trains" && (
        <div className="space-y-3">
          <div className="bg-white/95 backdrop-blur-md border border-slate-200 rounded-2xl p-3 shadow-sm space-y-2.5">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={trainQuery}
                onChange={(e) => setTrainQuery(e.target.value)}
                placeholder="Filter by train no, train name, or station (e.g. 12951, Rajdhani, Pune)..."
                className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {trainTypes.map((tp) => (
                <button
                  key={tp}
                  type="button"
                  onClick={() => setTypeFilter(tp)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium border transition ${
                    typeFilter === tp
                      ? "bg-blue-900 text-white border-blue-900"
                      : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100"
                  }`}
                >
                  {tp === "ALL" ? "All Types" : tp}
                </button>
              ))}
            </div>
          </div>

          {trainsLoading && (
            <div className="bg-white/95 rounded-2xl p-6 text-center text-sm text-slate-500 border border-slate-200">
              Loading all trains...
            </div>
          )}
          {trainsError && (
            <div className="bg-red-50 rounded-2xl p-4 text-xs text-red-700 border border-red-200">
              Failed to load trains: {trainsError.message}
            </div>
          )}

          <div className="space-y-2.5">
            {filteredTrains.slice(0, trainVisibleLimit).map((train) => {
              const isExpanded = expandedTrain === train.number;
              const badgeClass =
                TRAIN_TYPE_COLORS[train.type] || "bg-slate-100 text-slate-700 border-slate-200";
              const srcName = stationByCode[train.source_code]?.name;
              const dstName = stationByCode[train.destination_code]?.name;

              return (
                <div
                  key={train.number}
                  className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-3.5 shadow-sm transition hover:border-blue-300"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-md bg-blue-900 text-white">
                          {train.number}
                        </span>
                        <h2 className="font-semibold text-sm text-slate-900 truncate">
                          {train.name}
                        </h2>
                        <span
                          className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${badgeClass}`}
                        >
                          {train.type}
                        </span>
                      </div>
                      {train.name_hi && (
                        <p className="text-[11px] text-slate-500 mt-0.5">{train.name_hi}</p>
                      )}
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1.5 text-xs text-slate-600">
                        <span className="font-medium text-slate-800">
                          {train.source_code}
                          {srcName ? ` (${srcName})` : ""} → {train.destination_code}
                          {dstName ? ` (${dstName})` : ""}
                        </span>
                        <span>• {Math.round(train.avg_speed_kmph)} km/h avg</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedTrain(isExpanded ? null : train.number)
                        }
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold bg-blue-50 text-blue-800 border border-blue-200 hover:bg-blue-100"
                      >
                        <RouteIcon className="w-3.5 h-3.5" />
                        {isExpanded ? "Hide Route" : "Route & Platforms"}
                        {isExpanded ? (
                          <ChevronUp className="w-3.5 h-3.5" />
                        ) : (
                          <ChevronDown className="w-3.5 h-3.5" />
                        )}
                      </button>
                      <Link
                        to={`/track?train=${train.number}`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-900 text-white hover:bg-slate-800"
                      >
                        Track
                      </Link>
                    </div>
                  </div>

                  {/* Runs On & Classes */}
                  <div className="mt-2.5 pt-2 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <div className="flex items-center gap-1">
                      <span className="text-slate-500 mr-1">Runs:</span>
                      {DAY_LABELS.map((day, idx) => {
                        const runs = train.runs_on?.[idx] === "1";
                        return (
                          <span
                            key={`${train.number}-d-${idx}`}
                            className={`w-5 h-5 inline-flex items-center justify-center rounded text-[10px] font-semibold ${
                              runs
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-slate-100 text-slate-400"
                            }`}
                          >
                            {day}
                          </span>
                        );
                      })}
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {train.classes_available.map((cls) => (
                        <span
                          key={cls}
                          className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]"
                        >
                          {cls}
                        </span>
                      ))}
                    </div>
                  </div>

                  {isExpanded && <TrainRoutePanel trainNumber={train.number} />}
                </div>
              );
            })}
            {filteredTrains.length > trainVisibleLimit && (
              <button
                type="button"
                onClick={() => setTrainVisibleLimit((n) => n + 50)}
                className="w-full py-2.5 rounded-xl bg-white/95 border border-slate-200 text-xs font-semibold text-blue-800 hover:bg-blue-50 shadow-sm"
              >
                Show more trains ({filteredTrains.length - trainVisibleLimit} remaining)
              </button>
            )}
          </div>
        </div>
      )}

      {/* FIND TRAINS BETWEEN STATIONS TAB */}
      {activeTab === "between" && (
        <div className="space-y-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (fromStn.trim() && toStn.trim()) {
                setBetweenSearch({ from: fromStn.trim(), to: toStn.trim() });
              }
            }}
            className="bg-white/95 backdrop-blur-md border border-slate-200 rounded-2xl p-3.5 shadow-sm space-y-2.5"
          >
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <input
                type="text"
                value={fromStn}
                onChange={(e) => setFromStn(e.target.value)}
                placeholder="From (e.g. PNBE, Patna, PUNE)"
                className="px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
              />
              <input
                type="text"
                value={toStn}
                onChange={(e) => setToStn(e.target.value)}
                placeholder="To (e.g. NDLS, LTT, SBC)"
                className="px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-blue-900 text-white text-sm font-semibold hover:bg-blue-950 transition"
              >
                Find Trains
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="text-slate-500">Popular routes:</span>
              {[
                ["PNBE", "NDLS", "Patna → Delhi"],
                ["PPTA", "LTT", "Patna → Mumbai"],
                ["DNR", "PUNE", "Patna → Pune"],
                ["DNR", "SBC", "Patna → Bengaluru"],
                ["PUNE", "NDLS", "Pune → Delhi"],
              ].map(([f, t, label]) => (
                <button
                  key={label}
                  type="button"
                  onClick={() => {
                    setFromStn(f);
                    setToStn(t);
                    setBetweenSearch({ from: f, to: t });
                  }}
                  className="px-2.5 py-0.5 rounded-full bg-slate-100 hover:bg-blue-50 text-slate-700 border border-slate-200 font-medium"
                >
                  {label}
                </button>
              ))}
            </div>
          </form>

          {betweenQuery.isLoading && (
            <div className="bg-white/95 rounded-2xl p-6 text-center text-sm text-slate-500 border border-slate-200">
              Searching direct trains...
            </div>
          )}

          {betweenQuery.data && betweenQuery.data.length === 0 && (
            <div className="bg-white/95 rounded-2xl p-6 text-center text-sm text-slate-500 border border-slate-200">
              No direct trains found between {betweenSearch.from} and {betweenSearch.to}.
            </div>
          )}

          <div className="space-y-2">
            {(betweenQuery.data || []).map((item) => (
              <div
                key={`${item.train.number}-${item.from_station_code}-${item.to_station_code}`}
                className="bg-white/95 backdrop-blur-md border border-slate-200 rounded-2xl p-3.5 shadow-sm flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2"
              >
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-blue-900 text-white">
                      {item.train.number}
                    </span>
                    <span className="font-semibold text-sm text-slate-900">{item.train.name}</span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold">
                      {item.train.type}
                    </span>
                  </div>
                  <div className="text-xs text-slate-600 mt-1">
                    <strong>{item.from_station_code}</strong> ({formatTime(item.departure_time)}) →{" "}
                    <strong>{item.to_station_code}</strong> ({formatTime(item.arrival_time)}) •{" "}
                    {Math.round(item.distance_km)} km
                  </div>
                </div>
                <Link
                  to={`/track?train=${item.train.number}`}
                  className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 text-center"
                >
                  Track Live →
                </Link>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* STATIONS & JUNCTIONS TAB */}
      {activeTab === "stations" && (
        <div className="space-y-3">
          <div className="bg-white/95 backdrop-blur-md border border-slate-200 rounded-2xl p-3 shadow-sm flex flex-col sm:flex-row gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={stationQuery}
                onChange={(e) => setStationQuery(e.target.value)}
                placeholder="Search station code, name (EN/HI/MR), state, or zone..."
                className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setJunctionsOnly((v) => !v)}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border transition ${
                  junctionsOnly
                    ? "bg-amber-500 text-white border-amber-500"
                    : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
                }`}
              >
                <GitBranch className="w-3.5 h-3.5" />
                Junctions Only
              </button>
              <select
                value={zoneFilter}
                onChange={(e) => setZoneFilter(e.target.value)}
                aria-label="Filter by railway zone"
                className="px-3 py-2 rounded-xl text-xs font-semibold border border-slate-200 bg-white text-slate-700"
              >
                {zones.map((z) => (
                  <option key={z} value={z}>
                    {z === "ALL" ? "All Zones" : `Zone: ${z}`}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {stationsLoading && (
            <div className="bg-white/95 rounded-2xl p-6 text-center text-sm text-slate-500 border border-slate-200">
              Loading all stations &amp; junctions...
            </div>
          )}
          {stationsError && (
            <div className="bg-red-50 rounded-2xl p-4 text-xs text-red-700 border border-red-200">
              Failed to load stations: {stationsError.message}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {filteredStations.slice(0, stationVisibleLimit).map((stn) => (
              <div
                key={stn.code}
                className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-3.5 shadow-sm flex items-start justify-between gap-2 hover:border-blue-300 transition"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-900 text-white">
                      {stn.code}
                    </span>
                    <h2 className="font-semibold text-sm text-slate-900 truncate">{stn.name}</h2>
                    {stn.is_junction && (
                      <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-200 text-[10px] font-semibold">
                        <GitBranch className="w-2.5 h-2.5" />
                        Junction
                      </span>
                    )}
                  </div>
                  {(stn.name_hi || stn.name_mr) && (
                    <p className="text-[11px] text-slate-500 mt-1 truncate">
                      {[stn.name_hi, stn.name_mr].filter(Boolean).join(" • ")}
                    </p>
                  )}
                  <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-slate-600">
                    <span>{stn.state}</span>
                    <span>• Zone: {stn.zone}</span>
                    <span className="font-mono text-[10px] text-slate-400">
                      {stn.latitude != null && stn.longitude != null
                        ? `(${stn.latitude.toFixed(2)}, ${stn.longitude.toFixed(2)})`
                        : "Coordinates unavailable"}
                    </span>
                  </div>
                </div>
                <Link
                  to={`/board?station=${stn.code}`}
                  className="shrink-0 px-2.5 py-1.5 rounded-xl text-[11px] font-semibold bg-blue-50 text-blue-800 border border-blue-200 hover:bg-blue-100"
                >
                  Board →
                </Link>
              </div>
            ))}
          </div>
          {filteredStations.length > stationVisibleLimit && (
            <button
              type="button"
              onClick={() => setStationVisibleLimit((n) => n + 60)}
              className="w-full py-2.5 rounded-xl bg-white/95 border border-slate-200 text-xs font-semibold text-blue-800 hover:bg-blue-50 shadow-sm"
            >
              Show more stations ({filteredStations.length - stationVisibleLimit} remaining)
            </button>
          )}
        </div>
      )}
    </div>
  );
}
