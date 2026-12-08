import { AlertTriangle, Calendar, Clock, IndianRupee, Utensils, Wallet } from "lucide-react";
import type { DashboardSummary, LogScope } from "../types";

interface OverviewCardsProps {
  summary: DashboardSummary;
  counterScope: LogScope;
  onCounterScopeChange: (scope: LogScope) => void;
}

export function OverviewCards({
  summary,
  counterScope,
  onCounterScopeChange,
}: OverviewCardsProps) {
  const vegCount =
    counterScope === "cycle" ? summary.cycle_veg_count : summary.all_time_veg_count;
  const nonVegCount =
    counterScope === "cycle" ? summary.cycle_nonveg_count : summary.all_time_nonveg_count;
  const skipCount =
    counterScope === "cycle" ? summary.cycle_skip_count : summary.all_time_skip_count;
  const totalMeals = vegCount + nonVegCount;
  const vegPct = totalMeals > 0 ? Math.round((vegCount / totalMeals) * 100) : 0;

  const isEmpty = summary.remaining_meals <= 0;
  const isLow = summary.is_low_balance;

  const formatDate = (iso: string) =>
    new Date(iso).toLocaleDateString(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric",
    });

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      {/* 1. Balance Card */}
      <div
        className={`relative overflow-hidden rounded-2xl border p-6 shadow-sm transition-colors ${
          isEmpty
            ? "border-rose-300 bg-rose-50/70 dark:border-rose-800/80 dark:bg-rose-950/30"
            : isLow
            ? "border-amber-300 bg-amber-50/70 dark:border-amber-800/80 dark:bg-amber-950/30"
            : "border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
        }`}
      >
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Remaining Balance
            </p>
            <div className="mt-2 flex items-baseline gap-2">
              <span
                className={`text-4xl font-bold tracking-tight ${
                  isEmpty
                    ? "text-rose-600 dark:text-rose-400"
                    : isLow
                    ? "text-amber-600 dark:text-amber-400"
                    : "text-slate-900 dark:text-white"
                }`}
              >
                {summary.remaining_meals}
              </span>
              <span className="text-sm font-medium text-slate-500 dark:text-slate-400">
                {summary.remaining_meals === 1 ? "meal left" : "meals left"}
              </span>
            </div>
          </div>
          <div
            className={`rounded-xl p-2.5 ${
              isEmpty
                ? "bg-rose-100 text-rose-600 dark:bg-rose-900/50 dark:text-rose-400"
                : isLow
                ? "bg-amber-100 text-amber-600 dark:bg-amber-900/50 dark:text-amber-400"
                : "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400"
            }`}
          >
            {isLow ? <AlertTriangle className="h-5 w-5" /> : <Utensils className="h-5 w-5" />}
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="text-slate-600 dark:text-slate-400">
            ~{summary.estimated_days_left} days left ({summary.package.meals_per_day}/day)
          </span>
          {isLow && (
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold ${
                isEmpty
                  ? "bg-rose-100 text-rose-700 dark:bg-rose-900/60 dark:text-rose-300"
                  : "bg-amber-100 text-amber-800 dark:bg-amber-900/60 dark:text-amber-300"
              }`}
            >
              {isEmpty ? "Balance Empty" : `Low (≤ ${summary.low_balance_threshold})`}
            </span>
          )}
        </div>
      </div>

      {/* 2. Consumption Counters Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Meals Consumed
          </p>
          <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-medium dark:bg-slate-800">
            <button
              type="button"
              onClick={() => onCounterScopeChange("cycle")}
              className={`rounded-md px-2.5 py-1 transition-colors ${
                counterScope === "cycle"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Current Cycle
            </button>
            <button
              type="button"
              onClick={() => onCounterScopeChange("all")}
              className={`rounded-md px-2.5 py-1 transition-colors ${
                counterScope === "all"
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              All-Time
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-2.5">
          <div className="rounded-xl bg-emerald-50/70 p-3 dark:bg-emerald-950/30">
            <div className="flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Veg
            </div>
            <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{vegCount}</p>
          </div>

          <div className="rounded-xl bg-rose-50/70 p-3 dark:bg-rose-950/30">
            <div className="flex items-center gap-1.5 text-xs font-medium text-rose-700 dark:text-rose-400">
              <span className="h-2 w-2 rounded-full bg-rose-500" />
              Non-Veg
            </div>
            <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{nonVegCount}</p>
          </div>

          <div className="rounded-xl bg-slate-100/80 p-3 dark:bg-slate-800/60">
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-400">
              <span className="h-2 w-2 rounded-full bg-slate-400" />
              Skipped
            </div>
            <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{skipCount}</p>
          </div>
        </div>

        <div className="mt-4">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            {totalMeals > 0 ? (
              <div className="flex h-full w-full">
                <div
                  className="bg-emerald-500 transition-all duration-300"
                  style={{ width: `${vegPct}%` }}
                />
                <div
                  className="bg-rose-500 transition-all duration-300"
                  style={{ width: `${100 - vegPct}%` }}
                />
              </div>
            ) : null}
          </div>
          <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>
              Total: {totalMeals} {totalMeals === 1 ? "tiffin" : "tiffins"}
            </span>
            {counterScope === "cycle" && summary.cycle_spend !== null && (
              <span className="font-medium text-slate-700 dark:text-slate-300">
                Est. ₹{summary.cycle_spend.toLocaleString()}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* 3. Last Advance Payment & Next Due Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-start justify-between">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Advance & Billing
          </p>
          <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
            <Wallet className="h-5 w-5" />
          </div>
        </div>

        {summary.last_advance ? (
          <div className="mt-3 space-y-2">
            <div className="flex items-baseline justify-between">
              <span className="inline-flex items-center text-2xl font-bold text-slate-900 dark:text-white">
                {summary.last_advance.amount !== null ? (
                  <>
                    <IndianRupee className="mr-0.5 h-5 w-5 text-slate-400" />
                    {summary.last_advance.amount.toLocaleString()}
                  </>
                ) : (
                  "Top-Up"
                )}
              </span>
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300">
                +{summary.last_advance.meals_credited} meals
              </span>
            </div>

            <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
              <Calendar className="h-3.5 w-3.5" />
              <span>Paid {formatDate(summary.last_advance.logged_at)}</span>
            </div>

            {summary.next_payment_due_date && summary.days_until_payment !== null && (
              <div
                className={`flex items-center gap-1.5 text-xs font-medium ${
                  summary.days_until_payment <= 2
                    ? "text-amber-600 dark:text-amber-400"
                    : "text-slate-600 dark:text-slate-300"
                }`}
              >
                <Clock className="h-3.5 w-3.5" />
                <span>
                  Next due: {formatDate(summary.next_payment_due_date)} (
                  {summary.days_until_payment === 0
                    ? "Today"
                    : `in ${summary.days_until_payment}d`}
                  )
                </span>
              </div>
            )}
          </div>
        ) : (
          <div className="mt-4 space-y-2">
            <div className="rounded-xl border border-dashed border-slate-200 p-3 text-center dark:border-slate-800">
              <p className="text-xs text-slate-500 dark:text-slate-400">
                No advance payments logged yet.
              </p>
            </div>
            {summary.next_payment_due_date && summary.days_until_payment !== null && (
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
                <Clock className="h-3.5 w-3.5" />
                <span>
                  Next due: {formatDate(summary.next_payment_due_date)} (in{" "}
                  {summary.days_until_payment}d)
                </span>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
