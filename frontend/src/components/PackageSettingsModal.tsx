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
    veg_price?: number | null;
    nonveg_price?: number | null;
  }) => Promise<void>;
}

const ALL_SLOTS: MealSlot[] = ["Morning", "Afternoon", "Night"];

export function PackageSettingsModal({ pkg, onClose, onSave }: PackageSettingsModalProps) {
  const [name, setName] = useState(pkg.package_name);
  const [slots, setSlots] = useState<MealSlot[]>(pkg.active_slots);
  const [mealsPerDay, setMealsPerDay] = useState(pkg.meals_per_day);
  const [threshold, setThreshold] = useState(pkg.low_balance_threshold);
  const [paymentDay, setPaymentDay] = useState(
    pkg.payment_day_of_month ? String(pkg.payment_day_of_month) : ""
  );
  const [vegPrice, setVegPrice] = useState(pkg.veg_price !== null ? String(pkg.veg_price) : "");
  const [nonVegPrice, setNonVegPrice] = useState(
    pkg.nonveg_price !== null ? String(pkg.nonveg_price) : ""
  );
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
        veg_price: vegPrice.trim() ? parseFloat(vegPrice) : undefined,
        nonveg_price: nonVegPrice.trim() ? parseFloat(nonVegPrice) : undefined,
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

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Veg Price (₹, optional)
              </label>
              <input
                type="number"
                min={0}
                step="any"
                value={vegPrice}
                onChange={(e) => setVegPrice(e.target.value)}
                placeholder="e.g. 90"
                className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Non-Veg Price (₹, optional)
              </label>
              <input
                type="number"
                min={0}
                step="any"
                value={nonVegPrice}
                onChange={(e) => setNonVegPrice(e.target.value)}
                placeholder="e.g. 120"
                className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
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
