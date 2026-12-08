import type {
  DashboardSummary,
  EntryType,
  LogScope,
  MealSlot,
  PackageConfig,
  TiffinLog,
  WebhookActionResult,
} from "./types";

const API_BASE = import.meta.env.VITE_API_URL || "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) {
        message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore JSON parse errors
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getDashboard: () => request<DashboardSummary>("/api/dashboard"),

  getLogs: (params?: {
    entry_type?: EntryType | "all";
    meal_slot?: MealSlot | "all";
    scope?: LogScope;
  }) => {
    const search = new URLSearchParams();
    if (params?.entry_type && params.entry_type !== "all") {
      search.set("entry_type", params.entry_type);
    }
    if (params?.meal_slot && params.meal_slot !== "all") {
      search.set("meal_slot", params.meal_slot);
    }
    if (params?.scope) {
      search.set("scope", params.scope);
    }
    const qs = search.toString();
    return request<TiffinLog[]>(`/api/logs${qs ? `?${qs}` : ""}`);
  },

  createLog: (payload: {
    entry_type: EntryType;
    meal_slot?: MealSlot;
    meals_credited?: number;
    amount?: number;
    notes?: string;
  }) =>
    request<TiffinLog>("/api/logs", {
      method: "POST",
      body: JSON.stringify({ ...payload, source: "web" }),
    }),

  updateLog: (
    id: number,
    payload: {
      entry_type?: EntryType;
      meal_slot?: MealSlot;
      meals_delta?: number;
      amount?: number | null;
      notes?: string | null;
    }
  ) =>
    request<TiffinLog>(`/api/logs/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteLog: (id: number) =>
    request<void>(`/api/logs/${id}`, {
      method: "DELETE",
    }),

  updatePackage: (payload: {
    package_name?: string;
    active_slots?: MealSlot[];
    meals_per_day?: number;
    low_balance_threshold?: number;
    payment_day_of_month?: number | null;
    veg_price?: number | null;
    nonveg_price?: number | null;
  }) =>
    request<PackageConfig>("/api/package", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  simulateWhatsApp: (message: string) =>
    request<WebhookActionResult>("/api/webhook/simulate", {
      method: "POST",
      body: JSON.stringify({ message, sender: "web-simulator" }),
    }),
};
