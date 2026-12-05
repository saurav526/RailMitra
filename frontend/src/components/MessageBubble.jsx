import TrainStatusCard from "./TrainStatusCard.jsx";

/** @param {{message: any}} props */
export default function MessageBubble({ message }) {
  const isUser = message.sender === "user";

  return (
    <div className={`flex flex-col ${isUser ? "items-end" : "items-start"} space-y-1.5`}>
      <div
        className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-line ${
          isUser
            ? "bg-blue-800 text-white rounded-br-sm"
            : message.isError
            ? "bg-red-50 text-red-800 border border-red-200 rounded-bl-sm"
            : "bg-white text-slate-800 border border-slate-200 shadow-sm rounded-bl-sm"
        }`}
      >
        {message.text}
      </div>
      {message.card && (
        <div className="w-full max-w-[92%] sm:max-w-[78%]">
          <TrainStatusCard card={message.card} compact />
        </div>
      )}
    </div>
  );
}
