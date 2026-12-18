export type MealSlot = "Morning" | "Afternoon" | "Night";
export type EntryType = "veg" | "nonveg" | "advance" | "skip";
export type LogScope = "all" | "cycle";

export interface UserProfile {
  id: number;
  name: string;
  phone_number: string;
  whatsapp_verified: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface PackageConfig {
  package_name: string;
  active_slots: MealSlot[];
  meals_per_day: number;
  low_balance_threshold: number;
  payment_day_of_month: number | null;
  slot_reminder_times: Record<string, string>;
  is_paused: boolean;
  is_configured: boolean;
  updated_at: string;
}

export interface LastAdvanceInfo {
  id: number;
  logged_at: string;
  amount: number | null;
  meals_credited: number;
  notes: string | null;
}

export interface DashboardSummary {
  remaining_meals: number;
  is_low_balance: boolean;
  low_balance_threshold: number;
  estimated_days_left: number;
  cycle_veg_count: number;
  cycle_nonveg_count: number;
  cycle_skip_count: number;
  all_time_veg_count: number;
  all_time_nonveg_count: number;
  all_time_skip_count: number;
  next_payment_due_date: string | null;
  days_until_payment: number | null;
  last_advance: LastAdvanceInfo | null;
  package: PackageConfig;
}

export interface TiffinLog {
  id: number;
  entry_type: EntryType;
  meal_slot: MealSlot | null;
  meals_delta: number;
  amount: number | null;
  notes: string | null;
  source: "web" | "whatsapp" | "cron";
  logged_at: string;
  created_at: string;
}

export interface WebhookActionResult {
  status: string;
  reply: string;
  whatsapp_sent: boolean;
  entry: TiffinLog | null;
  remaining_meals: number;
}
