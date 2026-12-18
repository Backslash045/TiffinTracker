import { useState } from "react";
import { Check, X } from "lucide-react";
import type { MealSlot, PackageConfig } from "../types";

interface PackageSettingsModalProps {
  pkg: PackageConfig;
  onClose: () => void;
  onSave: (payload: {
    package_name: string;
    active_slots: MealSlot[];
    meals_per_day: number;
    low_balance_threshold: number;
    payment_day_of_month?: number | null;
    slot_reminder_times?: Record<string, string>;
    is_paused?: boolean;
  }) => Promise<void>;
}

const ALL_SLOTS: MealSlot[] = ["Morning", "Afternoon", "Night"];
const DEFAULT_TIMES: Record<MealSlot, string> = {
  Morning: "09:30",
  Afternoon: "14:00",
  Night: "23:00",
};

export function PackageSettingsModal({ pkg, onClose, onSave }: PackageSettingsModalProps) {
  const [name, setName] = useState(pkg.package_name);
  const [slots, setSlots] = useState<MealSlot[]>(pkg.active_slots);
  const [mealsPerDay, setMealsPerDay] = useState(pkg.meals_per_day);
  const [threshold, setThreshold] = useState(pkg.low_balance_threshold);
  const [paymentDay, setPaymentDay] = useState(
    pkg.payment_day_of_month ? String(pkg.payment_day_of_month) : ""
  );
  const [reminderTimes, setReminderTimes] = useState<Record<string, string>>({
    ...DEFAULT_TIMES,
    ...pkg.slot_reminder_times,
  });
  const [isPaused, setIsPaused] = useState(pkg.is_paused);
  const [saving, setSaving] = useState(false);

  const toggleSlot = (slot: MealSlot) => {
    setSlots((prev) => {
      const next = prev.includes(slot) ? prev.filter((s) => s !== slot) : [...prev, slot];
      if (next.length === 0) return prev;
      setMealsPerDay(next.length);
      return ALL_SLOTS.filter((s) => next.includes(s));
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const parsedDay = paymentDay.trim() ? parseInt(paymentDay, 10) : undefined;
      await onSave({
        package_name: name.trim() || "Custom Tiffin Package",
        active_slots: slots,
        meals_per_day: mealsPerDay,
        low_balance_threshold: threshold,
        payment_day_of_month: parsedDay && parsedDay >= 1 && parsedDay <= 31 ? parsedDay : undefined,
        slot_reminder_times: reminderTimes,
        is_paused: isPaused,
      });
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
            Tiffin Package Settings
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
              Package Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
              Subscribed Meal Slots
            </label>
            <div className="mt-2 grid grid-cols-3 gap-2">
              {ALL_SLOTS.map((slot) => {
                const active = slots.includes(slot);
                return (
                  <button
                    key={slot}
                    type="button"
                    onClick={() => toggleSlot(slot)}
                    className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
                      active
                        ? "border-emerald-500 bg-emerald-50 text-emerald-700 dark:border-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-300"
                        : "border-slate-200 text-slate-500 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
                    }`}
                  >
                    {active && <Check className="h-3.5 w-3.5" />}
                    {slot}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
              WhatsApp Reminder Times (IST)
            </label>
            <div className="mt-2 space-y-2">
              {slots.map((slot) => (
                <div key={slot} className="flex items-center justify-between gap-3">
                  <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                    {slot}
                  </span>
                  <input
                    type="time"
                    value={reminderTimes[slot] || DEFAULT_TIMES[slot]}
                    onChange={(e) =>
                      setReminderTimes((prev) => ({ ...prev, [slot]: e.target.value }))
                    }
                    className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Meals / Day
              </label>
              <input
                type="number"
                min={1}
                max={3}
                value={mealsPerDay}
                onChange={(e) => setMealsPerDay(Number(e.target.value))}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Low Alert (≤)
              </label>
              <input
                type="number"
                min={0}
                max={50}
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Pay Day (1-31)
              </label>
              <input
                type="number"
                min={1}
                max={31}
                value={paymentDay}
                onChange={(e) => setPaymentDay(e.target.value)}
                placeholder="e.g. 5"
                className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
          </div>

          <div className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 dark:border-slate-700">
            <div>
              <p className="text-xs font-medium text-slate-800 dark:text-slate-200">
                Vacation Mode (Pause Reminders)
              </p>
              <p className="text-[11px] text-slate-400 dark:text-slate-500">
                Or text &ldquo;vacation&rdquo; / &ldquo;continue&rdquo; on WhatsApp
              </p>
            </div>
            <button
              type="button"
              onClick={() => setIsPaused((p) => !p)}
              className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                isPaused
                  ? "bg-amber-100 text-amber-800 dark:bg-amber-900/60 dark:text-amber-300"
                  : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              {isPaused ? "Paused" : "Active"}
            </button>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              Save Package
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
