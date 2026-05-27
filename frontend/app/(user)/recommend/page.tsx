"use client"
import { useRef, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Sparkles, Salad, Loader2, Shield, AlertCircle, TrendingUp, TrendingDown, PlusCircle, Check } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { recommendations, meals, ApiError, type SwapResult, type HealthyResult, type FoodCandidate, type HealthyFoodOut, type MealType } from "@/lib/api"
import { FoodSearchCombobox } from "@/components/food-search-combobox"
import { RateFoodButton } from "@/components/food-rating-button"
import { SourceBadge } from "@/components/source-badge"

const REASON_TAG_VI: Record<string, string> = {
  same_cluster: "Cùng nhóm dinh dưỡng",
  similar_calories: "Calo tương đương",
  same_category: "Cùng nhóm thực phẩm",
  same_food_type: "Cùng loại thực phẩm",
}

const MEAL_TYPE_VI: Record<MealType, string> = {
  breakfast: "Sáng",
  lunch: "Trưa",
  dinner: "Tối",
  snack: "Snack",
}

function DeltaBadge({ value, unit }: { value: number; unit: string }) {
  if (Math.abs(value) < 0.5) return null
  const isPos = value > 0
  return (
    <span className={`inline-flex items-center gap-0.5 text-xs font-medium ${isPos ? "text-red-600" : "text-green-600"}`}>
      {isPos ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
      {isPos ? "+" : ""}{value.toFixed(0)}{unit}
    </span>
  )
}

function QuickLogButton({ token, foodId, foodName, calories, proteinG, fatG, carbsG }: {
  token: string
  foodId: number
  foodName: string
  calories: number
  proteinG: number
  fatG: number
  carbsG: number
}) {
  const [open, setOpen] = useState(false)
  const [logging, setLogging] = useState(false)
  const [done, setDone] = useState(false)
  const btnRef = useRef<HTMLDivElement>(null)

  async function log(type: MealType) {
    setOpen(false)
    setLogging(true)
    try {
      await meals.log(token, {
        food_id: foodId,
        food_name: foodName,
        meal_type: type,
        serving_grams: 100,
        calories,
        protein_g: proteinG,
        fat_g: fatG,
        net_carbs_g: carbsG,
      })
      setDone(true)
      setTimeout(() => setDone(false), 2500)
    } catch {
      // silent fail — user can retry
    } finally {
      setLogging(false)
    }
  }

  return (
    <div ref={btnRef} className="relative">
      <button
        type="button"
        disabled={logging}
        onClick={() => setOpen((o) => !o)}
        className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border transition-colors ${
          done
            ? "border-emerald-300 bg-emerald-50 text-emerald-700"
            : "border-border bg-background hover:bg-accent text-muted-foreground hover:text-foreground"
        }`}
      >
        {logging ? (
          <Loader2 className="h-3 w-3 animate-spin" />
        ) : done ? (
          <Check className="h-3 w-3" />
        ) : (
          <PlusCircle className="h-3 w-3" />
        )}
        {done ? "Đã ghi" : "Ghi vào bữa ăn"}
      </button>

      {open && (
        <div className="absolute bottom-full mb-1 left-0 z-50 rounded-md border bg-popover shadow-md py-1 min-w-[120px]">
          {(Object.entries(MEAL_TYPE_VI) as [MealType, string][]).map(([type, label]) => (
            <button
              key={type}
              type="button"
              onMouseDown={(e) => { e.preventDefault(); log(type) }}
              className="w-full px-3 py-1.5 text-left text-sm hover:bg-accent"
            >
              {label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function CandidateCard({ c, token }: { c: FoodCandidate; token: string }) {
  return (
    <li className="p-3 space-y-1.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-medium">{c.food_name}</div>
          <div className="flex flex-wrap gap-2 mt-1">
            <span className="text-xs text-muted-foreground">{c.calories.toFixed(0)} kcal</span>
            {c.nutriscore_grade && (
              <span className="text-xs bg-primary/10 text-primary px-1 rounded font-semibold">
                {c.nutriscore_grade}
              </span>
            )}
            <SourceBadge kind="food-db" />
          </div>
        </div>
        <div className="text-right shrink-0">
          <div className="text-sm font-bold text-primary">{(c.score * 100).toFixed(0)}%</div>
          <div className="text-xs text-muted-foreground">điểm gợi ý</div>
        </div>
      </div>

      {/* Reason tags */}
      {c.reason_tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {c.reason_tags.map((tag) => (
            <span key={tag} className="text-xs bg-blue-50 text-blue-700 border border-blue-100 px-1.5 py-0.5 rounded-full">
              {REASON_TAG_VI[tag] ?? tag}
            </span>
          ))}
        </div>
      )}

      {/* Nutrition delta */}
      {c.nutrition_delta && (
        <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
          <DeltaBadge value={c.nutrition_delta.calories} unit=" kcal" />
          <DeltaBadge value={c.nutrition_delta.protein_g} unit="g P" />
          <DeltaBadge value={c.nutrition_delta.fat_g} unit="g F" />
          <DeltaBadge value={c.nutrition_delta.carbs_g} unit="g C" />
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <QuickLogButton
          token={token}
          foodId={c.food_id}
          foodName={c.food_name}
          calories={c.calories}
          proteinG={c.protein_g}
          fatG={c.fat_g}
          carbsG={c.carbs_g}
        />
        <RateFoodButton
          foodId={c.food_id}
          foodName={c.food_name}
          calories={c.calories}
          proteinG={c.protein_g}
          fatG={c.fat_g}
          netCarbsG={c.carbs_g}
          compact
        />
      </div>
    </li>
  )
}

function HealthyItemRow({ r, token }: { r: HealthyFoodOut; token: string }) {
  return (
    <li className="flex items-center justify-between p-3 gap-3">
      <div className="space-y-1 flex-1 min-w-0">
        <div className="font-medium">{r.food_name}</div>
        <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
          <span>{r.calories.toFixed(0)} kcal</span>
          <span>P {r.protein_g.toFixed(0)}g</span>
          <span>F {r.fat_g.toFixed(0)}g</span>
          <span>C {r.carbs_g.toFixed(0)}g</span>
          {r.nutriscore_grade && (
            <span className="bg-primary/10 text-primary px-1 rounded font-semibold">
              {r.nutriscore_grade}
            </span>
          )}
          <SourceBadge kind="food-db" />
        </div>
        <div className="flex flex-wrap gap-2">
          <QuickLogButton
            token={token}
            foodId={r.food_id}
            foodName={r.food_name}
            calories={r.calories}
            proteinG={r.protein_g}
            fatG={r.fat_g}
            carbsG={r.carbs_g}
          />
          <RateFoodButton
            foodId={r.food_id}
            foodName={r.food_name}
            calories={r.calories}
            proteinG={r.protein_g}
            fatG={r.fat_g}
            netCarbsG={r.carbs_g}
            compact
          />
        </div>
      </div>
    </li>
  )
}

export default function RecommendPage() {
  const token = useAuth((s) => s.accessToken)!

  const [swapQuery, setSwapQuery] = useState("")
  const [swapFoodId, setSwapFoodId] = useState<number | null>(null)
  const [swapResult, setSwapResult] = useState<SwapResult | null>(null)
  const [swapping, setSwapping] = useState(false)
  const [swapError, setSwapError] = useState<string | null>(null)

  const [maxCal, setMaxCal] = useState<number | "">(300)
  const [healthyResult, setHealthyResult] = useState<HealthyResult | null>(null)
  const [healthyLoading, setHealthyLoading] = useState(false)
  const [healthyError, setHealthyError] = useState<string | null>(null)

  async function runSwap() {
    const query = swapQuery.trim()
    if (!query && swapFoodId == null) {
      setSwapError("Vui lòng nhập hoặc chọn tên món cần tìm thay thế.")
      return
    }
    setSwapError(null)
    setSwapping(true)
    try {
      setSwapResult(await recommendations.swap(token, {
        food_name: query || undefined,
        food_id: swapFoodId ?? undefined,
        top_k: 5,
      }))
    } catch (e) {
      setSwapError(e instanceof ApiError ? String(e.detail || e.message) : "Đã xảy ra lỗi. Vui lòng thử lại.")
      setSwapResult(null)
    } finally {
      setSwapping(false)
    }
  }

  async function runHealthy() {
    const cal = Number(maxCal)
    if (!Number.isFinite(cal) || cal <= 0) {
      setHealthyError("Giới hạn calo phải là số dương hợp lệ.")
      return
    }
    setHealthyError(null)
    setHealthyLoading(true)
    try {
      setHealthyResult(await recommendations.healthy(token, cal, 5))
    } catch (e) {
      setHealthyError(e instanceof ApiError ? String(e.detail || e.message) : "Đã xảy ra lỗi. Vui lòng thử lại.")
      setHealthyResult(null)
    } finally {
      setHealthyLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">Gợi ý món ăn</h1>
        <p className="text-muted-foreground">
          Gợi ý thuật toán theo dữ liệu món và dị ứng đã khai báo
        </p>
      </div>

      {/* Smart Swap */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" /> Smart Swap
          </CardTitle>
          <CardDescription>
            Chọn món từ gợi ý hoặc gõ tên → hệ thống tìm món tương tự trong cùng nhóm dinh dưỡng (KMeans cluster),
            sắp xếp theo điểm gợi ý, lọc allergen theo dữ liệu hiện có.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex gap-2">
            <FoodSearchCombobox
              token={token}
              value={swapQuery}
              onValueChange={(v) => {
                setSwapQuery(v)
                // Clear selected food_id when user edits text manually
                setSwapFoodId(null)
              }}
              onSelect={(item) => {
                setSwapQuery(item.food_name)
                setSwapFoodId(item.id)
                setSwapError(null)
              }}
              onClear={() => { setSwapFoodId(null); setSwapResult(null) }}
              className="flex-1"
              disabled={swapping}
            />
            <Button onClick={runSwap} disabled={swapping}>
              {swapping ? <Loader2 className="h-4 w-4 animate-spin" /> : "Tìm"}
            </Button>
          </div>

          {swapFoodId != null && (
            <p className="text-xs text-emerald-700">
              Đã chọn món (food_id={swapFoodId}) — kết quả sẽ chính xác hơn khi tìm theo ID.
            </p>
          )}

          {swapError && (
            <div className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0" /> {swapError}
            </div>
          )}

          {swapResult && (
            <div className="space-y-3">
              {swapResult.original && (
                <div className="rounded-lg border bg-muted p-3 text-sm">
                  <div className="text-muted-foreground text-xs mb-0.5">
                    Món gốc{swapResult.match_confidence ? ` · ${swapResult.match_confidence} match` : ""}:
                  </div>
                  <div className="font-medium">{swapResult.original.food_name}</div>
                  <div className="text-xs text-muted-foreground">
                    {swapResult.original.calories.toFixed(0)} kcal
                    {swapResult.original.cluster_id != null ? ` · cluster #${swapResult.original.cluster_id}` : ""}
                  </div>
                </div>
              )}

              {swapResult.blocked_unsafe_count > 0 && (
                <div className="flex items-center gap-2 text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-md p-2">
                  <Shield className="h-4 w-4 shrink-0" />
                  Đã chặn {swapResult.blocked_unsafe_count} món chứa allergen của bạn
                  {swapResult.total_candidates_checked != null
                    ? ` (kiểm tra ${swapResult.total_candidates_checked} ứng viên)`
                    : ""}
                </div>
              )}

              {swapResult.candidates.length > 0 ? (
                <ul className="divide-y rounded-md border">
                  {swapResult.candidates.map((c) => (
                    <CandidateCard key={c.food_id} c={c} token={token} />
                  ))}
                </ul>
              ) : (
                <div className="rounded-md border border-muted bg-muted/40 p-4 text-sm text-muted-foreground text-center">
                  {swapResult.reason || "Không tìm thấy món thay thế sau bộ lọc hiện có."}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Healthy */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Salad className="h-5 w-5 text-primary" /> Gợi ý theo dữ liệu có nguồn
          </CardTitle>
          <CardDescription>
            Ưu tiên món có NutriScore, chất xơ, protein và ngưỡng calo bạn chọn.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="space-y-1">
              <Label>Giới hạn calo (kcal)</Label>
              <Input
                type="number"
                min={50}
                max={2000}
                value={maxCal}
                onChange={(e) => setMaxCal(e.target.value === "" ? "" : Number(e.target.value))}
                className={`w-36 ${healthyError && (!Number.isFinite(Number(maxCal)) || Number(maxCal) <= 0) ? "border-red-400" : ""}`}
              />
            </div>
            <Button onClick={runHealthy} disabled={healthyLoading}>
              {healthyLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Gợi ý"}
            </Button>
          </div>

          {healthyError && (
            <div className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0" /> {healthyError}
            </div>
          )}

          {healthyResult && (
            <div className="space-y-3">
              {healthyResult.blocked_unsafe_count > 0 && (
                <div className="flex items-center gap-2 text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-md p-2">
                  <Shield className="h-4 w-4 shrink-0" />
                  Đã chặn {healthyResult.blocked_unsafe_count} món do dị ứng
                </div>
              )}

              {healthyResult.recommendations.length > 0 ? (
                <ul className="divide-y rounded-md border">
                  {healthyResult.recommendations.map((r) => (
                    <HealthyItemRow key={r.food_id} r={r} token={token} />
                  ))}
                </ul>
              ) : (
                <div className="rounded-md border border-muted bg-muted/40 p-4 text-sm text-muted-foreground text-center">
                  {healthyResult.reason || "Không tìm thấy món phù hợp."}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
