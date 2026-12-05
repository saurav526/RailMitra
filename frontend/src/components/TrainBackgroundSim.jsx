/**
 * Lightweight, GPU-accelerated running train background simulation.
 * Pure CSS + inline SVG so it stays fast on low-end mobile devices and slow 3G.
 */
export default function TrainBackgroundSim() {
  return (
    <div
      aria-hidden="true"
      className="fixed inset-0 z-0 pointer-events-none overflow-hidden select-none bg-gradient-to-b from-slate-100 via-sky-50/90 to-blue-100/75"
    >
      {/* Subtle architectural railway network grid */}
      <div
        className="absolute inset-0 opacity-[0.18]"
        style={{
          backgroundImage:
            "radial-gradient(circle at 1px 1px, rgb(30 58 138 / 0.25) 1px, transparent 0)",
          backgroundSize: "28px 28px",
        }}
      />

      {/* Ambient sky glow */}
      <div className="absolute -top-24 left-1/2 -translate-x-1/2 w-[720px] h-[280px] rounded-full bg-blue-300/20 blur-3xl" />

      {/* Distant horizon railway bridge & signal gantry */}
      <div className="absolute inset-x-0 bottom-20 h-44 opacity-55">
        <svg
          viewBox="0 0 1440 180"
          preserveAspectRatio="none"
          className="w-full h-full text-slate-300/70"
        >
          {/* Distant bridge arches */}
          <path
            d="M0 130 Q90 85 180 130 T360 130 T540 130 T720 130 T900 130 T1080 130 T1260 130 T1440 130 L1440 180 L0 180 Z"
            fill="currentColor"
            opacity="0.35"
          />
          {/* Overhead OHE catenary wire */}
          <line x1="0" y1="36" x2="1440" y2="36" stroke="#94a3b8" strokeWidth="1.2" opacity="0.5" />
          <line x1="0" y1="48" x2="1440" y2="48" stroke="#64748b" strokeWidth="1" opacity="0.45" />
          {/* OHE masts */}
          {[120, 360, 600, 840, 1080, 1320].map((x) => (
            <g key={x} stroke="#64748b" strokeWidth="2" opacity="0.45">
              <line x1={x} y1="26" x2={x} y2="145" />
              <line x1={x} y1="34" x2={x + 18} y2="34" />
            </g>
          ))}
        </svg>

        {/* Pulsing railway signal light */}
        <div className="absolute right-[14%] top-4 flex flex-col items-center">
          <div className="w-3 h-7 rounded-full bg-slate-700/80 border border-slate-500/60 flex flex-col items-center justify-around py-1 shadow-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-rail-signal shadow-[0_0_8px_#34d399]" />
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400/50" />
          </div>
          <div className="w-0.5 h-16 bg-slate-500/50" />
        </div>
      </div>

      {/* Distant opposing Rajdhani train (subtle, slower) */}
      <div className="absolute inset-x-0 bottom-36 h-10 overflow-hidden opacity-35">
        <div className="animate-rail-train-slow w-[340px] h-8">
          <svg viewBox="0 0 340 32" className="w-full h-full">
            <rect x="6" y="8" width="90" height="16" rx="4" fill="#991b1b" />
            <rect x="102" y="8" width="90" height="16" rx="3" fill="#b91c1c" />
            <rect x="198" y="8" width="90" height="16" rx="3" fill="#b91c1c" />
            <path d="M292 8 L328 11 Q336 14 334 24 L292 24 Z" fill="#7f1d1d" />
            <rect x="14" y="12" width="74" height="5" rx="1" fill="#fde68a" opacity="0.8" />
            <rect x="110" y="12" width="74" height="5" rx="1" fill="#fde68a" opacity="0.8" />
            <rect x="206" y="12" width="74" height="5" rx="1" fill="#fde68a" opacity="0.8" />
          </svg>
        </div>
      </div>

      {/* Foreground animated railway track & sleepers */}
      <div className="absolute inset-x-0 bottom-14 h-8 overflow-hidden opacity-75">
        {/* Continuous rails */}
        <div className="absolute inset-x-0 top-3 h-[2px] bg-slate-500/60" />
        <div className="absolute inset-x-0 top-5 h-[2.5px] bg-slate-600/70" />
        {/* Scrolling sleeper ties */}
        <div
          className="animate-rail-sleepers flex gap-9 w-[calc(100%+96px)] pt-2.5"
          style={{ willChange: "transform" }}
        >
          {Array.from({ length: 48 }).map((_, idx) => (
            <span
              key={idx}
              className="w-3 h-3.5 bg-slate-500/45 rounded-[1px] shrink-0 -skew-x-12"
            />
          ))}
        </div>
      </div>

      {/* Main Vande Bharat Express simulation gliding across the track */}
      <div className="absolute inset-x-0 bottom-[62px] h-14 overflow-hidden opacity-80">
        <div className="animate-rail-train w-[440px] h-12">
          <svg viewBox="0 0 440 48" className="w-full h-full drop-shadow-md">
            <defs>
              <linearGradient id="headlightCone" x1="0%" y1="50%" x2="100%" y2="50%">
                <stop offset="0%" stopColor="#fde047" stopOpacity="0.55" />
                <stop offset="100%" stopColor="#fde047" stopOpacity="0" />
              </linearGradient>
              <linearGradient id="vbBody" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor="#f8fafc" />
                <stop offset="65%" stopColor="#e2e8f0" />
                <stop offset="100%" stopColor="#1e3a8a" />
              </linearGradient>
            </defs>

            {/* Glowing headlight beam */}
            <polygon points="416,28 440,18 440,40" fill="url(#headlightCone)" />

            {/* Pantograph */}
            <path
              d="M335 12 L344 4 L354 12 M340 4 L348 4"
              stroke="#475569"
              strokeWidth="1.6"
              fill="none"
            />

            {/* Coach 1 */}
            <rect x="6" y="13" width="102" height="24" rx="4" fill="url(#vbBody)" stroke="#1e3a8a" strokeWidth="1" />
            <rect x="6" y="29" width="102" height="4" fill="#1d4ed8" />
            <rect x="14" y="17" width="86" height="7" rx="2" fill="#0f172a" opacity="0.85" />
            <rect x="16" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="34" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="52" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="70" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />

            {/* Coach 2 */}
            <rect x="112" y="13" width="102" height="24" rx="3" fill="url(#vbBody)" stroke="#1e3a8a" strokeWidth="1" />
            <rect x="112" y="29" width="102" height="4" fill="#1d4ed8" />
            <rect x="120" y="17" width="86" height="7" rx="2" fill="#0f172a" opacity="0.85" />
            <rect x="122" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="140" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="158" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="176" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />

            {/* Coach 3 */}
            <rect x="218" y="13" width="102" height="24" rx="3" fill="url(#vbBody)" stroke="#1e3a8a" strokeWidth="1" />
            <rect x="218" y="29" width="102" height="4" fill="#1d4ed8" />
            <rect x="226" y="17" width="86" height="7" rx="2" fill="#0f172a" opacity="0.85" />
            <rect x="228" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="246" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="264" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />
            <rect x="282" y="18.5" width="14" height="4" rx="1" fill="#38bdf8" opacity="0.7" />

            {/* Aerodynamic Locomotive Nose */}
            <path
              d="M324 13 L386 13 Q412 15 418 33 L418 37 L324 37 Z"
              fill="url(#vbBody)"
              stroke="#1e3a8a"
              strokeWidth="1"
            />
            <path d="M324 29 L416 29 L418 33 L324 33 Z" fill="#f97316" />
            <path d="M380 16 L402 18 L407 25 L380 25 Z" fill="#0f172a" opacity="0.9" />
            <rect x="332" y="17" width="42" height="7" rx="2" fill="#0f172a" opacity="0.85" />
            <circle cx="414" cy="29" r="2.6" fill="#fef08a" />

            {/* Bogies / wheels */}
            {[26, 86, 132, 192, 238, 298, 344, 392].map((wx) => (
              <g key={wx} fill="#1e293b">
                <circle cx={wx} cy="39" r="3" />
                <circle cx={wx + 10} cy="39" r="3" />
              </g>
            ))}
          </svg>
        </div>
      </div>
    </div>
  );
}
