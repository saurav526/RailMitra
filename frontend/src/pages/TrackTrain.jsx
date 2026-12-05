import { Suspense, lazy, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { MapPin, RefreshCw, Search } from "lucide-react";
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
  const t = useStrings();

  const { status, isLoading, error, refetch, location } = useLiveStatus(activeTrain, showMap);

  const handleSearch = (e) => {
    e.preventDefault();
    const cleaned = input.trim();
    if (/^\d{5}$/.test(cleaned)) {
      setActiveTrain(cleaned);
      setParams({ train: cleaned });
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-3 pb-16">
      <form onSubmit={handleSearch} className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t.trackHint}
          maxLength={5}
          className="flex-1 bg-white border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
        />
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-blue-800 text-white text-sm font-medium flex items-center gap-1.5 hover:bg-blue-900"
        >
          <Search className="w-4 h-4" />
          <span>{t.searchTrain}</span>
        </button>
      </form>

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

          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setShowMap((v) => !v)}
              className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-medium text-slate-700 flex items-center gap-1.5 hover:bg-slate-50"
            >
              <MapPin className="w-3.5 h-3.5 text-blue-700" />
              <span>{showMap ? t.hideMap : t.showMap}</span>
            </button>
            <button
              type="button"
              onClick={() => refetch()}
              className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-medium text-slate-700 flex items-center gap-1.5 hover:bg-slate-50"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Refresh</span>
            </button>
          </div>

          {showMap && (
            <Suspense
              fallback={
                <div className="bg-white border border-slate-200 rounded-xl p-6 text-center text-xs text-slate-500">
                  Loading map...
                </div>
              }
            >
              <LiveMap location={location} />
            </Suspense>
          )}

          <RouteTimeline stations={status.stations} />
        </>
      )}
    </div>
  );
}
