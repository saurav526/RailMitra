/** @param {{items: Array<{label: string, payload: string}>, onSelect: (payload: string) => void}} props */
export default function QuickReplies({ items, onSelect }) {
  if (!items || items.length === 0) return null;

  return (
    <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar" role="list" aria-label="Quick replies">
      {items.map((item, idx) => (
        <button
          key={`${item.payload}-${idx}`}
          type="button"
          onClick={() => onSelect(item.payload)}
          className="shrink-0 px-3 py-1.5 rounded-full text-xs font-medium bg-blue-50 text-blue-800 border border-blue-200 hover:bg-blue-100 active:scale-95 transition"
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
