import { Suspense, lazy } from "react";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Building2, MessageSquare, Train } from "lucide-react";
import LanguageSwitcher from "./components/LanguageSwitcher.jsx";
import Home from "./pages/Home.jsx";
import { useStrings } from "./i18n/index.js";

const TrackTrain = lazy(() => import("./pages/TrackTrain.jsx"));
const StationBoard = lazy(() => import("./pages/StationBoard.jsx"));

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
    `flex flex-col items-center justify-center py-1.5 text-[11px] font-medium flex-1 ${
      isActive ? "text-blue-800" : "text-slate-500"
    }`;

  return (
    <div className="min-h-dvh flex flex-col bg-slate-50">
      <header className="bg-blue-900 text-white px-3 py-2.5 shadow-sm sticky top-0 z-20">
        <div className="max-w-2xl mx-auto flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <Train className="w-5 h-5 text-blue-200 shrink-0" />
            <span className="font-bold text-base tracking-tight truncate">{t.appTitle}</span>
          </div>
          <LanguageSwitcher />
        </div>
      </header>

      <main className="flex-1 px-3 py-3">
        <Suspense
          fallback={
            <div className="max-w-2xl mx-auto p-6 text-center text-sm text-slate-500">
              Loading...
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/track" element={<TrackTrain />} />
            <Route path="/board" element={<StationBoard />} />
          </Routes>
        </Suspense>
      </main>

      <nav
        className="bg-white border-t border-slate-200 sticky bottom-0 z-20"
        aria-label="Primary navigation"
      >
        <div className="max-w-2xl mx-auto flex">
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
