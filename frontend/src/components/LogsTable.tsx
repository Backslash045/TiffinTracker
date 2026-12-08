import { useState } from "react";
import { Clock, Edit2, MessageCircle, Monitor, Trash2, X } from "lucide-react";
import type { EntryType, MealSlot, TiffinLog } from "../types";

interface LogsTableProps {
  logs: TiffinLog[];
  typeFilter: EntryType | "all";
  onTypeFilterChange: (val: EntryType | "all") => void;
  onUpdate: (
    id: number,
    payload: {
      entry_type?: EntryType;
      meal_slot?: MealSlot;
      meals_delta?: number;
      amount?: number | null;
      notes?: string | null;
    }
  ) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

const SLOTS: MealSlot[] = ["Morning", "Afternoon", "Night"];

export function LogsTable({
  logs,
  typeFilter,
  onTypeFilterChange,
  onUpdate,
  onDelete,
}: LogsTableProps) {
  const [editing, setEditing] = useState<TiffinLog | null>(null);
  const [editType, setEditType] = useState<EntryType>("veg");
  const [editSlot, setEditSlot] = useState<MealSlot>("Night");
  const [editDelta, setEditDelta] = useState<string>("-1");
  const [editAmount, setEditAmount] = useState<string>("");
  const [editNotes, setEditNotes] = useState<string>("");
  const [saving, setSaving] = useState(false);

  const openEdit = (log: TiffinLog) => {
    setEditing(log);
    setEditType(log.entry_type);
    setEditSlot(log.meal_slot || "Night");
    setEditDelta(String(log.meals_delta));
    setEditAmount(log.amount !== null ? String(log.amount) : "");
    setEditNotes(log.notes || "");
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      await onUpdate(editing.id, {
        entry_type: editType,
        meal_slot: editType === "advance" ? undefined : editSlot,
        meals_delta:
          editType === "advance"
            ? parseInt(editDelta, 10) || 1
            : editType === "skip"
            ? 0
            : -1,
        amount: editType === "advance" && editAmount ? parseFloat(editAmount) : null,
        notes: editNotes.trim() || null,
      });
      setEditing(null);
    } finally {
      setSaving(false);
    }
  };

  const formatDateTime = (iso: string) =>
    new Date(iso).toLocaleString(undefined, {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });

  return (
    <div className="rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-col gap-3 border-b border-slate-200 px-6 py-4 sm:flex-row sm:items-center sm:justify-between dark:border-slate-800">
        <div>
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            Meal & Payment History
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Showing {logs.length} {logs.length === 1 ? "entry" : "entries"}
          </p>
        </div>

        <div className="inline-flex rounded-xl bg-slate-100 p-1 text-xs font-medium dark:bg-slate-800">
          {(["all", "veg", "nonveg", "skip", "advance"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => onTypeFilterChange(t)}
              className={`rounded-lg px-3 py-1.5 capitalize transition-colors ${
                typeFilter === t
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              {t === "nonveg" ? "Non-Veg" : t === "advance" ? "Advance" : t}
            </button>
          ))}
        </div>
      </div>

      {logs.length === 0 ? (
        <div className="p-10 text-center">
          <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
            No entries found.
          </p>
          <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">
            Use the quick-log buttons above or test a command in the WhatsApp Simulator.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:border-slate-800/80 dark:text-slate-500">
                <th className="px-6 py-3">Date & Time</th>
                <th className="px-4 py-3">Slot</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Balance Δ</th>
                <th className="px-4 py-3">Notes</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-6 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {logs.map((log) => (
                <tr
                  key={log.id}
                  className="transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                >
                  <td className="whitespace-nowrap px-6 py-3.5 text-xs text-slate-600 dark:text-slate-300">
                    {formatDateTime(log.logged_at)}
                  </td>

                  <td className="whitespace-nowrap px-4 py-3.5">
                    {log.meal_slot ? (
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        {log.meal_slot}
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400">—</span>
                    )}
                  </td>

                  <td className="whitespace-nowrap px-4 py-3.5">
                    {log.entry_type === "veg" && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                        Veg
                      </span>
                    )}
                    {log.entry_type === "nonveg" && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
                        <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
                        Non-Veg
                      </span>
                    )}
                    {log.entry_type === "advance" && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                        <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" />
                        Advance {log.amount !== null ? `(₹${log.amount})` : ""}
                      </span>
                    )}
                    {log.entry_type === "skip" && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        <span className="h-1.5 w-1.5 rounded-full bg-slate-400" />
                        Skipped
                      </span>
                    )}
                  </td>

                  <td className="whitespace-nowrap px-4 py-3.5 font-mono text-xs font-semibold">
                    <span
                      className={
                        log.meals_delta > 0
                          ? "text-indigo-600 dark:text-indigo-400"
                          : "text-slate-700 dark:text-slate-300"
                      }
                    >
                      {log.meals_delta > 0 ? `+${log.meals_delta}` : log.meals_delta}
                    </span>
                  </td>

                  <td className="max-w-xs truncate px-4 py-3.5 text-xs text-slate-500 dark:text-slate-400">
                    {log.notes || "—"}
                  </td>

                  <td className="whitespace-nowrap px-4 py-3.5">
                    {log.source === "whatsapp" ? (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                        <MessageCircle className="h-3.5 w-3.5" />
                        WhatsApp
                      </span>
                    ) : log.source === "cron" ? (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-600 dark:text-amber-400">
                        <Clock className="h-3.5 w-3.5" />
                        Auto (24h)
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                        <Monitor className="h-3.5 w-3.5" />
                        Web
                      </span>
                    )}
                  </td>

                  <td className="whitespace-nowrap px-6 py-3.5 text-right">
                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => openEdit(log)}
                        title="Edit entry"
                        className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                      >
                        <Edit2 className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onDelete(log.id)}
                        title="Delete entry"
                        className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white">Edit Entry</h3>
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSave} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Entry Type
                </label>
                <select
                  value={editType}
                  onChange={(e) => setEditType(e.target.value as EntryType)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  <option value="veg">Veg</option>
                  <option value="nonveg">Non-Veg</option>
                  <option value="skip">Skipped</option>
                  <option value="advance">Advance Payment</option>
                </select>
              </div>

              {editType !== "advance" ? (
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                    Meal Slot
                  </label>
                  <select
                    value={editSlot}
                    onChange={(e) => setEditSlot(e.target.value as MealSlot)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  >
                    {SLOTS.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                      Meals Credited
                    </label>
                    <input
                      type="number"
                      min={1}
                      value={editDelta}
                      onChange={(e) => setEditDelta(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                      Amount (₹)
                    </label>
                    <input
                      type="number"
                      min={0}
                      step="any"
                      value={editAmount}
                      onChange={(e) => setEditAmount(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Notes
                </label>
                <input
                  type="text"
                  maxLength={250}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  placeholder="Optional notes"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditing(null)}
                  className="rounded-xl px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
