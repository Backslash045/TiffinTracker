import { useCallback, useEffect, useState } from "react";
import {
  LogOut,
  MessageCircle,
  Moon,
  Palmtree,
  Play,
  RefreshCw,
  Settings,
  Sun,
  UtensilsCrossed,
} from "lucide-react";
import { api, getStoredToken } from "./api";
import { AuthScreen } from "./components/AuthScreen";
import { LogsTable } from "./components/LogsTable";
import { OverviewCards } from "./components/OverviewCards";
import { PackageSettingsModal } from "./components/PackageSettingsModal";
import { QuickAddBar } from "./components/QuickAddBar";
import { WhatsAppSimulatorModal } from "./components/WhatsAppSimulatorModal";
import type {
  DashboardSummary,
  EntryType,
  LogScope,
  MealSlot,
  TiffinLog,
  UserProfile,
} from "./types";

export default function App() {
  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem("tiffintrack_theme");
    if (saved) return saved === "dark";
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  });

  const [user, setUser] = useState<UserProfile | null>(null);
  const [authChecking, setAuthChecking] = useState<boolean>(() => Boolean(getStoredToken()));

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [logs, setLogs] = useState<TiffinLog[]>([]);
  const [counterScope, setCounterScope] = useState<LogScope>("cycle");
  const [typeFilter, setTypeFilter] = useState<EntryType | "all">("all");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showSettings, setShowSettings] = useState(false);
  const [showSimulator, setShowSimulator] = useState(false);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("tiffintrack_theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    const onUnauth = () => {
      setUser(null);
      setSummary(null);
      setLogs([]);
    };
    window.addEventListener("tiffintrack:unauthorized", onUnauth);
    return () => window.removeEventListener("tiffintrack:unauthorized", onUnauth);
  }, []);

  useEffect(() => {
    if (!getStoredToken()) {
      setAuthChecking(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => api.logout())
      .finally(() => setAuthChecking(false));
  }, []);

  const fetchData = useCallback(async () => {
    if (!user) return;
    try {
      const [dashData, logsData] = await Promise.all([
        api.getDashboard(),
        api.getLogs({ entry_type: typeFilter, scope: counterScope }),
      ]);
      setSummary(dashData);
      setLogs(logsData);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load TiffinTrack data");
    } finally {
      setLoading(false);
    }
  }, [user, typeFilter, counterScope]);

  useEffect(() => {
    if (!user) return;
    setLoading(true);
    fetchData();
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, [user, fetchData]);

  const handleLogout = () => {
    api.logout();
    setUser(null);
    setSummary(null);
    setLogs([]);
  };

  if (authChecking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500 dark:bg-slate-950 dark:text-slate-400">
        Loading TiffinTrack...
      </div>
    );
  }

  if (!user) {
    return <AuthScreen onAuthenticated={(u) => setUser(u)} />;
  }

  const handleLogMeal = async (type: "veg" | "nonveg" | "skip", slot: MealSlot) => {
    setBusy(true);
    try {
      await api.createLog({ entry_type: type, meal_slot: slot });
      await fetchData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to log meal");
    } finally {
      setBusy(false);
    }
  };

  const handleLogAdvance = async (
    amount: number | undefined,
    meals: number,
    notes: string
  ) => {
    setBusy(true);
    try {
      await api.createLog({
        entry_type: "advance",
        meals_credited: meals,
        amount,
        notes: notes || undefined,
      });
      await fetchData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to log advance");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateLog = async (
    id: number,
    payload: {
      entry_type?: EntryType;
      meal_slot?: MealSlot;
      meals_delta?: number;
      amount?: number | null;
      notes?: string | null;
    }
  ) => {
    await api.updateLog(id, payload);
    await fetchData();
  };

  const handleDeleteLog = async (id: number) => {
    await api.deleteLog(id);
    await fetchData();
  };

  const handleSavePackage = async (payload: {
    package_name: string;
    active_slots: MealSlot[];
    meals_per_day: number;
    low_balance_threshold: number;
    payment_day_of_month?: number | null;
    slot_reminder_times?: Record<string, string>;
    is_paused?: boolean;
  }) => {
    await api.updatePackage(payload);
    await fetchData();
  };

  const handleTogglePause = async (paused: boolean) => {
    await api.updatePackage({ is_paused: paused });
    await fetchData();
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/80 backdrop-blur-md dark:border-slate-800/80 dark:bg-slate-950/80">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <UtensilsCrossed className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
                  TiffinTrack
                </h1>
                {summary && (
                  <span className="hidden rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600 sm:inline-block dark:bg-slate-800 dark:text-slate-300">
                    {summary.package.package_name} • {summary.package.active_slots.join(", ")}
                  </span>
                )}
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Signed in as {user.name} ({user.phone_number})
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowSimulator(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 transition hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 dark:hover:bg-emerald-900/60"
            >
              <MessageCircle className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">WhatsApp Sim</span>
            </button>

            <button
              type="button"
              onClick={() => setShowSettings(true)}
              title="Package Settings"
              className="rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Settings className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={fetchData}
              title="Refresh"
              className="rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <RefreshCw className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              title="Toggle Dark/Light Mode"
              className="rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <button
              type="button"
              onClick={handleLogout}
              title="Sign Out"
              className="rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:bg-rose-50 hover:text-rose-600 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}

        {loading && !summary ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-40 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
              />
            ))}
          </div>
        ) : summary ? (
          <>
            {summary.package.is_paused && (
              <div className="flex flex-col gap-3 rounded-2xl border border-amber-200 bg-amber-50/80 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between dark:border-amber-800/80 dark:bg-amber-950/30">
                <div className="flex items-center gap-2.5 text-sm font-medium text-amber-800 dark:text-amber-300">
                  <Palmtree className="h-4 w-4 shrink-0" />
                  <span>
                    Vacation Mode is ON — daily WhatsApp reminders and 24h auto-skips are paused.
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => handleTogglePause(false)}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-amber-600 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-amber-700"
                >
                  <Play className="h-3.5 w-3.5" />
                  Resume Reminders
                </button>
              </div>
            )}

            <OverviewCards
              summary={summary}
              counterScope={counterScope}
              onCounterScopeChange={setCounterScope}
            />

            <QuickAddBar
              pkg={summary.package}
              busy={busy}
              onLogMeal={handleLogMeal}
              onLogAdvance={handleLogAdvance}
            />

            <LogsTable
              logs={logs}
              typeFilter={typeFilter}
              onTypeFilterChange={setTypeFilter}
              onUpdate={handleUpdateLog}
              onDelete={handleDeleteLog}
            />
          </>
        ) : null}
      </main>

      {showSettings && summary && (
        <PackageSettingsModal
          pkg={summary.package}
          onClose={() => setShowSettings(false)}
          onSave={handleSavePackage}
        />
      )}

      {showSimulator && (
        <WhatsAppSimulatorModal
          onClose={() => setShowSimulator(false)}
          onActionComplete={fetchData}
        />
      )}
    </div>
  );
}
