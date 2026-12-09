import { useMemo, useState } from "react";
import {
  Bell,
  CheckCircle2,
  IndianRupee,
  PhoneCall,
  Plus,
  Share2,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Trash2,
  UtensilsCrossed,
} from "lucide-react";

const FOOD_MENU = [
  { id: "thali-veg", name: "Maharaja Veg Thali", price: 180, cat: "Thali", veg: true },
  { id: "thali-jain", name: "Jain Special Thali (No Onion/Garlic)", price: 195, cat: "Jain", veg: true },
  { id: "biryani-veg", name: "Hyderabadi Veg Dum Biryani", price: 160, cat: "Biryani", veg: true },
  { id: "biryani-chk", name: "Chicken Dum Biryani + Raita", price: 220, cat: "Biryani", veg: false },
  { id: "poha-tea", name: "Kanda Poha + Masala Chai", price: 75, cat: "Snacks", veg: true },
  { id: "samosa-chai", name: "2 Samosa + Ginger Chai", price: 65, cat: "Snacks", veg: true },
  { id: "paneer-roll", name: "Paneer Tikka Kathi Roll", price: 130, cat: "Snacks", veg: true },
  { id: "water-coffee", name: "Rail Neer (1L) + Hot Filter Coffee", price: 45, cat: "Beverages", veg: true },
];

function buildCoachComposition(classes = []) {
  const coaches = [
    { code: "ENG", cls: "LOCO", color: "bg-slate-900 text-white" },
    { code: "SLR", cls: "GUARD", color: "bg-slate-200 text-slate-700" },
  ];
  if (classes.includes("1A")) coaches.push({ code: "H1", cls: "1A", color: "bg-rose-100 text-rose-900 border-rose-300" });
  if (classes.includes("2A")) coaches.push({ code: "A1", cls: "2A", color: "bg-purple-100 text-purple-900 border-purple-300" });
  if (classes.includes("3A")) {
    coaches.push(
      { code: "B1", cls: "3A", color: "bg-blue-100 text-blue-900 border-blue-300" },
      { code: "B2", cls: "3A", color: "bg-blue-100 text-blue-900 border-blue-300" },
      { code: "B3", cls: "3A", color: "bg-blue-100 text-blue-900 border-blue-300" }
    );
  }
  if (classes.includes("EC")) coaches.push({ code: "E1", cls: "EC", color: "bg-indigo-100 text-indigo-900 border-indigo-300" });
  if (classes.includes("CC")) {
    coaches.push(
      { code: "C1", cls: "CC", color: "bg-sky-100 text-sky-900 border-sky-300" },
      { code: "C2", cls: "CC", color: "bg-sky-100 text-sky-900 border-sky-300" }
    );
  }
  if (classes.includes("SL")) {
    coaches.push(
      { code: "PC", cls: "PANTRY", color: "bg-amber-100 text-amber-900 border-amber-300" },
      { code: "S1", cls: "SL", color: "bg-emerald-100 text-emerald-900 border-emerald-300" },
      { code: "S2", cls: "SL", color: "bg-emerald-100 text-emerald-900 border-emerald-300" }
    );
  }
  if (classes.includes("2S") || coaches.length <= 3) {
    coaches.push({ code: "D1", cls: "2S", color: "bg-teal-100 text-teal-900 border-teal-300" });
  }
  coaches.push({ code: "GEN", cls: "UR", color: "bg-slate-200 text-slate-700" });
  return coaches;
}

function getBerthType(seatStr, cls) {
  const seat = Number(seatStr);
  if (!Number.isInteger(seat) || seat < 1 || seat > 120) return null;
  if (cls === "CC" || cls === "EC" || cls === "2S") {
    const mod = (seat - 1) % 5;
    if (mod === 0 || mod === 4) return "Window Seat (WS)";
    if (mod === 2 || mod === 3) return "Aisle Seat";
    return "Middle Seat";
  }
  if (cls === "2A") {
    const mod = (seat - 1) % 6;
    return ["Lower Berth (LB)", "Upper Berth (UB)", "Lower Berth (LB)", "Upper Berth (UB)", "Side Lower (SL)", "Side Upper (SU)"][mod];
  }
  const mod = (seat - 1) % 8;
  return [
    "Lower Berth (LB)",
    "Middle Berth (MB)",
    "Upper Berth (UB)",
    "Lower Berth (LB)",
    "Middle Berth (MB)",
    "Upper Berth (UB)",
    "Side Lower (SL)",
    "Side Upper (SU)",
  ][mod];
}

/** @param {{status: any, trainMeta?: any, segmentDistanceKm?: number, alarmCode?: string, onSetAlarm?: (c: string) => void}} props */
export default function JourneyTools({
  status,
  trainMeta,
  segmentDistanceKm = 0,
  alarmCode,
  onSetAlarm,
}) {
  const [tab, setTab] = useState("food");
  const [foodCat, setFoodCat] = useState("All");
  const [coach, setCoach] = useState("B2");
  const [seat, setSeat] = useState("34");
  const [deliveryStation, setDeliveryStation] = useState("");
  const [cart, setCart] = useState({});
  const [placedOrder, setPlacedOrder] = useState(null);

  const [seatInput, setSeatInput] = useState("34");
  const [seatClass, setSeatClass] = useState("3A");
  const [pnrInput, setPnrInput] = useState("");
  const [copiedShare, setCopiedShare] = useState(false);

  const coaches = useMemo(
    () => buildCoachComposition(trainMeta?.classes_available || ["1A", "2A", "3A", "SL"]),
    [trainMeta]
  );

  const upcomingStops = useMemo(() => {
    const list = (status?.stations || []).filter((s) => !s.has_departed);
    return list.length > 0 ? list : status?.stations || [];
  }, [status]);

  const effectiveDeliveryStation = deliveryStation || upcomingStops[0]?.station_code || "";

  const filteredMenu = useMemo(
    () => (foodCat === "All" ? FOOD_MENU : FOOD_MENU.filter((m) => m.cat === foodCat)),
    [foodCat]
  );

  const cartTotal = useMemo(
    () =>
      Object.entries(cart).reduce((sum, [id, qty]) => {
        const item = FOOD_MENU.find((m) => m.id === id);
        return sum + (item ? item.price * qty : 0);
      }, 0),
    [cart]
  );

  const berthInfo = useMemo(() => getBerthType(seatInput, seatClass), [seatInput, seatClass]);

  const dist = Math.max(50, Math.round(segmentDistanceKm || status?.distance_covered_km + status?.distance_remaining_km || 450));
  const fares = useMemo(
    () => [
      { cls: "2S", price: Math.round(dist * 0.45 + 30) },
      { cls: "SL", price: Math.round(dist * 0.68 + 60) },
      { cls: "3A", price: Math.round(dist * 1.65 + 150) },
      { cls: "2A", price: Math.round(dist * 2.35 + 220) },
      { cls: "1A", price: Math.round(dist * 3.9 + 350) },
    ],
    [dist]
  );

  const handlePlaceOrder = (e) => {
    e.preventDefault();
    if (cartTotal <= 0 || !coach.trim() || !seat.trim()) return;
    const orderId = `RM-FOOD-${Math.floor(1000 + Math.random() * 9000)}`;
    setPlacedOrder({
      orderId,
      station: effectiveDeliveryStation,
      coach: coach.toUpperCase(),
      seat,
      total: cartTotal,
    });
    setCart({});
  };

  const handleShareStatus = async () => {
    const summary = `Train ${status.train_no} ${status.train_name}: ${
      status.status === "cancelled"
        ? "CANCELLED"
        : status.delay_minutes > 0
        ? `Running ${status.delay_minutes}m late`
        : "On time"
    }. Last crossed: ${status.last_crossed_station?.name || "Origin"}. Next: ${
      status.next_station?.name || "Destination"
    }${status.expected_platform ? ` (PF ${status.expected_platform})` : ""}.`;
    try {
      await navigator.clipboard.writeText(summary);
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2500);
    } catch {
      setCopiedShare(false);
    }
  };

  return (
    <div className="bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-2xl p-4 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-blue-700" />
          <h2 className="text-sm font-bold text-slate-900">Smart Traveller Suite</h2>
        </div>
        <button
          type="button"
          onClick={handleShareStatus}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-blue-50 text-xs font-semibold text-slate-700 hover:text-blue-900 transition"
        >
          <Share2 className="w-3.5 h-3.5" />
          {copiedShare ? "Copied!" : "Share Live Status"}
        </button>
      </div>

      {/* Feature Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-3">
        {[
          { id: "food", label: "Order Food at Seat", icon: UtensilsCrossed },
          { id: "coach", label: "Coach & Berth Map", icon: ShieldCheck },
          { id: "tools", label: "Alarm, Fare & PNR", icon: Bell },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                tab === t.id
                  ? "bg-blue-900 text-white shadow-sm"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: ORDER FOOD FROM SEAT */}
      {tab === "food" && (
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-2 flex-wrap bg-amber-50/90 border border-amber-200 rounded-xl px-3 py-2 text-[11px] text-amber-900">
            <span>
              <strong>Seat Delivery E-Catering (Demo Simulation):</strong> Pick an upcoming stop &amp; enter Coach/Seat.
            </span>
          </div>

          {placedOrder && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 flex items-start gap-2.5 text-xs text-emerald-900">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <div className="font-bold">Order Confirmed: {placedOrder.orderId}</div>
                <p className="mt-0.5">
                  Delivering to <strong>Coach {placedOrder.coach}, Seat {placedOrder.seat}</strong> at{" "}
                  <strong>{placedOrder.station}</strong> • Total ₹{placedOrder.total} (Pay on Delivery / UPI).
                </p>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div>
              <label className="block text-[10px] font-semibold uppercase text-slate-500 mb-1">
                Delivery Station
              </label>
              <select
                value={effectiveDeliveryStation}
                onChange={(e) => setDeliveryStation(e.target.value)}
                className="w-full px-2.5 py-2 rounded-xl border border-slate-200 text-xs bg-white font-medium"
              >
                {upcomingStops.map((s) => (
                  <option key={s.station_code} value={s.station_code}>
                    {s.station_name || s.station_code} ({s.station_code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[10px] font-semibold uppercase text-slate-500 mb-1">
                Coach
              </label>
              <input
                type="text"
                value={coach}
                onChange={(e) => setCoach(e.target.value)}
                maxLength={4}
                placeholder="e.g. B2"
                className="w-full px-2.5 py-2 rounded-xl border border-slate-200 text-xs uppercase font-mono"
              />
            </div>
            <div>
              <label className="block text-[10px] font-semibold uppercase text-slate-500 mb-1">
                Seat / Berth No.
              </label>
              <input
                type="number"
                min={1}
                max={120}
                value={seat}
                onChange={(e) => setSeat(e.target.value)}
                className="w-full px-2.5 py-2 rounded-xl border border-slate-200 text-xs font-mono"
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {["All", "Thali", "Biryani", "Snacks", "Jain", "Beverages"].map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setFoodCat(cat)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-medium border ${
                  foodCat === cat
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-slate-50 text-slate-600 border-slate-200"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {filteredMenu.map((item) => {
              const qty = cart[item.id] || 0;
              return (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-2 p-2.5 rounded-xl border border-slate-200 bg-slate-50/70"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`w-2.5 h-2.5 rounded-sm border ${
                          item.veg ? "border-emerald-600 bg-emerald-500" : "border-red-600 bg-red-500"
                        }`}
                      />
                      <span className="text-xs font-semibold text-slate-900 truncate">{item.name}</span>
                    </div>
                    <div className="text-[11px] text-slate-600 mt-0.5 font-mono">₹{item.price}</div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    {qty > 0 && (
                      <>
                        <button
                          type="button"
                          onClick={() =>
                            setCart((prev) => {
                              const next = { ...prev };
                              if (next[item.id] <= 1) delete next[item.id];
                              else next[item.id] -= 1;
                              return next;
                            })
                          }
                          className="p-1 rounded-lg bg-white border border-slate-200 text-slate-600 hover:bg-red-50"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                        <span className="text-xs font-bold px-1.5">{qty}</span>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() =>
                        setCart((prev) => ({ ...prev, [item.id]: (prev[item.id] || 0) + 1 }))
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-900 text-white text-[11px] font-semibold hover:bg-blue-950"
                    >
                      <Plus className="w-3 h-3" />
                      Add
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {cartTotal > 0 && (
            <form
              onSubmit={handlePlaceOrder}
              className="flex items-center justify-between gap-3 bg-blue-950 text-white rounded-xl px-4 py-2.5 shadow-md"
            >
              <div className="text-xs">
                <span className="font-bold">Total: ₹{cartTotal}</span>
                <span className="text-blue-200 ml-2">
                  → Coach {coach.toUpperCase()}, Seat {seat} ({effectiveDeliveryStation})
                </span>
              </div>
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-bold"
              >
                <ShoppingBag className="w-3.5 h-3.5" />
                Place Order
              </button>
            </form>
          )}
        </div>
      )}

      {/* TAB 2: COACH POSITION & SEAT / BERTH FINDER */}
      {tab === "coach" && (
        <div className="space-y-4">
          <div>
            <div className="text-xs font-semibold text-slate-700 mb-2">
              Rake / Coach Composition (from Engine)
            </div>
            <div className="flex items-center gap-1.5 overflow-x-auto pb-2">
              {coaches.map((c, idx) => (
                <div
                  key={`${c.code}-${idx}`}
                  className={`px-2.5 py-2 rounded-xl border text-center shrink-0 min-w-[46px] ${c.color}`}
                >
                  <div className="text-xs font-bold font-mono">{c.code}</div>
                  <div className="text-[9px] opacity-80">{c.cls}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 space-y-2">
            <div className="text-xs font-bold text-slate-800">Berth / Seat Position Finder</div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={seatClass}
                onChange={(e) => setSeatClass(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs bg-white font-semibold"
              >
                {["3A", "SL", "2A", "CC", "EC", "2S"].map((c) => (
                  <option key={c} value={c}>
                    Class: {c}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                max={120}
                value={seatInput}
                onChange={(e) => setSeatInput(e.target.value)}
                placeholder="Seat #"
                className="w-24 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-mono bg-white"
              />
              {berthInfo && (
                <span className="px-3 py-1.5 rounded-lg bg-blue-100 text-blue-900 text-xs font-bold">
                  {berthInfo}
                </span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: STATION ALARM, FARE ESTIMATOR, PNR & HELPLINES */}
      {tab === "tools" && (
        <div className="space-y-3">
          {/* Station Wake-up Alarm */}
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <Bell className="w-3.5 h-3.5 text-amber-600" />
                Destination Wake-up Alarm
              </span>
              {alarmCode && (
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900">
                  Active for {alarmCode}
                </span>
              )}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {upcomingStops.slice(0, 6).map((s) => (
                <button
                  key={s.station_code}
                  type="button"
                  onClick={() => onSetAlarm?.(s.station_code)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition ${
                    alarmCode === s.station_code
                      ? "bg-amber-500 text-white border-amber-500"
                      : "bg-white text-slate-700 border-slate-200 hover:border-amber-400"
                  }`}
                >
                  {s.station_code}
                </button>
              ))}
            </div>
          </div>

          {/* Approximate Fare */}
          <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 space-y-2">
            <div className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
              <IndianRupee className="w-3.5 h-3.5 text-emerald-700" />
              Estimated Fare ({dist} km)
            </div>
            <div className="grid grid-cols-5 gap-1.5 text-center">
              {fares.map((f) => (
                <div key={f.cls} className="bg-white border border-slate-200 rounded-lg py-1.5 px-1">
                  <div className="text-[10px] font-bold text-slate-500">{f.cls}</div>
                  <div className="text-xs font-bold text-slate-900">₹{f.price}</div>
                </div>
              ))}
            </div>
          </div>

          {/* PNR Quick Check + Helplines */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 space-y-1.5">
              <div className="text-xs font-bold text-slate-800">PNR Verification</div>
              <input
                type="text"
                maxLength={10}
                value={pnrInput}
                onChange={(e) => setPnrInput(e.target.value.replace(/\D/g, ""))}
                placeholder="10-digit PNR"
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-mono bg-white"
              />
              {pnrInput.length === 10 && (
                <a
                  href="https://www.indianrail.gov.in/enquiry/PNR/PnrEnquiry.html"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-block text-[11px] font-semibold text-blue-700 hover:underline"
                >
                  Verify {pnrInput} on Official IRCTC →
                </a>
              )}
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 space-y-1">
              <div className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <PhoneCall className="w-3.5 h-3.5 text-rose-600" />
                Railway Helplines
              </div>
              <div className="text-[11px] text-slate-700 space-y-0.5">
                <div><strong>139</strong> — Rail Madad &amp; Enquiry</div>
                <div><strong>182</strong> — RPF Security Helpline</div>
                <div><strong>138</strong> — Medical &amp; Coach Assistance</div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
