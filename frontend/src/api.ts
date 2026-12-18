import type {
  AuthTokenResponse,
  DashboardSummary,
  EntryType,
  LogScope,
  MealSlot,
  PackageConfig,
  TiffinLog,
  UserProfile,
  WebhookActionResult,
} from "./types";

const API_BASE = import.meta.env.VITE_API_URL || "";
const TOKEN_KEY = "tiffintrack_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/auth/")) {
      setStoredToken(null);
      window.dispatchEvent(new Event("tiffintrack:unauthorized"));
    }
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
  register: async (payload: { name: string; phone_number: string; password: string }) => {
    const res = await request<AuthTokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredToken(res.access_token);
    return res;
  },

  login: async (payload: { phone_number: string; password: string }) => {
    const res = await request<AuthTokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredToken(res.access_token);
    return res;
  },

  me: () => request<UserProfile>("/api/auth/me"),

  logout: () => {
    setStoredToken(null);
  },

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
    slot_reminder_times?: Record<string, string>;
    is_paused?: boolean;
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
