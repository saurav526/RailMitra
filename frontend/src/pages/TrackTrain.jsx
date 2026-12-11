import { Suspense, lazy, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { MapPin, RefreshCw, Search } from "lucide-react";
import { api } from "../api/client.js";
import BoardingProgressTracker from "../components/BoardingProgressTracker.jsx";
import JourneyTools from "../components/JourneyTools.jsx";
import RouteTimeline from "../components/RouteTimeline.jsx";
import TrainStatusCard from "../components/TrainStatusCard.jsx";
import { useLiveStatus } from "../hooks/useLiveStatus.js";
import { useStrings } from "../i18n/index.js";

const LiveMap = lazy(() => import("../components/LiveMap.jsx"));

export default function TrackTrain() {
  const [params, setParams] = useSearchParams();
  const initialTrain = params.get("train") || "12951";
  const [input, setInput] = useState(initialTrain);
  const [activeTrain, setActiveTrain] = useState(initialTrain);
  const [showMap, setShowMap] = useState(false);
  const [boardingCode, setBoardingCode] = useState("");
  const [destCode, setDestCode] = useState("");
  const [alarmCode, setAlarmCode] = useState("");
  const t = useStrings();

  const { status, isLoading, error, refetch, location } = useLiveStatus(activeTrain, showMap);
  const { data: trainMeta } = useQuery({
    queryKey: ["train-meta", activeTrain],
    queryFn: () => api.getTrainMeta(activeTrain),
    enabled: Boolean(activeTrain),
    staleTime: 5 * 60_000,
  });

  useEffect(() => {
    const paramTrain = params.get("train");
    if (paramTrain && /^\d{5}$/.test(paramTrain) && paramTrain !== activeTrain) {
      setInput(paramTrain);
      setActiveTrain(paramTrain);
    }
  }, [params, activeTrain]);

  useEffect(() => {
    const stops = status?.stations || [];
    if (stops.length >= 2) {
      setBoardingCode((prev) =>
        stops.some((s) => s.station_code === prev) ? prev : stops[0].station_code
      );
      setDestCode((prev) =>
        stops.some((s) => s.station_code === prev) ? prev : stops[stops.length - 1].station_code
      );
    }
  }, [status]);

  const handleSearch = (e) => {
    e.preventDefault();
    const cleaned = input.trim();
    if (/^\d{5}$/.test(cleaned)) {
      setActiveTrain(cleaned);
      setParams({ train: cleaned });
    }
  };

  const quickTrains = ["12951", "12627", "12123", "22201"];

  return (
    <div className="max-w-4xl mx-auto space-y-3 pb-16">
      <div className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-3.5 shadow-sm space-y-2.5">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t.trackHint}
            maxLength={5}
            className="flex-1 bg-white border border-slate-300 rounded-xl px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-blue-900 text-white text-sm font-semibold flex items-center gap-1.5 hover:bg-blue-950 transition shadow-sm"
          >
            <Search className="w-4 h-4" />
            <span>{t.searchTrain}</span>
          </button>
        </form>
        <div className="flex items-center gap-1.5 flex-wrap text-[11px]">
          <span className="text-slate-500">Quick pick:</span>
          {quickTrains.map((no) => (
            <button
              key={no}
              type="button"
              onClick={() => {
                setInput(no);
                setActiveTrain(no);
                setParams({ train: no });
              }}
              className={`px-2.5 py-0.5 rounded-full font-mono border transition ${
                activeTrain === no
                  ? "bg-blue-900 text-white border-blue-900"
                  : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-blue-50"
              }`}
            >
              {no}
            </button>
          ))}
        </div>
      </div>

      {isLoading && (
        <div className="bg-white border border-slate-200 rounded-xl p-6 text-center text-sm text-slate-500">
          Loading live status...
        </div>
      )}

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800">
          {error.message}
        </div>
      )}

      {status && (
        <>
          <TrainStatusCard card={status} />

          <BoardingProgressTracker
            status={status}
            trainMeta={trainMeta}
            boardingCode={boardingCode}
            destCode={destCode}
            onChangeBoarding={setBoardingCode}
            onChangeDest={setDestCode}
          />

          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setShowMap((v) => !v)}
              className="px-3.5 py-2 rounded-xl bg-white/95 border border-slate-200 text-xs font-semibold text-slate-700 flex items-center gap-1.5 hover:bg-blue-50 shadow-sm"
            >
              <MapPin className="w-3.5 h-3.5 text-blue-700" />
              <span>{showMap ? t.hideMap : t.showMap}</span>
            </button>
            <button
              type="button"
              onClick={() => refetch()}
              className="px-3.5 py-2 rounded-xl bg-white/95 border border-slate-200 text-xs font-semibold text-slate-700 flex items-center gap-1.5 hover:bg-blue-50 shadow-sm"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Refresh</span>
            </button>
          </div>

          {showMap && (
            <Suspense
              fallback={
                <div className="bg-white/95 border border-slate-200 rounded-2xl p-6 text-center text-xs text-slate-500">
                  Loading map...
                </div>
              }
            >
              <LiveMap location={location} />
            </Suspense>
          )}

          <JourneyTools
            status={status}
            trainMeta={trainMeta}
            alarmCode={alarmCode}
            onSetAlarm={(code) => setAlarmCode((prev) => (prev === code ? "" : code))}
          />

          <RouteTimeline
            stations={status.stations}
            boardingCode={boardingCode}
            destCode={destCode}
            nextStationCode={status.next_station?.code}
            alarmCode={alarmCode}
            onSetAlarm={(code) => setAlarmCode((prev) => (prev === code ? "" : code))}
          />
        </>
      )}
    </div>
  );
}
