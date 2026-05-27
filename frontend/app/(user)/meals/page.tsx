"use client"
import { useEffect, useRef, useState } from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Search, Loader2, AlertTriangle, Trash2, BookOpen, Zap, ScrollText, History, Camera, Upload, X, Sparkles } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { foods, meals, type FoodOut, type MealLogOut, type MealType, type FoodImageAnalysisOut } from "@/lib/api"
import { RecipeBuilder } from "./recipe-builder"
import { MyRecipes } from "./my-recipes"
import { MealHistory } from "./meal-history"
import { RateFoodButton } from "@/components/food-rating-button"
import { SourceBadge } from "@/components/source-badge"

export default function MealsPage() {
  const token = useAuth((s) => s.accessToken)!

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-primary">Nhật ký ăn</h1>
        <p className="text-muted-foreground">Ghi món ăn: tìm nhanh, nhận diện ảnh, tạo công thức, hoặc dùng lại template</p>
      </div>

      <Tabs defaultValue="quick">
        <TabsList className="grid w-full grid-cols-5 md:w-[860px]">
          <TabsTrigger value="quick"><Zap className="mr-1 h-4 w-4" /> Quick Log</TabsTrigger>
          <TabsTrigger value="image"><Camera className="mr-1 h-4 w-4" /> Nhận diện ảnh</TabsTrigger>
          <TabsTrigger value="builder"><BookOpen className="mr-1 h-4 w-4" /> Recipe Builder</TabsTrigger>
          <TabsTrigger value="my-recipes"><ScrollText className="mr-1 h-4 w-4" /> My Recipes</TabsTrigger>
          <TabsTrigger value="history"><History className="mr-1 h-4 w-4" /> Lịch sử</TabsTrigger>
        </TabsList>

        <TabsContent value="quick">
          <QuickLog token={token} />
        </TabsContent>

        <TabsContent value="image">
          <FoodImageAnalysis token={token} />
        </TabsContent>

        <TabsContent value="builder">
          <RecipeBuilder />
        </TabsContent>

        <TabsContent value="my-recipes">
          <MyRecipes />
        </TabsContent>

        <TabsContent value="history">
          <MealHistory />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// ============================================================================
// Quick Log tab — autocomplete dropdown + recent searches + log directly
// ============================================================================
const RECENT_KEY = "nutrition-recent-searches"
const MAX_RECENT = 10

function loadRecent(): string[] {
  if (typeof window === "undefined") return []
  try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]") } catch { return [] }
}
function saveRecent(q: string) {
  if (typeof window === "undefined" || !q.trim()) return
  const cur = loadRecent().filter((x: string) => x.toLowerCase() !== q.toLowerCase())
  cur.unshift(q)
  localStorage.setItem(RECENT_KEY, JSON.stringify(cur.slice(0, MAX_RECENT)))
}

function QuickLog({ token }: { token: string }) {
  const [query, setQuery] = useState("")
  const [results, setResults] = useState<FoodOut[]>([])
  const [searching, setSearching] = useState(false)
  const [showDropdown, setShowDropdown] = useState(false)
  const [today, setToday] = useState<MealLogOut[]>([])
  const [recent, setRecent] = useState<string[]>([])
  const debounceRef = useRef<NodeJS.Timeout>()

  const refreshToday = () => meals.list(token).then(setToday)
  useEffect(() => { refreshToday(); setRecent(loadRecent()) }, [token])

  // Debounced live search khi user gõ
  function onQueryChange(v: string) {
    setQuery(v)
    clearTimeout(debounceRef.current)
    if (v.length < 1) {
      setResults([]); setShowDropdown(true)  // show recent
      return
    }
    if (v.length < 2) { setShowDropdown(true); return }
    debounceRef.current = setTimeout(async () => {
      setSearching(true)
      try {
        const res = await foods.search(token, v, 8)
        setResults(res.items)
        setShowDropdown(true)
      } finally { setSearching(false) }
    }, 250)
  }

  // Submit form: search & save query to recent
  async function onSearch(e: React.FormEvent) {
    e.preventDefault()
    if (!query.trim()) return
    saveRecent(query)
    setRecent(loadRecent())
    setSearching(true)
    try {
      const res = await foods.search(token, query, 10)
      setResults(res.items)
      setShowDropdown(false)  // close dropdown after explicit search
    } finally { setSearching(false) }
  }

  function pickRecent(q: string) {
    setQuery(q); setShowDropdown(false)
    saveRecent(q); setRecent(loadRecent())
    // Trigger immediate search
    foods.search(token, q, 10).then((r) => setResults(r.items))
  }

  function clearRecent() {
    localStorage.removeItem(RECENT_KEY); setRecent([])
  }

  async function logFood(food: FoodOut, mealType: MealType) {
    const grams = 100
    const cal = food.calories ? (food.calories * grams) / 100 : 0
    const protein = food.protein_g ? (food.protein_g * grams) / 100 : 0
    const fat = food.fat_g ? (food.fat_g * grams) / 100 : 0
    const carbs = food.carbs_g ? (food.carbs_g * grams) / 100 : 0
    const fiber = food.fiber_g ? (food.fiber_g * grams) / 100 : 0
    await meals.log(token, {
      food_id: food.id, food_name: food.food_name, meal_type: mealType,
      serving_grams: grams, calories: cal, protein_g: protein, fat_g: fat,
      net_carbs_g: Math.max(0, carbs - fiber),
    })
    await refreshToday()
  }

  async function deleteMeal(id: number) {
    await meals.delete(token, id)
    await refreshToday()
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader><CardTitle>Tìm món ăn</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={onSearch} className="relative flex gap-2">
            <div className="relative flex-1">
              <Input
                placeholder="Gõ tên món (chicken, beef, gà, bò...)"
                value={query}
                onChange={(e) => onQueryChange(e.target.value)}
                onFocus={() => setShowDropdown(true)}
                onBlur={() => setTimeout(() => setShowDropdown(false), 200)}
              />

              {/* Autocomplete dropdown */}
              {showDropdown && (
                <div className="absolute left-0 right-0 top-full z-10 mt-1 max-h-80 overflow-y-auto rounded-md border bg-card shadow-lg">
                  {/* Recent searches */}
                  {query.length < 1 && recent.length > 0 && (
                    <div>
                      <div className="flex items-center justify-between border-b bg-secondary/40 px-3 py-1.5 text-[10px] uppercase tracking-wider text-muted-foreground">
                        <span>Tìm kiếm gần đây</span>
                        <button type="button" onClick={clearRecent} className="hover:text-destructive">Xóa</button>
                      </div>
                      {recent.map((r) => (
                        <button key={r} type="button"
                          onMouseDown={(e) => e.preventDefault()}
                          onClick={() => pickRecent(r)}
                          className="block w-full border-b px-3 py-1.5 text-left text-sm hover:bg-accent/20 last:border-b-0">
                          <span className="text-muted-foreground">⏱</span> {r}
                        </button>
                      ))}
                    </div>
                  )}

                  {/* Live results */}
                  {query.length >= 2 && (
                    <div>
                      {searching && (
                        <div className="px-3 py-2 text-sm text-muted-foreground">
                          <Loader2 className="inline h-3 w-3 animate-spin" /> Đang tìm…
                        </div>
                      )}
                      {!searching && results.length === 0 && (
                        <div className="px-3 py-2 text-sm text-muted-foreground">Không tìm thấy.</div>
                      )}
                      {results.map((f) => (
                        <button key={f.id} type="button"
                          onMouseDown={(e) => e.preventDefault()}
                          onClick={() => { setQuery(f.food_name); saveRecent(f.food_name); setRecent(loadRecent()); setShowDropdown(false) }}
                          className="block w-full border-b px-3 py-2 text-left text-sm hover:bg-accent/20 last:border-b-0">
                          <div className="font-medium truncate">{f.food_name}</div>
                          <div className="text-xs text-muted-foreground">
                            {f.calories?.toFixed(0) || "—"} kcal/100g · NutriScore {f.nutriscore_grade || "—"}
                          </div>
                          <SourceBadge kind="food-db" className="mt-1" />
                        </button>
                      ))}
                    </div>
                  )}

                  {query.length < 1 && recent.length === 0 && (
                    <div className="px-3 py-2 text-xs text-muted-foreground">
                      Chưa có lịch sử tìm kiếm. Gõ để search live.
                    </div>
                  )}
                </div>
              )}
            </div>
            <Button type="submit" disabled={searching}>
              {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Tìm
            </Button>
          </form>

          {results.length > 0 && !showDropdown && (
            <div className="mt-4 divide-y rounded-md border">
              {results.map((f) => (
                <FoodRow key={f.id} food={f} onLog={(meal) => logFood(f, meal)} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Đã log hôm nay ({today.length})</CardTitle></CardHeader>
        <CardContent>
          {today.length === 0 ? (
            <p className="text-sm text-muted-foreground">Chưa có bữa nào.</p>
          ) : (
            <ul className="divide-y">
              {today.slice().reverse().map((m) => (
                <li key={m.id} className="flex items-center justify-between py-3">
                  <div>
                    <div className="font-medium">{m.food_name_snapshot}</div>
                    <div className="text-xs text-muted-foreground">
                      {m.meal_type} · {m.calories.toFixed(0)} kcal · NutriScore {m.ai_nutriscore || "—"}
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      <SourceBadge kind={m.food_id ? "food-db" : "manual"} />
                      {m.ai_nutriscore && <SourceBadge kind="ai" />}
                    </div>
                    {m.allergy_alert && (
                      <span className="mt-1 inline-flex items-center gap-1 rounded bg-destructive/10 px-1.5 py-0.5 text-xs text-destructive">
                        <AlertTriangle className="h-3 w-3" /> {m.allergy_alert}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <RateFoodButton
                      mealLogId={m.id}
                      foodId={m.food_id}
                      foodName={m.food_name_snapshot}
                      calories={m.calories}
                      proteinG={m.protein_g}
                      fatG={m.fat_g}
                      netCarbsG={m.net_carbs_g}
                      compact
                    />
                    <Button variant="ghost" size="icon" onClick={() => deleteMeal(m.id)}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

// ============================================================================
// Food Image Analysis tab
// ============================================================================
const GOAL_OPTIONS = ["Giảm cân", "Tăng cơ", "Duy trì cân nặng", "Ăn lành mạnh"]

function FoodImageAnalysis({ token }: { token: string }) {
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [goal, setGoal] = useState("Giảm cân")
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<FoodImageAnalysisOut | null>(null)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  function onFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    setFile(f)
    setResult(null)
    setError(null)
    const url = URL.createObjectURL(f)
    setPreview(url)
  }

  function clearFile() {
    setFile(null)
    setPreview(null)
    setResult(null)
    setError(null)
    if (inputRef.current) inputRef.current.value = ""
  }

  async function analyze() {
    if (!file) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const data = await meals.analyzeImage(token, file, goal)
      setResult(data)
    } catch (e: any) {
      setError(e?.message || "Lỗi phân tích ảnh. Vui lòng thử lại.")
    } finally {
      setLoading(false)
    }
  }

  const macros = result?.macros

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Camera className="h-5 w-5 text-primary" /> Nhận diện món ăn từ ảnh
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Upload area */}
          <div
            onClick={() => inputRef.current?.click()}
            className="relative flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-primary/30 bg-secondary/20 p-6 transition hover:border-primary/60 hover:bg-secondary/40"
          >
            <input
              ref={inputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={onFileChange}
            />
            {preview ? (
              <div className="relative">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={preview} alt="preview" className="max-h-56 rounded-md object-contain" />
                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); clearFile() }}
                  className="absolute -right-2 -top-2 rounded-full bg-destructive p-1 text-white shadow"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <div className="text-center">
                <Upload className="mx-auto h-8 w-8 text-muted-foreground" />
                <p className="mt-2 text-sm font-medium">Nhấn để chọn ảnh</p>
                <p className="text-xs text-muted-foreground">JPEG, PNG, WEBP</p>
              </div>
            )}
          </div>

          {/* Goal selector */}
          <div className="flex flex-wrap items-center gap-2">
            <Label className="shrink-0 text-sm">Mục tiêu:</Label>
            {GOAL_OPTIONS.map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => setGoal(g)}
                className={`rounded-full border px-3 py-1 text-xs transition ${
                  goal === g
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card hover:bg-accent/20"
                }`}
              >
                {g}
              </button>
            ))}
          </div>

          <Button onClick={analyze} disabled={!file || loading} className="w-full sm:w-auto">
            {loading ? (
              <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Đang phân tích…</>
            ) : (
              <><Sparkles className="mr-2 h-4 w-4" /> Phân tích món ăn</>
            )}
          </Button>

          {error && (
            <div className="flex items-start gap-2 rounded-md bg-destructive/10 p-3 text-sm text-destructive">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> {error}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Results */}
      {result && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Kết quả phân tích</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {result.food_items && result.food_items.length > 0 && (
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Món nhận diện được</p>
                <div className="flex flex-wrap gap-2">
                  {result.food_items.map((item, i) => (
                    <span key={i} className="rounded-full bg-primary/10 px-3 py-1 text-sm font-medium text-primary">
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {macros && (
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Dinh dưỡng ước tính</p>
                <SourceBadge kind="ai" className="mb-2" />
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[
                    { label: "Calories", value: macros.calories, unit: "kcal", color: "text-orange-600" },
                    { label: "Protein", value: macros.protein, unit: "g", color: "text-blue-600" },
                    { label: "Carbs", value: macros.carbs, unit: "g", color: "text-yellow-600" },
                    { label: "Fat", value: macros.fat, unit: "g", color: "text-red-500" },
                  ].map(({ label, value, unit, color }) => (
                    <div key={label} className="rounded-lg border bg-card p-3 text-center">
                      <div className={`text-xl font-bold ${color}`}>
                        {value != null ? Number(value).toFixed(0) : "—"}
                        <span className="ml-0.5 text-xs font-normal text-muted-foreground">{unit}</span>
                      </div>
                      <div className="mt-0.5 text-xs text-muted-foreground">{label}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {result.advice && (
              <div className="rounded-md bg-secondary/40 p-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Lời khuyên dinh dưỡng</p>
                <p className="mt-1 text-sm leading-relaxed">{result.advice}</p>
              </div>
            )}

            <p className="text-xs text-muted-foreground">
              Kết quả chỉ mang tính tham khảo. Để ghi vào nhật ký, dùng tab Quick Log hoặc Recipe Builder.
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

function FoodRow({ food, onLog }: { food: FoodOut; onLog: (mealType: MealType) => Promise<void> }) {
  const [loading, setLoading] = useState<string | null>(null)
  const allergens = [
    food.contains_gluten && "gluten", food.contains_dairy && "dairy",
    food.contains_nuts && "nuts", food.contains_soy && "soy",
    food.contains_eggs && "eggs", food.contains_fish && "fish",
  ].filter(Boolean) as string[]

  async function handle(meal: MealType) {
    setLoading(meal)
    try { await onLog(meal) } finally { setLoading(null) }
  }

  return (
    <div className="flex items-center justify-between p-3 hover:bg-accent/10">
      <div className="min-w-0 flex-1 pr-4">
        <div className="truncate font-medium">{food.food_name}</div>
        <div className="text-xs text-muted-foreground">
          {food.calories?.toFixed(0) || "—"} kcal · {food.protein_g?.toFixed(0) || 0}g protein
          · NutriScore {food.nutriscore_grade || "—"}
        </div>
        <SourceBadge kind="food-db" className="mt-1" />
        {allergens.length > 0 && (
          <div className="mt-1 flex gap-1">
            {allergens.map((a) => (
              <span key={a} className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-800">{a}</span>
            ))}
          </div>
        )}
      </div>
      <div className="flex flex-wrap justify-end gap-1">
        <RateFoodButton
          foodId={food.id}
          foodName={food.food_name}
          calories={food.calories ?? 0}
          proteinG={food.protein_g ?? 0}
          fatG={food.fat_g ?? 0}
          netCarbsG={Math.max(0, (food.carbs_g ?? 0) - (food.fiber_g ?? 0))}
          compact
        />
        {(["breakfast", "lunch", "dinner", "snack"] as const).map((m) => (
          <Button key={m} size="sm" variant="outline" onClick={() => handle(m)} disabled={loading !== null}>
            {loading === m ? <Loader2 className="h-3 w-3 animate-spin" /> : m}
          </Button>
        ))}
      </div>
    </div>
  )
}
