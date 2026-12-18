import { useState } from "react";
import { MessageCircle, Send, X } from "lucide-react";
import { api } from "../api";

interface WhatsAppSimulatorModalProps {
  onClose: () => void;
  onActionComplete: () => Promise<void>;
}

interface ChatItem {
  sender: "user" | "bot";
  text: string;
}

const SAMPLE_COMMANDS = [
  "hi",
  "setup",
  "paid 3000 for 30 meals",
  "veg",
  "nonveg",
  "skip",
  "vacation",
  "continue",
  "status",
  "undo",
];

export function WhatsAppSimulatorModal({
  onClose,
  onActionComplete,
}: WhatsAppSimulatorModalProps) {
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<ChatItem[]>([
    {
      sender: "bot",
      text: "Local WhatsApp Simulator ready. Try sending a command below or click a quick chip!",
    },
  ]);

  const sendText = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setMessages((prev) => [...prev, { sender: "user", text: trimmed }]);
    setInput("");
    setSending(true);
    try {
      const res = await api.simulateWhatsApp(trimmed);
      setMessages((prev) => [...prev, { sender: "bot", text: res.reply }]);
      await onActionComplete();
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: `Error: ${err instanceof Error ? err.message : "Failed to reach backend"}`,
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm">
      <div className="flex w-full max-w-md flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 bg-emerald-600 px-5 py-3.5 text-white dark:border-slate-800">
          <div className="flex items-center gap-2">
            <MessageCircle className="h-5 w-5" />
            <div>
              <h3 className="text-sm font-semibold">WhatsApp Webhook Simulator</h3>
              <p className="text-[11px] text-emerald-100">Tests /api/webhook/simulate locally</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-emerald-100 hover:bg-emerald-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex h-72 flex-col gap-2.5 overflow-y-auto bg-slate-50 p-4 dark:bg-slate-950/60">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3.5 py-2 text-xs leading-relaxed shadow-sm ${
                m.sender === "user"
                  ? "self-end bg-emerald-600 text-white"
                  : "self-start border border-slate-200 bg-white text-slate-800 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
              }`}
            >
              {m.text}
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-1.5 border-t border-slate-200 px-4 py-2.5 dark:border-slate-800">
          {SAMPLE_COMMANDS.map((cmd) => (
            <button
              key={cmd}
              type="button"
              onClick={() => sendText(cmd)}
              className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
            >
              {cmd}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendText(input);
          }}
          className="flex items-center gap-2 border-t border-slate-200 p-3 dark:border-slate-800"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type a WhatsApp message..."
            className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="rounded-xl bg-emerald-600 p-2.5 text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
