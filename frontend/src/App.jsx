import { Suspense, lazy } from "react";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Building2, Compass, MessageSquare, Train } from "lucide-react";
import LanguageSwitcher from "./components/LanguageSwitcher.jsx";
import TrainBackgroundSim from "./components/TrainBackgroundSim.jsx";
import Home from "./pages/Home.jsx";
import { useStrings } from "./i18n/index.js";

const TrackTrain = lazy(() => import("./pages/TrackTrain.jsx"));
const StationBoard = lazy(() => import("./pages/StationBoard.jsx"));
const Directory = lazy(() => import("./pages/Directory.jsx"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 2,
      staleTime: 30_000,
    },
  },
});

function Shell() {
  const t = useStrings();
  const navClass = ({ isActive }) =>
    `flex flex-col items-center justify-center py-1.5 px-2 rounded-xl text-[11px] font-medium flex-1 transition ${
      isActive
        ? "text-blue-900 bg-blue-50/90 font-semibold shadow-sm"
        : "text-slate-500 hover:text-slate-800 hover:bg-slate-100/70"
    }`;

  return (
    <div className="min-h-dvh flex flex-col relative">
      <TrainBackgroundSim />

      <header className="bg-gradient-to-r from-slate-950 via-blue-950 to-indigo-950 text-white px-3.5 py-2.5 shadow-lg border-b border-blue-700/40 sticky top-0 z-20">
        <div className="max-w-4xl mx-auto flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 shadow-inner border border-white/15 flex items-center justify-center shrink-0">
              <Train className="w-4.5 h-4.5 text-white" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-bold text-base tracking-tight truncate">{t.appTitle}</span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/20 border border-emerald-400/40 text-[9px] font-semibold text-emerald-200 uppercase tracking-wider">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                  Live
                </span>
              </div>
              <p className="text-[10px] text-blue-200/80 truncate hidden sm:block">
                {t.subtitle}
              </p>
            </div>
          </div>
          <LanguageSwitcher />
        </div>
      </header>

      <main className="flex-1 px-3 py-3.5 relative z-10">
        <Suspense
          fallback={
            <div className="max-w-4xl mx-auto p-6 text-center text-sm text-slate-600 bg-white/95 rounded-2xl border border-slate-200 shadow-sm">
              Loading...
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/track" element={<TrackTrain />} />
            <Route path="/board" element={<StationBoard />} />
            <Route path="/directory" element={<Directory />} />
          </Routes>
        </Suspense>
      </main>

      <nav
        className="bg-white/95 backdrop-blur-md border-t border-slate-200/90 sticky bottom-0 z-20 px-2 py-1 shadow-[0_-4px_20px_rgba(15,23,42,0.05)]"
        aria-label="Primary navigation"
      >
        <div className="max-w-4xl mx-auto flex gap-1">
          <NavLink to="/" end className={navClass}>
            <MessageSquare className="w-4 h-4 mb-0.5" />
            <span>{t.navChat}</span>
          </NavLink>
          <NavLink to="/track" className={navClass}>
            <Train className="w-4 h-4 mb-0.5" />
            <span>{t.navTrack}</span>
          </NavLink>
          <NavLink to="/board" className={navClass}>
            <Building2 className="w-4 h-4 mb-0.5" />
            <span>{t.navBoard}</span>
          </NavLink>
          <NavLink to="/directory" className={navClass}>
            <Compass className="w-4 h-4 mb-0.5" />
            <span>{t.navDirectory}</span>
          </NavLink>
        </div>
      </nav>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Shell />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
