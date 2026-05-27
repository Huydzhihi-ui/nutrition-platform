"use client"
import { useState } from "react"
import Link from "next/link"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Sparkles, Salad, Refrigerator, Loader2, Shield, AlertCircle,
  TrendingUp, TrendingDown, CalendarDays, ArrowRight,
} from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import {
  recommendations, chat as chatApi, ApiError,
  type SwapResult, type HealthyResult, type FoodCandidate,
} from "@/lib/api"
import { SourceBadge } from "@/components/source-badge"

const REASON_TAG_VI: Record<string, string> = {
  same_cluster: "Cùng nhóm dinh dưỡng",
  similar_calories: "Calo tương đương",
  same_category: "Cùng nhóm thực phẩm",
  same_food_type: "Cùng loại thực phẩm",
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

function ErrorCard({ message }: { message: string }) {
  return (
    <div className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
      <AlertCircle className="h-4 w-4 shrink-0" /> {message}
    </div>
  )
}

function AllergenBanner({ count, total }: { count: number; total?: number }) {
  if (!count) return null
  return (
    <div className="flex items-center gap-2 text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-md p-2">
      <Shield className="h-4 w-4 shrink-0" />
      Đã chặn {count} món do allergen{total ? ` (kiểm tra ${total} ứng viên)` : ""}
    </div>
  )
}

function CandidateItem({ c }: { c: FoodCandidate }) {
  return (
    <li className="p-3 space-y-1.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-medium">{c.food_name}</div>
          <div className="flex flex-wrap gap-2 mt-0.5 text-xs text-muted-foreground">
            <span>{c.calories.toFixed(0)} kcal</span>
            {c.nutriscore_grade && (
              <span className="bg-primary/10 text-primary px-1 rounded font-semibold">{c.nutriscore_grade}</span>
            )}
            <SourceBadge kind="food-db" />
          </div>
        </div>
        <div className="shrink-0 text-right">
          <div className="text-sm font-bold text-primary">{(c.score * 100).toFixed(0)}%</div>
          <div className="text-xs text-muted-foreground">điểm gợi ý</div>
        </div>
      </div>
      {c.reason_tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {c.reason_tags.map((tag) => (
            <span key={tag} className="text-xs bg-blue-50 text-blue-700 border border-blue-100 px-1.5 py-0.5 rounded-full">
              {REASON_TAG_VI[tag] ?? tag}
            </span>
          ))}
        </div>
      )}
      {c.nutrition_delta && (
        <div className="flex flex-wrap gap-2">
          <DeltaBadge value={c.nutrition_delta.calories} unit=" kcal" />
          <DeltaBadge value={c.nutrition_delta.protein_g} unit="g P" />
          <DeltaBadge value={c.nutrition_delta.fat_g} unit="g F" />
          <DeltaBadge value={c.nutrition_delta.carbs_g} unit="g C" />
        </div>
      )}
    </li>
  )
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-md border border-muted bg-muted/40 p-4 text-sm text-muted-foreground text-center">
      {message}
    </div>
  )
}

export default function DiscoverPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-primary">Khám phá món ăn</h1>
        <p className="text-muted-foreground">
          Công cụ gợi ý theo dữ liệu món · Smart Swap (KMeans) · NutriScore khi nguồn món có sẵn · Smart Fridge (NLP)
        </p>
      </div>

      {/* Weekly menu call-to-action */}
      <Link href="/weekly-menu">
        <Card className="border-primary/30 bg-primary/5 hover:bg-primary/10 transition-colors cursor-pointer">
          <CardContent className="flex items-center gap-4 py-4 px-5">
            <div className="rounded-md bg-primary/10 p-2.5">
              <CalendarDays className="h-5 w-5 text-primary" />
            </div>
            <div className="flex-1">
              <div className="font-semibold text-primary">Thực đơn theo tuần</div>
              <div className="text-sm text-muted-foreground">
                Tạo kế hoạch ăn 7 ngày tự động theo mục tiêu calo và dị ứng của bạn.
              </div>
            </div>
            <ArrowRight className="h-4 w-4 text-primary shrink-0" />
          </CardContent>
        </Card>
      </Link>

      <Tabs defaultValue="swap">
        <TabsList className="grid w-full grid-cols-3 md:w-[600px]">
          <TabsTrigger value="swap"><Sparkles className="mr-1 h-4 w-4" /> Smart Swap</TabsTrigger>
          <TabsTrigger value="healthy"><Salad className="mr-1 h-4 w-4" /> Theo NutriScore</TabsTrigger>
          <TabsTrigger value="fridge"><Refrigerator className="mr-1 h-4 w-4" /> Smart Fridge</TabsTrigger>
        </TabsList>

        <TabsContent value="swap"><SmartSwapTab /></TabsContent>
        <TabsContent value="healthy"><HealthyTab /></TabsContent>
        <TabsContent value="fridge"><SmartFridgeTab /></TabsContent>
      </Tabs>
    </div>
  )
}

// ============================================================================
function SmartSwapTab() {
  const token = useAuth((s) => s.accessToken)!
  const [query, setQuery] = useState("")
  const [result, setResult] = useState<SwapResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run() {
    const q = query.trim()
    if (!q) { setError("Vui lòng nhập tên món cần tìm thay thế."); return }
    setError(null)
    setLoading(true)
    try {
      setResult(await recommendations.swap(token, { food_name: q, top_k: 5 }))
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Đã xảy ra lỗi. Vui lòng thử lại.")
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Sparkles className="h-5 w-5 text-accent" /> Smart Swap</CardTitle>
        <CardDescription>
          Nhập tên món để tìm món tương tự cùng cluster dinh dưỡng và sắp xếp theo điểm gợi ý.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex gap-2">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run()}
            placeholder="Ví dụ: chicken, cơm trắng, salad..."
          />
          <Button onClick={run} disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Tìm"}
          </Button>
        </div>

        {error && <ErrorCard message={error} />}

        {result && (
          <div className="space-y-2">
            {result.original && (
              <div className="rounded-md border bg-secondary/30 p-3 text-sm">
                <div className="text-muted-foreground text-xs">
                  Món gốc{result.match_confidence ? ` (${result.match_confidence})` : ""}:
                </div>
                <div className="font-medium">{result.original.food_name}</div>
                <div className="text-xs text-muted-foreground">
                  {result.original.calories.toFixed(0)} kcal
                  {result.original.cluster_id != null ? ` · cluster #${result.original.cluster_id}` : ""}
                </div>
              </div>
            )}
            <AllergenBanner count={result.blocked_unsafe_count} total={result.total_candidates_checked} />
            {result.candidates.length > 0 ? (
              <ul className="divide-y rounded-md border">
                {result.candidates.map((c) => <CandidateItem key={c.food_id} c={c} />)}
              </ul>
            ) : (
              <EmptyState message={result.reason || "Không tìm thấy món thay thế sau bộ lọc hiện có."} />
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

// ============================================================================
function HealthyTab() {
  const token = useAuth((s) => s.accessToken)!
  const [maxCal, setMaxCal] = useState<number | "">(300)
  const [result, setResult] = useState<HealthyResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run() {
    const cal = Number(maxCal)
    if (!Number.isFinite(cal) || cal <= 0) {
      setError("Giới hạn calo phải là số dương hợp lệ.")
      return
    }
    setError(null)
    setLoading(true)
    try {
      setResult(await recommendations.healthy(token, cal, 5))
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Đã xảy ra lỗi. Vui lòng thử lại.")
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Salad className="h-5 w-5 text-primary" /> Gợi ý theo dữ liệu có nguồn</CardTitle>
        <CardDescription>Ưu tiên món có NutriScore, chất xơ, protein và ngưỡng calo. Bộ lọc dị ứng phụ thuộc dữ liệu đã khai báo và nguồn món ăn.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex items-end gap-2">
          <div className="space-y-1">
            <Label>Giới hạn kcal</Label>
            <Input
              type="number"
              min={50}
              max={2000}
              value={maxCal}
              onChange={(e) => setMaxCal(e.target.value === "" ? "" : Number(e.target.value))}
              className="w-36"
            />
          </div>
          <Button onClick={run} disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Gợi ý"}
          </Button>
        </div>

        {error && <ErrorCard message={error} />}

        {result && (
          <div className="space-y-2">
            <AllergenBanner count={result.blocked_unsafe_count} />
            {result.recommendations.length > 0 ? (
              <ul className="divide-y rounded-md border">
                {result.recommendations.map((r) => (
                  <li key={r.food_id} className="flex items-center justify-between p-3">
                    <div className="space-y-0.5">
                      <div className="font-medium">{r.food_name}</div>
                      <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                        <span>{r.calories.toFixed(0)} kcal</span>
                        <span>P {r.protein_g.toFixed(0)}g</span>
                        <span>F {r.fat_g.toFixed(0)}g</span>
                        <span>C {r.carbs_g.toFixed(0)}g</span>
                        {r.nutriscore_grade && (
                          <span className="bg-primary/10 text-primary px-1 rounded font-semibold">{r.nutriscore_grade}</span>
                        )}
                        <SourceBadge kind="food-db" />
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState message={result.reason || "Không tìm thấy món phù hợp."} />
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

// ============================================================================
function SmartFridgeTab() {
  const token = useAuth((s) => s.accessToken)!
  const [text, setText] = useState("")
  const [maxCal, setMaxCal] = useState<number | "">(500)
  const [result, setResult] = useState<{ matched_keywords: string[]; candidates: { food_id: number; food_name: string; calories: number }[]; reason?: string | null } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run() {
    if (!text.trim()) { setError("Vui lòng mô tả nguyên liệu trong tủ lạnh."); return }
    const cal = Number(maxCal)
    if (!Number.isFinite(cal) || cal <= 0) { setError("Giới hạn calo phải là số dương hợp lệ."); return }
    setError(null)
    setLoading(true)
    try {
      setResult(await chatApi.fridge(token, text.trim(), cal))
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Đã xảy ra lỗi. Vui lòng thử lại.")
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Refrigerator className="h-5 w-5 text-primary" /> Smart Fridge NLP</CardTitle>
        <CardDescription>
          Mô tả tủ lạnh bằng tiếng Việt để NLP nhận dạng nguyên liệu rồi gợi món theo dữ liệu hiện có.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-col gap-2 md:flex-row">
          <Input
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run()}
            placeholder="Ví dụ: Tủ lạnh có gà, cà chua, rau bina..."
            className="flex-1"
          />
          <Input
            type="number"
            min={50}
            max={2000}
            value={maxCal}
            onChange={(e) => setMaxCal(e.target.value === "" ? "" : Number(e.target.value))}
            className="w-32"
            placeholder="Max kcal"
          />
          <Button onClick={run} disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Tìm"}
          </Button>
        </div>

        {error && <ErrorCard message={error} />}

        {result && (
          <div className="space-y-2">
            {result.matched_keywords.length > 0 && (
              <div className="text-sm">
                <span className="text-muted-foreground">Nhận dạng: </span>
                {result.matched_keywords.map((k) => (
                  <span key={k} className="mr-1 rounded bg-accent/20 px-1.5 py-0.5 text-xs">{k}</span>
                ))}
              </div>
            )}
            {result.candidates.length > 0 ? (
              <ul className="divide-y rounded-md border">
                {result.candidates.map((c) => (
                  <li key={c.food_id} className="flex items-center justify-between p-3">
                    <div className="font-medium">{c.food_name}</div>
                    <div className="text-sm text-muted-foreground">{c.calories.toFixed(0)} kcal</div>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState message={result.reason || "Không tìm thấy món phù hợp với nguyên liệu."} />
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
