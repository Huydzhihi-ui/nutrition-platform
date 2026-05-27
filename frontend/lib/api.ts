/**
 * Typed API client for the FastAPI backend.
 *
 * After running `npm run gen-types` (which fetches /api/v1/openapi.json),
 * import types from `./api-types.ts` for full end-to-end type safety.
 * Until then we use plain interfaces below for the most common shapes.
 */

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
const API_PREFIX = `/api/${process.env.NEXT_PUBLIC_API_VERSION || "v1"}`

export interface UserOut {
  id: number
  email: string
  full_name: string | null
  role: "user" | "admin"
  is_active: boolean
  created_at: string
}

export interface ProfileOut {
  weight_kg: number
  height_cm: number
  age: number
  gender: "nam" | "nu"
  activity_level: "none" | "light" | "moderate" | "active"
  goal: "lose" | "maintain" | "gain"
  allergies: string[]
  dietary_restrictions: string[]
  bmr: number | null
  tdee: number | null
  target_cal: number | null
  date_of_birth: string | null
  address: string | null
}

export interface FoodOut {
  id: number
  food_id_hash: string
  food_name: string
  food_name_vi?: string | null
  food_type?: string | null
  food_category?: string | null
  calories?: number | null
  protein_g?: number | null
  fat_g?: number | null
  carbs_g?: number | null
  fiber_g?: number | null
  nutriscore_grade?: string | null
  source?: string | null
  contains_gluten: boolean
  contains_dairy: boolean
  contains_nuts: boolean
  contains_soy: boolean
  contains_eggs: boolean
  contains_fish: boolean
}

export interface FoodSearchResponse {
  items: FoodOut[]
  total: number
  page: number
  size: number
}

export interface AutocompleteItem {
  id: number
  food_name: string
  food_name_en?: string | null
  calories?: number | null
  food_type?: string | null
}

export interface FoodRatingPayload {
  food_id?: number | null
  meal_log_id?: number | null
  food_name?: string | null
  calories?: number | null
  protein_g?: number | null
  fat_g?: number | null
  net_carbs_g?: number | null
  rating: number
  note?: string | null
}

export interface FoodRatingOut {
  id: number
  user_id: number
  food_id: number | null
  meal_log_id: number | null
  food_name_snapshot: string
  calories: number
  protein_g: number
  fat_g: number
  net_carbs_g: number
  rating: number
  note: string | null
  created_at: string
  updated_at: string
}

export interface TopRatedFoodOut {
  food_id: number | null
  food_name: string
  calories: number
  protein_g: number
  fat_g: number
  net_carbs_g: number
  avg_rating: number
  rating_count: number
  latest_rating_at: string
}

export type MealType = "breakfast" | "lunch" | "dinner" | "snack"

export interface MealLogOut {
  id: number
  food_id: number | null
  food_name_snapshot: string
  meal_type: MealType
  serving_grams: number
  calories: number
  protein_g: number
  fat_g: number
  net_carbs_g: number
  ai_nutriscore: string | null
  allergy_alert: string | null
  log_date: string
  logged_at: string
}

export interface DashboardOut {
  date: string
  target_cal: number | null
  consumed_cal: number
  remaining_cal: number | null
  macros: { protein: number; fat: number; net_carbs: number }
  by_meal: Record<string, number>
  log_count: number
}

export interface HealthScoreComponent {
  key: string
  label: string
  score: number
  max_score: number
  detail: string
}

export interface DailyHealthScoreOut {
  date: string
  score: number
  label: string
  target_cal: number
  consumed_cal: number
  log_count: number
  allergy_alert_count: number
  components: HealthScoreComponent[]
}

export interface NutritionDelta {
  calories: number
  protein_g: number
  fat_g: number
  carbs_g: number
}

export interface SwapOriginal {
  food_id: number
  food_name: string
  calories: number
  cluster_id?: number | null
}

export interface FoodCandidate {
  food_id: number
  food_name: string
  calories: number
  protein_g: number
  fat_g: number
  carbs_g: number
  nutriscore_grade?: string | null
  score: number
  reason_tags: string[]
  nutrition_delta: NutritionDelta
}

export interface SwapResult {
  found: boolean
  original?: SwapOriginal | null
  match_confidence?: string | null
  blocked_unsafe_count: number
  total_candidates_checked?: number
  candidates: FoodCandidate[]
  reason?: string | null
}

export interface HealthyFoodOut {
  food_id: number
  food_name: string
  calories: number
  nutriscore_grade?: string | null
  protein_g: number
  fat_g: number
  carbs_g: number
}

export interface HealthyResult {
  max_cal: number
  blocked_unsafe_count: number
  recommendations: HealthyFoodOut[]
  reason?: string | null
}

export interface ChatSessionOut {
  id: number
  title: string
  created_at: string
  updated_at: string
}

export interface ChatMessageOut {
  id: number
  role: "user" | "assistant" | "system"
  content: string
  created_at: string
}

export interface ChatAskOut {
  user_message: ChatMessageOut
  assistant_message: ChatMessageOut
  retrieved_context: string | null
}

class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : JSON.stringify(detail))
    this.status = status
    this.detail = detail
  }
}

/**
 * Try to refresh access_token using stored refresh_token.
 * Returns new access_token if successful, null otherwise.
 *
 * Triggers /login redirect if refresh also fails (token completely dead).
 */
async function tryRefreshToken(): Promise<string | null> {
  if (typeof window === "undefined") return null
  try {
    const stored = localStorage.getItem("nutrition-auth")
    if (!stored) return null
    const parsed = JSON.parse(stored)
    const refreshToken = parsed?.state?.refreshToken
    if (!refreshToken) return null

    const res = await fetch(`${API_BASE}${API_PREFIX}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
    if (!res.ok) return null

    const data = await res.json()
    // Update zustand store directly via localStorage
    parsed.state.accessToken = data.access_token
    parsed.state.refreshToken = data.refresh_token
    localStorage.setItem("nutrition-auth", JSON.stringify(parsed))
    return data.access_token
  } catch {
    return null
  }
}

function redirectToLogin() {
  if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
    // Clear stale tokens before redirect
    try {
      const stored = localStorage.getItem("nutrition-auth")
      if (stored) {
        const parsed = JSON.parse(stored)
        parsed.state.accessToken = null
        parsed.state.refreshToken = null
        localStorage.setItem("nutrition-auth", JSON.stringify(parsed))
      }
    } catch {}
    window.location.href = "/login"
  }
}

function getStoredAccessToken(): string | null {
  if (typeof window === "undefined") return null
  try {
    const stored = localStorage.getItem("nutrition-auth")
    if (!stored) return null
    const parsed = JSON.parse(stored)
    return parsed?.state?.accessToken || null
  } catch {
    return null
  }
}

async function rawFetch(path: string, token: string | null | undefined, init: RequestInit) {
  const { headers, ...rest } = init
  return fetch(`${API_BASE}${API_PREFIX}${path}`, {
    ...rest,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(headers as Record<string, string>),
    },
  })
}

async function multipartRequest<T>(
  path: string,
  form: FormData,
  token: string | null | undefined,
): Promise<T> {
  let activeToken = getStoredAccessToken() || token
  let res = await fetch(`${API_BASE}${API_PREFIX}${path}`, {
    method: "POST",
    headers: {
      ...(activeToken ? { Authorization: `Bearer ${activeToken}` } : {}),
    },
    body: form,
  })

  if (res.status === 401 && activeToken) {
    const newToken = await tryRefreshToken()
    if (newToken) {
      activeToken = newToken
      res = await fetch(`${API_BASE}${API_PREFIX}${path}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${activeToken}` },
        body: form,
      })
    }
    if (res.status === 401) {
      redirectToLogin()
      throw new ApiError(401, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
    }
  }

  if (!res.ok) {
    let detail: unknown = await res.text()
    try { detail = JSON.parse(detail as string) } catch {}
    throw new ApiError(res.status, (detail as any)?.detail ?? detail)
  }
  return res.json()
}

async function request<T>(
  path: string,
  init: RequestInit & { token?: string | null } = {},
): Promise<T> {
  const { token: inToken, ...rest } = init
  let token = inToken
  let res = await rawFetch(path, token, rest)

  // Auto-refresh on 401: try once, retry the original request
  if (res.status === 401 && token) {
    const newToken = await tryRefreshToken()
    if (newToken) {
      token = newToken
      res = await rawFetch(path, token, rest)
    }
    if (res.status === 401) {
      // Both original and refresh failed → kick to login
      redirectToLogin()
      throw new ApiError(401, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
    }
  }

  if (!res.ok) {
    let detail: unknown = await res.text()
    try { detail = JSON.parse(detail as string) } catch {}
    throw new ApiError(res.status, (detail as any)?.detail ?? detail)
  }
  if (res.status === 204) return null as T
  return res.json()
}

// ----- Auth -----

export const auth = {
  register: (email: string, password: string, full_name?: string) =>
    request<UserOut>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  login: (email: string, password: string) =>
    request<{ access_token: string; refresh_token: string; token_type: string }>(
      "/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
    ),
  forgotPassword: (email: string) =>
    request<{ message: string; dev_code: string | null }>(
      "/auth/forgot-password",
      { method: "POST", body: JSON.stringify({ email }) },
    ),
  resetPassword: (email: string, code: string, new_password: string) =>
    request<UserOut>("/auth/reset-password", {
      method: "POST", body: JSON.stringify({ email, code, new_password }),
    }),
}

// ----- Users -----

export const users = {
  me: (token: string) => request<UserOut>("/users/me", { token }),
  updateMe: (token: string, payload: { full_name?: string; email?: string }) =>
    request<UserOut>("/users/me", {
      method: "PATCH", token, body: JSON.stringify(payload),
    }),
  deleteMe: (token: string) =>
    request<void>("/users/me", { method: "DELETE", token }),
  getProfile: (token: string) =>
    request<ProfileOut | null>("/users/me/profile", { token }),
  upsertProfile: (token: string, payload: Partial<ProfileOut>) =>
    request<ProfileOut>("/users/me/profile", {
      method: "PUT", token, body: JSON.stringify(payload),
    }),
}

// ----- Foods -----

export const foods = {
  search: (token: string, q: string, size = 20, page = 1) =>
    request<FoodSearchResponse>(
      `/foods?q=${encodeURIComponent(q)}&size=${size}&page=${page}`,
      { token },
    ),
  autocomplete: (token: string, q: string, limit = 10) =>
    request<AutocompleteItem[]>(
      `/foods/autocomplete?q=${encodeURIComponent(q)}&limit=${limit}`,
      { token },
    ),
  rate: (token: string, payload: FoodRatingPayload) =>
    request<FoodRatingOut>("/foods/ratings", {
      method: "POST", token, body: JSON.stringify(payload),
    }),
  topRated: (token: string, period: "week" | "month" = "week", limit = 10) =>
    request<TopRatedFoodOut[]>(`/foods/ratings/top?period=${period}&limit=${limit}`, { token }),
}

// ----- Meals -----

export interface FoodImageMacros {
  calories?: number | null
  protein?: number | null
  carbs?: number | null
  fat?: number | null
}

export interface FoodImageAnalysisOut {
  food_items?: string[] | null
  macros?: FoodImageMacros | null
  advice?: string | null
  [key: string]: unknown
}

export const NUTRITION_DAY_CHANGED_EVENT = "nutrition:day-changed"

function emitNutritionDayChanged() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(NUTRITION_DAY_CHANGED_EVENT))
  }
}

export const meals = {
  log: (token: string, payload: { food_id?: number | null; custom_food_id?: number | null; food_name: string; meal_type: MealType; serving_grams?: number; calories: number; protein_g?: number; fat_g?: number; net_carbs_g?: number; log_date?: string }) =>
    request<MealLogOut>("/meals", {
      method: "POST", token, body: JSON.stringify(payload),
    }).then((item) => {
      emitNutritionDayChanged()
      return item
    }),
  list: (token: string, log_date?: string) =>
    request<MealLogOut[]>(
      `/meals${log_date ? `?log_date=${log_date}` : ""}`,
      { token },
    ),
  delete: (token: string, id: number) =>
    request<void>(`/meals/${id}`, { method: "DELETE", token }).then((item) => {
      emitNutritionDayChanged()
      return item
    }),
  dashboard: (token: string, log_date?: string) =>
    request<DashboardOut>(
      `/meals/dashboard${log_date ? `?log_date=${log_date}` : ""}`,
      { token },
    ),
  history: (token: string, page = 1, size = 50) =>
    request<{ items: MealLogOut[]; total: number; page: number; size: number; pages: number }>(
      `/meals/history?page=${page}&size=${size}`, { token },
    ),
  analyzeImage: async (token: string, file: File, goal = "Giảm cân") => {
    const form = new FormData()
    form.append("file", file)
    form.append("goal", goal)
    return multipartRequest<FoodImageAnalysisOut>("/meals/analyze-image", form, token)
  },
}

// ----- Recommendations -----

export const recommendations = {
  swap: (token: string, opts: { food_name?: string; food_id?: number; top_k?: number }) => {
    const params = new URLSearchParams()
    if (opts.food_name) params.set("food_name", opts.food_name)
    if (opts.food_id != null) params.set("food_id", String(opts.food_id))
    params.set("top_k", String(opts.top_k ?? 3))
    return request<SwapResult>(`/recommendations/swap?${params}`, { token })
  },
  healthy: (token: string, max_cal = 500, top_k = 3) =>
    request<HealthyResult>(
      `/recommendations/healthy?max_cal=${max_cal}&top_k=${top_k}`,
      { token },
    ),
}

// ----- Chat -----

export const chat = {
  listSessions: (token: string) =>
    request<ChatSessionOut[]>("/chat/sessions", { token }),
  createSession: (token: string, title = "New conversation") =>
    request<ChatSessionOut>("/chat/sessions", {
      method: "POST", token, body: JSON.stringify({ title }),
    }),
  listMessages: (token: string, sessionId: number) =>
    request<ChatMessageOut[]>(`/chat/sessions/${sessionId}/messages`, { token }),
  ask: (token: string, sessionId: number, query: string) =>
    request<ChatAskOut>(`/chat/sessions/${sessionId}/ask`, {
      method: "POST", token, body: JSON.stringify({ query }),
    }),
  deleteSession: (token: string, sessionId: number) =>
    request<void>(`/chat/sessions/${sessionId}`, { method: "DELETE", token }),
  fridge: (token: string, text: string, max_cal: number = 500) =>
    request<{ matched_keywords: string[]; candidates: { food_id: number; food_name: string; calories: number }[]; reason?: string | null }>(
      "/chat/fridge", {
        method: "POST", token, body: JSON.stringify({ text, max_cal }),
      },
    ),
}

export { ApiError }

// ----- Recipes -----

export interface RecipeIngredientIn {
  food_id?: number | null
  ingredient_name: string
  grams: number
  calories?: number | null
  protein_g?: number | null
  fat_g?: number | null
  net_carbs_g?: number | null
}

export interface RecipeIngredientOut extends RecipeIngredientIn {
  id: number
  calories_snapshot: number
  protein_g_snapshot: number
  fat_g_snapshot: number
  net_carbs_snapshot: number
  added_at: string
}

export interface RecipeOut {
  id: number
  name: string
  description: string | null
  source: "manual" | "ai_suggested" | "template"
  is_template: boolean
  total_calories: number
  total_protein_g: number
  total_fat_g: number
  total_net_carbs_g: number
  total_grams: number
  created_at: string
  updated_at: string
  ingredients: RecipeIngredientOut[]
}

export interface RecipeListItem {
  id: number
  name: string
  total_calories: number
  total_grams: number
  is_template: boolean
  created_at: string
}

export interface AISuggestedIngredient {
  name: string
  estimated_grams: number
  note: string | null
}

export interface AISuggestOut {
  dish_name: string
  ingredients: AISuggestedIngredient[]
  estimated_total_calories: number | null
  cooking_note: string | null
}

export const recipes = {
  create: (token: string, payload: { name: string; description?: string; ingredients: RecipeIngredientIn[]; is_template?: boolean; source?: "manual" | "ai_suggested" }) =>
    request<RecipeOut>("/recipes", {
      method: "POST", token, body: JSON.stringify(payload),
    }),
  list: (token: string) =>
    request<RecipeListItem[]>("/recipes", { token }),
  get: (token: string, id: number) =>
    request<RecipeOut>(`/recipes/${id}`, { token }),
  delete: (token: string, id: number) =>
    request<void>(`/recipes/${id}`, { method: "DELETE", token }),
  log: (token: string, id: number, payload: { meal_type: MealType; serving_multiplier?: number; log_date?: string }) =>
    request<MealLogOut>(`/recipes/${id}/log`, {
      method: "POST", token, body: JSON.stringify(payload),
    }).then((item) => {
      emitNutritionDayChanged()
      return item
    }),
  aiSuggest: (token: string, dish_name: string) =>
    request<AISuggestOut>("/recipes/ai-suggest", {
      method: "POST", token, body: JSON.stringify({ dish_name }),
    }),
}

// ----- Admin DB Manager -----

export interface TableInfo {
  name: string
  schema_name: string
  row_count: number
  size_pretty: string
}

export interface ColumnInfo {
  name: string
  data_type: string
  is_nullable: boolean
  column_default: string | null
  character_maximum_length: number | null
}

export interface IndexInfo {
  name: string
  definition: string
}

export interface TableSchemaOut {
  table: string
  columns: ColumnInfo[]
  indexes: IndexInfo[]
  primary_keys: string[]
}

export interface RowsResponse {
  columns: string[]
  rows: Record<string, any>[]
  total: number
  page: number
  size: number
}

export interface ExecResponse {
  columns: string[]
  rows: Record<string, any>[]
  row_count: number
  elapsed_ms: number
}

export const adminDb = {
  listTables: (token: string) =>
    request<TableInfo[]>("/admin/db/tables", { token }),
  schema: (token: string, table: string) =>
    request<TableSchemaOut>(`/admin/db/tables/${table}/schema`, { token }),
  rows: (token: string, table: string, page = 1, size = 50) =>
    request<RowsResponse>(`/admin/db/tables/${table}/rows?page=${page}&size=${size}`, { token }),
  exec: (token: string, sql: string) =>
    request<ExecResponse>("/admin/db/exec", {
      method: "POST", token, body: JSON.stringify({ sql }),
    }),
}

// ----- Admin CDC -----

export interface CDCEvent {
  topic: string
  op: string
  source_ts: number | null
  received_at: string
  payload: Record<string, any>
}

export const adminCdc = {
  events: (token: string, limit = 20) =>
    request<{ events: CDCEvent[] }>(`/admin/cdc/events?limit=${limit}`, { token }),
  counters: (token: string) =>
    request<Record<string, number>>("/admin/cdc/counters", { token }),
}

// ----- Apple Health Dashboard -----

export interface DayBreakdown {
  date: string
  calories: number
  protein_g: number
  fat_g: number
  net_carbs_g: number
  log_count: number
}

export interface MealTypeBreakdown {
  meal_type: string
  calories: number
  count: number
}

export interface TimeRangeDashboard {
  period: "today" | "week" | "month" | "year"
  start_date: string
  end_date: string
  target_cal: number | null
  today_calories: number
  today_protein_g: number
  today_fat_g: number
  today_net_carbs_g: number
  today_remaining: number | null
  today_log_count: number
  total_calories: number
  avg_daily_calories: number
  days_logged: number
  daily: DayBreakdown[]
  by_meal_today: MealTypeBreakdown[]
}

export interface Highlight {
  icon: string
  title: string
  description: string
  kind: "achievement" | "warning" | "info"
}

export interface HighlightsOut {
  streak_days: number
  best_nutriscore_today: string | null
  highest_cal_meal_today: string | null
  items: Highlight[]
}

export const dashboard = {
  range: (token: string, period: "today" | "week" | "month" | "year") =>
    request<TimeRangeDashboard>(`/meals/dashboard/range?period=${period}`, { token }),
  highlights: (token: string) =>
    request<HighlightsOut>("/meals/highlights", { token }),
  healthScore: (token: string, logDate?: string) =>
    request<DailyHealthScoreOut>(`/meals/health-score${logDate ? `?log_date=${logDate}` : ""}`, { token }),
}

// ----- Daily Goals (profile) -----

export interface DailyGoalOut {
  id: number
  date: string
  target_cal: number
}

export const dailyGoals = {
  list: (token: string) => request<DailyGoalOut[]>("/users/me/daily-goals", { token }),
  upsert: (token: string, date: string, target_cal: number) =>
    request<DailyGoalOut>("/users/me/daily-goals", {
      method: "PUT", token,
      body: JSON.stringify({ date, target_cal }),
    }).then((item) => {
      emitNutritionDayChanged()
      return item
    }),
  delete: (token: string, id: number) =>
    request<void>(`/users/me/daily-goals/${id}`, { method: "DELETE", token }).then((item) => {
      emitNutritionDayChanged()
      return item
    }),
}

// ----- Admin Users -----

export interface UserListItem {
  id: number
  email: string
  full_name: string | null
  role: "user" | "admin"
  is_active: boolean
  created_at: string
  meal_log_count: number
  last_log_date: string | null
}

export const adminUsers = {
  list: (token: string) => request<UserListItem[]>("/admin/users", { token }),
  setRole: (token: string, userId: number, role: "user" | "admin") =>
    request<{ id: number; email: string; role: string }>(`/admin/users/${userId}/role`, {
      method: "PATCH", token, body: JSON.stringify({ role }),
    }),
  setActive: (token: string, userId: number, is_active: boolean) =>
    request<{ id: number; is_active: boolean }>(`/admin/users/${userId}/active`, {
      method: "PATCH", token, body: JSON.stringify({ is_active }),
    }),
  delete: (token: string, userId: number) =>
    request<void>(`/admin/users/${userId}`, { method: "DELETE", token }),
}

// ----- Admin System -----

export interface ServiceStatus {
  name: string
  container: string
  healthy: boolean
  detail: string
  url: string | null
}

export const adminSystem = {
  services: (token: string) => request<ServiceStatus[]>("/admin/system/services", { token }),
  logs: (token: string, service: string, lines = 50) =>
    request<{ service: string; container: string; lines: number; log: string }>(
      `/admin/system/logs/${service}?lines=${lines}`, { token },
    ),
}

// ----- Admin ML -----

export interface MLHealth {
  status: string
  is_trained: boolean
  has_embedder: boolean
  has_faiss: boolean
  metrics: Record<string, any>
  detail?: string
}

export const adminML = {
  health: (token: string) => request<MLHealth>("/admin/ml/health", { token }),
  retrain: (token: string) =>
    request<{ status: string; metrics: Record<string, any> }>("/admin/retrain", {
      method: "POST",
      token,
    }),
}

// ----- Admin Data Quality -----

export interface DataQualityField {
  field: string
  present: number
  missing: number
  pct: number
}

export interface DataQualityOut {
  total_foods: number
  fields: DataQualityField[]
}

export const adminQuality = {
  get: (token: string) => request<DataQualityOut>("/admin/data-quality", { token }),
}

// ----- Weekly Menu -----

export interface WeeklyMealSlot {
  meal_type: "breakfast" | "lunch" | "dinner" | "snack"
  cal_budget: number
  foods: HealthyFoodOut[]
}

export interface WeeklyDayPlan {
  day_index: number
  day_label: string
  date: string
  meals: WeeklyMealSlot[]
}

export interface WeeklyMenuOut {
  week_start: string
  target_cal: number
  days: WeeklyDayPlan[]
  blocked_unsafe_count: number
}

export interface SavedWeeklyMenuSummary {
  id: number
  week_start: string
  target_cal: number
  blocked_unsafe_count: number
  created_at: string
  updated_at: string
}

export interface SavedWeeklyMenuOut extends SavedWeeklyMenuSummary {
  menu: WeeklyMenuOut
}

export const weeklyMenu = {
  generate: (token: string, startDate?: string, foodsPerSlot = 2) => {
    const params = new URLSearchParams({ foods_per_slot: String(foodsPerSlot) })
    if (startDate) params.set("start_date", startDate)
    return request<WeeklyMenuOut>(`/recommendations/weekly-menu?${params}`, { token })
  },
  save: (token: string, menu: WeeklyMenuOut) =>
    request<SavedWeeklyMenuOut>("/recommendations/weekly-menu/saved", {
      method: "POST", token, body: JSON.stringify(menu),
    }),
  history: (token: string, limit = 24) =>
    request<SavedWeeklyMenuSummary[]>(`/recommendations/weekly-menu/saved?limit=${limit}`, { token }),
  getSaved: (token: string, id: number) =>
    request<SavedWeeklyMenuOut>(`/recommendations/weekly-menu/saved/${id}`, { token }),
}

// ----- Weight Logs -----

export interface WeightLogOut {
  id: number
  weight_kg: number
  logged_at: string  // ISO datetime
}

export const weights = {
  list: (token: string) => request<WeightLogOut[]>("/users/me/weights", { token }),
  add: (token: string, weight_kg: number, logged_at?: string) =>
    request<WeightLogOut>("/users/me/weights", {
      method: "POST", token,
      body: JSON.stringify({ weight_kg, logged_at: logged_at || null }),
    }),
  delete: (token: string, id: number) =>
    request<void>(`/users/me/weights/${id}`, { method: "DELETE", token }),
}
