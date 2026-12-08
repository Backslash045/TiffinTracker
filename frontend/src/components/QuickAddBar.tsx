import { useEffect, useState } from "react";
import { Drumstick, Leaf, Plus, SkipForward, Wallet, X } from "lucide-react";
import type { MealSlot, PackageConfig } from "../types";

interface QuickAddBarProps {
  pkg: PackageConfig;
  busy: boolean;
  onLogMeal: (type: "veg" | "nonveg" | "skip", slot: MealSlot) => Promise<void>;
  onLogAdvance: (amount: number | undefined, meals: number, notes: string) => Promise<void>;
}

export function QuickAddBar({ pkg, busy, onLogMeal, onLogAdvance }: QuickAddBarProps) {
  const [selectedSlot, setSelectedSlot] = useState<MealSlot>(pkg.active_slots[0] || "Night");
  const [showAdvanceModal, setShowAdvanceModal] = useState(false);
  const [amount, setAmount] = useState("3000");
  const [meals, setMeals] = useState("30");
  const [notes, setNotes] = useState("");

  useEffect(() => {
    if (!pkg.active_slots.includes(selectedSlot)) {
      setSelectedSlot(pkg.active_slots[0] || "Night");
    }
  }, [pkg.active_slots, selectedSlot]);

  const handleAdvanceSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const parsedMeals = parseInt(meals, 10);
    if (!parsedMeals || parsedMeals <= 0) return;
    const parsedAmount = amount.trim() ? parseFloat(amount) : undefined;
    await onLogAdvance(parsedAmount, parsedMeals, notes);
    setShowAdvanceModal(false);
    setNotes("");
  };

  const singleSlot = pkg.active_slots.length === 1;

  return (
    <>
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
            Quick Log
          </span>

          {!singleSlot && (
            <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-medium dark:bg-slate-800">
              {pkg.active_slots.map((slot) => (
                <button
                  key={slot}
                  type="button"
                  onClick={() => setSelectedSlot(slot)}
                  className={`rounded-md px-2.5 py-1 transition-colors ${
                    selectedSlot === slot
                      ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-700 dark:text-slate-400"
                  }`}
                >
                  {slot}
                </button>
              ))}
            </div>
          )}

          {singleSlot && (
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              Slot: {selectedSlot}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={busy}
            onClick={() => onLogMeal("veg", selectedSlot)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-emerald-700 disabled:opacity-50"
          >
            <Leaf className="h-4 w-4" />
            + Veg ({selectedSlot})
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => onLogMeal("nonveg", selectedSlot)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-rose-700 disabled:opacity-50"
          >
            <Drumstick className="h-4 w-4" />
            + Non-Veg ({selectedSlot})
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => onLogMeal("skip", selectedSlot)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-200 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
          >
            <SkipForward className="h-4 w-4" />
            Skip
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => setShowAdvanceModal(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-medium text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-900/60"
          >
            <Wallet className="h-4 w-4" />
            + Add Advance
          </button>
        </div>
      </div>

      {showAdvanceModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
                Add Advance Payment
              </h3>
              <button
                type="button"
                onClick={() => setShowAdvanceModal(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleAdvanceSubmit} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Meals Credited *
                </label>
                <input
                  type="number"
                  min={1}
                  max={500}
                  required
                  value={meals}
                  onChange={(e) => setMeals(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  placeholder="30"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Amount Paid (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  step="any"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  placeholder="3000"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Notes (optional)
                </label>
                <input
                  type="text"
                  maxLength={250}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  placeholder="e.g. December Night Tiffin Advance"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAdvanceModal(false)}
                  className="rounded-xl px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  <Plus className="h-4 w-4" />
                  Credit Meals
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
