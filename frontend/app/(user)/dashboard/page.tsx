"use client"
import { useEffect, useState, type ReactNode } from "react"
import Link from "next/link"
import {
  PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar,
  XAxis, YAxis, Tooltip, AreaChart, Area, CartesianGrid, Legend,
  LineChart, Line, ReferenceLine,
} from "recharts"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog"
import {
  Flame, Activity, TrendingUp, Sparkles, Drumstick, Cookie, Wheat,
  RefreshCw, Loader2, Edit3, Plus, Scale, Check, X, Calendar, Award,
  TrendingDown, ArrowDown, Flag, MoreVertical, Sun, Moon, ShieldCheck, Apple, Star, FileDown,
} from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import {
  dashboard, dailyGoals, weights, users, meals, foods,
  type TimeRangeDashboard, type HighlightsOut, type WeightLogOut, type ProfileOut, type UserOut, type MealLogOut, type TopRatedFoodOut, type DayBreakdown,
} from "@/lib/api"
import { RateFoodButton } from "@/components/food-rating-button"
import { adultMacroGramRanges, type MacroGramRange } from "@/lib/nutrition-standards"
import { SourceBadge } from "@/components/source-badge"

type Period = "today" | "week" | "month" | "year"

const MEAL_COLORS: Record<string, string> = {
  breakfast: "hsl(var(--accent))",
  lunch: "hsl(var(--primary))",
  dinner: "hsl(151 50% 35%)",
  snack: "hsl(86 50% 65%)",
}
const MEAL_VI: Record<string, string> = {
  breakfast: "Sáng", lunch: "Trưa", dinner: "Tối", snack: "Phụ",
}
const MONTHS_VI = ["Th1","Th2","Th3","Th4","Th5","Th6","Th7","Th8","Th9","Th10","Th11","Th12"]

export default function DashboardPage() {
  const token = useAuth((s) => s.accessToken)!
  const [period, setPeriod] = useState<Period>("today")
  const [data, setData] = useState<TimeRangeDashboard | null>(null)
  const [weekData, setWeekData] = useState<TimeRangeDashboard | null>(null)
  const [monthData, setMonthData] = useState<TimeRangeDashboard | null>(null)
  const [highlights, setHighlights] = useState<HighlightsOut | null>(null)
  const [weightLogs, setWeightLogs] = useState<WeightLogOut[]>([])
  const [profile, setProfile] = useState<ProfileOut | null>(null)
  const [me, setMe] = useState<UserOut | null>(null)
  const [todayMeals, setTodayMeals] = useState<MealLogOut[]>([])
  const [topPeriod, setTopPeriod] = useState<"week" | "month">("week")
  const [topRated, setTopRated] = useState<TopRatedFoodOut[]>([])
  const [topLoading, setTopLoading] = useState(false)
  const [loading, setLoading] = useState(true)

  async function refresh() {
    setLoading(true)
    try {
      const [d, h, w, week, month, p, u, mealLogs] = await Promise.all([
        dashboard.range(token, period),
        dashboard.highlights(token),
        weights.list(token),
        dashboard.range(token, "week"),
        dashboard.range(token, "month"),
        users.getProfile(token),
        users.me(token),
        meals.list(token, new Date().toISOString().slice(0, 10)),
      ])
      setData(d); setHighlights(h); setWeightLogs(w)
      setWeekData(week); setMonthData(month); setProfile(p); setMe(u); setTodayMeals(mealLogs)
    } finally { setLoading(false) }
  }
  useEffect(() => { refresh() }, [token, period])

  async function refreshTopRated(nextPeriod = topPeriod) {
    setTopLoading(true)
    try {
      setTopRated(await foods.topRated(token, nextPeriod, 10))
    } finally {
      setTopLoading(false)
    }
  }
  useEffect(() => { refreshTopRated(topPeriod) }, [token, topPeriod])

  if (loading || !data) {
    return (
      <div className="flex h-96 items-center justify-center text-muted-foreground">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Đang tải…
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground md:text-3xl">
            Chào buổi sáng, {me?.full_name?.split(" ").slice(-1)[0] || "bạn"}!
          </h1>
          <p className="text-muted-foreground">
            Hãy cùng duy trì thói quen dinh dưỡng lành mạnh.
          </p>
        </div>
        <div className="flex gap-2">
          <Tabs value={period} onValueChange={(v) => setPeriod(v as Period)}>
            <TabsList>
              <TabsTrigger value="today">Ngày</TabsTrigger>
              <TabsTrigger value="week">Tuần</TabsTrigger>
              <TabsTrigger value="month">Tháng</TabsTrigger>
              <TabsTrigger value="year">Năm</TabsTrigger>
            </TabsList>
          </Tabs>
          <ReportExportDialog />
          <Button variant="outline" size="icon" onClick={refresh}><RefreshCw className="h-4 w-4" /></Button>
        </div>
      </div>

      {/* Per-period content */}
      {period === "today" && (
        <TodayView
          data={data}
          weekData={weekData}
          monthData={monthData}
          todayMeals={todayMeals}
          highlights={highlights}
          profile={profile}
          token={token}
          topRated={topRated}
          topPeriod={topPeriod}
          topLoading={topLoading}
          onTopPeriodChange={setTopPeriod}
          onRated={refreshTopRated}
          onChange={refresh}
        />
      )}
      {period === "week" && <WeekView data={data} highlights={highlights} token={token} onChange={refresh} />}
      {period === "month" && <MonthView data={data} highlights={highlights} />}
      {period === "year" && <YearView data={data} />}

      {/* Weight chart — luôn hiện ở mọi tab */}
      <WeightWidget token={token} weightLogs={weightLogs} onChange={refresh} period={period} />

    </div>
  )
}

function periodLabel(p: Period): string {
  return p === "today" ? "Hôm nay" : p === "week" ? "7 ngày qua" : p === "month" ? "30 ngày qua" : "12 tháng qua"
}

function ReportExportDialog() {
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <FileDown className="h-4 w-4" />
          <span className="hidden sm:inline">Xuất PDF</span>
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Xuất báo cáo PDF</DialogTitle>
          <DialogDescription>
            Chọn khoảng thời gian. Báo cáo mở ở bản in để lưu PDF với font tiếng Việt ổn định.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Button asChild>
            <Link href="/reports/nutrition?period=week&export=1" target="_blank">
              Báo cáo 7 ngày
            </Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/reports/nutrition?period=month&export=1" target="_blank">
              Báo cáo 30 ngày
            </Link>
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

// ============================================================================
// TODAY view — focus on current snapshot
// ============================================================================
function TodayView({ data, weekData, monthData, todayMeals, highlights, profile, token, topRated, topPeriod, topLoading, onTopPeriodChange, onRated, onChange }: {
  data: TimeRangeDashboard
  weekData: TimeRangeDashboard | null
  monthData: TimeRangeDashboard | null
  todayMeals: MealLogOut[]
  highlights: HighlightsOut | null
  profile: ProfileOut | null
  token: string
  topRated: TopRatedFoodOut[]
  topPeriod: "week" | "month"
  topLoading: boolean
  onTopPeriodChange: (period: "week" | "month") => void
  onRated: () => void
  onChange: () => void
}) {
  const recommendations = [
    { icon: Sun, title: "Bữa sáng gợi ý", desc: "Yến mạch + Chuối + Hạt chia + Sữa chua", score: 92, tone: "emerald" },
    { icon: Sparkles, title: "Bữa trưa gợi ý", desc: "Cơm gạo lứt + Ức gà áp chảo + Rau luộc", score: 88, tone: "amber" },
    { icon: Moon, title: "Bữa tối gợi ý", desc: "Cá hồi nướng + Khoai lang + Salad rau củ", score: 90, tone: "indigo" },
  ] as const
  const mealRows = (["breakfast", "lunch", "dinner", "snack"] as const)
    .map((meal) => {
      const logs = todayMeals.filter((m) => m.meal_type === meal)
      return {
        meal_type: meal,
        count: logs.length,
        logs,
        calories: logs.reduce((s, m) => s + m.calories, 0),
        protein_g: logs.reduce((s, m) => s + m.protein_g, 0),
        net_carbs_g: logs.reduce((s, m) => s + m.net_carbs_g, 0),
        fat_g: logs.reduce((s, m) => s + m.fat_g, 0),
        last_time: logs[0]?.logged_at,
      }
    })
    .filter((m) => m.count > 0)

  const heatData = monthData ?? data

  if (data.target_cal == null) {
    return (
      <div className="space-y-5">
        <StreakHeatmapCard
          dailyData={heatData.daily}
          streakDays={highlights?.streak_days ?? 0}
          daysLogged={heatData.days_logged}
          targetCal={heatData.target_cal}
        />
        <ProfileTargetRequiredCard />
        <MealJournalCard mealRows={mealRows} onRated={onRated} />
      </div>
    )
  }

  const calPct = Math.min(100, (data.today_calories / data.target_cal) * 100)
  const overTarget = data.today_calories > data.target_cal
  const macroRanges = adultMacroGramRanges(data.target_cal)
  const trend = (weekData?.daily?.length ? weekData.daily : data.daily).map((d) => ({
    date: new Date(d.date).toLocaleDateString("vi-VN", { weekday: "short", day: "2-digit", month: "2-digit" }),
    calo: Math.round(d.calories),
    target: Math.round(data.target_cal!),
  }))

  return (
    <div className="space-y-5">
      <div className="grid gap-4 xl:grid-cols-4">
        <StreakHeatmapCard
          dailyData={heatData.daily}
          streakDays={highlights?.streak_days ?? 0}
          daysLogged={heatData.days_logged}
          targetCal={heatData.target_cal}
        />
        <MacroCard icon={<Activity className="h-4 w-4" />} label="Protein"
          value={data.today_protein_g} targetRange={macroRanges.protein} color="hsl(145 62% 34%)" soft="bg-emerald-100" />
        <MacroCard icon={<Wheat className="h-4 w-4" />} label="Carbs"
          value={data.today_net_carbs_g} targetRange={macroRanges.carbs} color="hsl(214 78% 50%)" soft="bg-blue-100" />
        <MacroCard icon={<Flame className="h-4 w-4" />} label="Fat"
          value={data.today_fat_g} targetRange={macroRanges.fat} color="hsl(35 92% 49%)" soft="bg-amber-100" />
      </div>

    <div className="grid gap-5 xl:grid-cols-[minmax(0,2.55fr)_minmax(320px,1fr)] xl:items-start">
      <div className="space-y-5">
        <div className="grid gap-5 2xl:grid-cols-[minmax(280px,0.85fr)_minmax(480px,1.7fr)]">
          <div className="space-y-5">
            <CalorieCard token={token} consumed={data.today_calories} target={data.target_cal}
              percent={calPct} over={overTarget} remaining={data.today_remaining ?? data.target_cal - data.today_calories}
              logCount={data.today_log_count} onTargetChanged={onChange} />
            <MealPacingCard mealRows={mealRows} target={data.target_cal} consumed={data.today_calories} />
          </div>

          <div className="space-y-5">
            <Card>
              <CardHeader className="flex-row items-center justify-between pb-2">
                <CardTitle className="text-lg">Xu hướng 7 ngày</CardTitle>
                <select className="h-8 rounded-md border bg-white px-2 text-xs">
                  <option>Calo (kcal)</option>
                </select>
              </CardHeader>
              <CardContent>
                <div className="h-[255px]">
                  <ResponsiveContainer>
                    <AreaChart data={trend} margin={{ top: 18, right: 10, bottom: 0, left: 0 }}>
                      <defs>
                        <linearGradient id="calorieFill" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="hsl(var(--primary))" stopOpacity={0.22} />
                          <stop offset="95%" stopColor="hsl(var(--primary))" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                      <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number) => [`${v} kcal`, "Calo"]} />
                      <ReferenceLine y={data.target_cal} stroke="hsl(210 10% 50%)" strokeDasharray="4 4"
                        label={{ value: `Mục tiêu: ${Math.round(data.target_cal)} kcal`, position: "right", fontSize: 10, fill: "hsl(210 10% 38%)" }} />
                      <Area type="monotone" dataKey="calo" stroke="hsl(var(--primary))" strokeWidth={2.5} fill="url(#calorieFill)" dot={{ r: 4, fill: "hsl(var(--primary))" }} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>

            <MealJournalCard mealRows={mealRows} onRated={onRated} />
          </div>
        </div>

        <TodayNutritionSummary
          consumed={data.today_calories}
          target={data.target_cal}
          protein={data.today_protein_g}
          carbs={data.today_net_carbs_g}
          fat={data.today_fat_g}
          mealCount={data.today_log_count}
        />
      </div>

      <div className="space-y-5">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-lg">
              Gợi ý AI
              <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700">BETA</span>
            </CardTitle>
            <CardDescription>Gợi ý thuật toán dựa trên mục tiêu và dữ liệu theo dõi của bạn.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {recommendations.map((item) => {
              const Icon = item.icon
              return (
                <div key={item.title} className="flex items-center gap-3 rounded-lg border bg-white/70 p-4">
                  <Icon className={`h-6 w-6 ${item.tone === "emerald" ? "text-emerald-600" : item.tone === "amber" ? "text-amber-500" : "text-indigo-500"}`} />
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold">{item.title}</div>
                    <div className="mt-1 text-xs leading-relaxed text-muted-foreground">{item.desc}</div>
                  </div>
                  <div className={`rounded-md px-3 py-2 text-center ${item.tone === "emerald" ? "bg-emerald-50 text-emerald-700" : item.tone === "amber" ? "bg-amber-50 text-amber-700" : "bg-indigo-50 text-indigo-700"}`}>
                    <div className="text-xl font-bold">{item.score}</div>
                    <div className="text-[10px]">Điểm gợi ý</div>
                  </div>
                </div>
              )
            })}
            <Button asChild className="w-full bg-primary hover:bg-primary-dark">
              <Link href="/recommend">Xem thêm gợi ý</Link>
            </Button>
          </CardContent>
        </Card>

        <TopRatedCard
          items={topRated}
          period={topPeriod}
          loading={topLoading}
          onPeriodChange={onTopPeriodChange}
        />

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Lưu ý dị ứng</CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex items-start gap-4">
              <div className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-emerald-50 text-primary ring-1 ring-emerald-100">
                <ShieldCheck className="h-8 w-8" />
              </div>
              <div className="text-sm">
                {(profile?.allergies || []).length === 0 ? (
                  <>
                    <div className="font-medium">Không có dị ứng nào được ghi nhận.</div>
                    <p className="mt-2 text-muted-foreground">Bạn có thể cập nhật thông tin dị ứng trong phần Hồ sơ.</p>
                  </>
                ) : (
                  <>
                    <div className="font-medium">Đang theo dõi {(profile?.allergies || []).length} dị ứng.</div>
                    <p className="mt-2 text-muted-foreground">{(profile?.allergies || []).join(", ")}</p>
                  </>
                )}
              </div>
            </div>
            <Button asChild variant="outline" className="w-full">
              <Link href="/profile">Cập nhật dị ứng</Link>
            </Button>
          </CardContent>
        </Card>

        {highlights && highlights.items.length > 0 && (
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-lg">Điểm nổi bật</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {highlights.items.slice(0, 3).map((h, i) => <HighlightCard key={i} {...h} />)}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
    </div>
  )
}

type TodayMealRow = {
  meal_type: "breakfast" | "lunch" | "dinner" | "snack"
  count: number
  logs: MealLogOut[]
  calories: number
  protein_g: number
  net_carbs_g: number
  fat_g: number
  last_time: string | undefined
}

function MealPacingCard({ mealRows, target, consumed }: {
  mealRows: TodayMealRow[]
  target: number
  consumed: number
}) {
  const progress = Math.min(100, (consumed / Math.max(1, target)) * 100)
  const recorded = new Set(mealRows.map((meal) => meal.meal_type))
  const missingMeals = (["breakfast", "lunch", "dinner", "snack"] as const)
    .filter((meal) => !recorded.has(meal))
    .map((meal) => MEAL_VI[meal])

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center justify-between text-lg">
          <span>Phân bổ bữa hôm nay</span>
          <span className="text-xs font-medium text-muted-foreground">{Math.round(progress)}% calo</span>
        </CardTitle>
        <CardDescription>Nhìn nhanh bữa nào đang chiếm nhiều năng lượng nhất.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {mealRows.length === 0 ? (
          <div className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
            Chưa có bữa nào. Ghi bữa đầu tiên để bắt đầu theo dõi phân bổ ngày.
          </div>
        ) : (
          mealRows.map((meal) => {
            const percent = Math.min(100, (meal.calories / Math.max(1, target)) * 100)
            return (
              <div key={meal.meal_type} className="rounded-lg border bg-white/65 p-3">
                <div className="flex items-center justify-between gap-3 text-sm">
                  <div className="flex items-center gap-2 font-semibold">
                    <MealGlyph meal={meal.meal_type} />
                    {MEAL_VI[meal.meal_type]}
                  </div>
                  <div className="text-right">
                    <div className="font-bold">{meal.calories.toFixed(0)} kcal</div>
                    <div className="text-[11px] text-muted-foreground">{meal.count} món</div>
                  </div>
                </div>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-secondary">
                  <div className="h-full rounded-full bg-primary" style={{ width: `${percent}%` }} />
                </div>
              </div>
            )
          })
        )}
        <div className="rounded-lg bg-secondary/45 px-3 py-2 text-xs text-muted-foreground">
          {missingMeals.length
            ? `Chưa ghi: ${missingMeals.join(", ")}.`
            : "Đã có dữ liệu cho đủ nhóm bữa trong ngày."}
        </div>
      </CardContent>
    </Card>
  )
}

function MealJournalCard({ mealRows, onRated }: {
  mealRows: TodayMealRow[]
  onRated: () => void
}) {
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle className="text-lg">Nhật ký bữa ăn</CardTitle>
        <Button asChild variant="outline" size="sm"><Link href="/meals"><Plus className="h-4 w-4" /> Thêm bữa ăn</Link></Button>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto rounded-lg border">
          <table className="min-w-[700px] w-full text-sm">
            <thead className="bg-secondary/50 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-3 text-left">Bữa ăn</th>
                <th className="px-4 py-3 text-right">Calo (kcal)</th>
                <th className="px-4 py-3 text-right">Protein (g)</th>
                <th className="px-4 py-3 text-right">Carbs (g)</th>
                <th className="px-4 py-3 text-right">Fat (g)</th>
                <th className="px-4 py-3 text-left">Trạng thái</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y bg-white/70">
              {mealRows.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-muted-foreground">Chưa có bữa nào hôm nay.</td>
                </tr>
              ) : mealRows.map((m) => (
                <tr key={m.meal_type}>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <MealGlyph meal={m.meal_type} />
                      <div>
                        <div className="font-medium">Bữa {MEAL_VI[m.meal_type]?.toLowerCase() || m.meal_type}</div>
                        <div className="text-xs text-muted-foreground">{m.count} món</div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {m.logs.some((log) => log.food_id) && <SourceBadge kind="food-db" />}
                          {m.logs.some((log) => !log.food_id) && <SourceBadge kind="manual" />}
                          {m.logs.some((log) => Boolean(log.ai_nutriscore)) && <SourceBadge kind="ai" />}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right font-medium">{m.calories.toFixed(0)}</td>
                  <td className="px-4 py-3 text-right">{m.protein_g.toFixed(0)}</td>
                  <td className="px-4 py-3 text-right">{m.net_carbs_g.toFixed(0)}</td>
                  <td className="px-4 py-3 text-right">{m.fat_g.toFixed(0)}</td>
                  <td className="px-4 py-3">
                    <span className="rounded-md bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700">Đã ghi nhận</span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex justify-end">
                      {m.logs[0] ? (
                        <RateFoodButton
                          mealLogId={m.logs[0].id}
                          foodId={m.logs[0].food_id}
                          foodName={m.logs[0].food_name_snapshot}
                          calories={m.logs[0].calories}
                          proteinG={m.logs[0].protein_g}
                          fatG={m.logs[0].fat_g}
                          netCarbsG={m.logs[0].net_carbs_g}
                          compact
                          onRated={onRated}
                        />
                      ) : (
                        <MoreVertical className="ml-auto h-4 w-4 text-muted-foreground" />
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  )
}

function TodayNutritionSummary({ consumed, target, protein, carbs, fat, mealCount }: {
  consumed: number
  target: number
  protein: number
  carbs: number
  fat: number
  mealCount: number
}) {
  const macroRanges = adultMacroGramRanges(target)
  const rows: Array<
    | { label: string; unit: string; value: number; target: number; targetRange?: never }
    | { label: string; unit: string; value: number; targetRange: MacroGramRange; target?: never }
  > = [
    { label: "Calo", unit: "kcal", value: consumed, target: target },
    { label: "Protein", unit: "g", value: protein, targetRange: macroRanges.protein },
    { label: "Carbs", unit: "g", value: carbs, targetRange: macroRanges.carbs },
    { label: "Fat", unit: "g", value: fat, targetRange: macroRanges.fat },
  ]

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-lg">Tổng kết dinh dưỡng hôm nay</CardTitle>
        <CardDescription className="space-y-2">
          <span className="block">Calo so với mục tiêu ngày; macro so với khoảng khuyến nghị người trưởng thành theo Bộ Y tế/Viện Dinh dưỡng 2016.</span>
          <SourceBadge kind="standard" />
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto rounded-lg border">
          <table className="min-w-[620px] w-full text-sm">
            <thead className="bg-secondary/50 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-3 text-left">Chỉ số</th>
                <th className="px-4 py-3 text-right">Đã nạp</th>
                <th className="px-4 py-3 text-right">Mục tiêu</th>
                <th className="px-4 py-3 text-right">Chênh lệch</th>
                <th className="px-4 py-3 text-left">Trạng thái</th>
              </tr>
            </thead>
            <tbody className="divide-y bg-white/70">
              {rows.map((row) => {
                const delta = row.targetRange ? macroRangeDelta(row.value, row.targetRange) : row.value - row.target
                const status = row.targetRange ? macroRangeStatus(row.value, row.targetRange) : nutritionStatus(delta, row.target)
                return (
                  <tr key={row.label}>
                    <td className="px-4 py-3 font-semibold">{row.label}</td>
                    <td className="px-4 py-3 text-right">{row.value.toFixed(0)} {row.unit}</td>
                    <td className="px-4 py-3 text-right text-muted-foreground">
                      {row.targetRange
                        ? `${row.targetRange.min.toFixed(0)}-${row.targetRange.max.toFixed(0)} ${row.unit}`
                        : `${row.target.toFixed(0)} ${row.unit}`}
                    </td>
                    <td className={`px-4 py-3 text-right font-medium ${status.deltaColor}`}>
                      {delta > 0 ? "+" : ""}{delta.toFixed(0)} {row.unit}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded-md px-2 py-1 text-xs font-semibold ${status.badge}`}>
                        {status.label}
                      </span>
                    </td>
                  </tr>
                )
              })}
              <tr>
                <td className="px-4 py-3 font-semibold">Số bữa</td>
                <td className="px-4 py-3 text-right">{mealCount}</td>
                <td className="px-4 py-3 text-right text-muted-foreground">4</td>
                <td className="px-4 py-3 text-right font-medium">{mealCount > 4 ? `+${mealCount - 4}` : mealCount - 4}</td>
                <td className="px-4 py-3">
                  <span className="rounded-md bg-emerald-50 px-2 py-1 text-xs font-semibold text-emerald-700">
                    Đã theo dõi
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  )
}

function nutritionStatus(delta: number, target: number) {
  const ratio = delta / Math.max(1, target)
  if (ratio > 0.15) {
    return { label: "Vượt", badge: "bg-red-50 text-red-700", deltaColor: "text-red-700" }
  }
  if (ratio < -0.15) {
    return { label: "Thiếu", badge: "bg-amber-50 text-amber-700", deltaColor: "text-amber-700" }
  }
  return { label: "Gần đạt", badge: "bg-emerald-50 text-emerald-700", deltaColor: "text-primary" }
}

function macroRangeDelta(value: number, targetRange: MacroGramRange) {
  if (value < targetRange.min) return value - targetRange.min
  if (value > targetRange.max) return value - targetRange.max
  return 0
}

function macroRangeStatus(value: number, targetRange: MacroGramRange) {
  if (value > targetRange.max) {
    return { label: "Vượt khoảng", badge: "bg-red-50 text-red-700", deltaColor: "text-red-700" }
  }
  if (value < targetRange.min) {
    return { label: "Dưới khoảng", badge: "bg-amber-50 text-amber-700", deltaColor: "text-amber-700" }
  }
  return { label: "Trong khoảng", badge: "bg-emerald-50 text-emerald-700", deltaColor: "text-primary" }
}

function TopRatedCard({ items, period, loading, onPeriodChange }: {
  items: TopRatedFoodOut[]
  period: "week" | "month"
  loading: boolean
  onPeriodChange: (period: "week" | "month") => void
}) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-3">
          <CardTitle className="flex items-center gap-2 text-lg">
            <Star className="h-5 w-5 fill-amber-400 text-amber-500" />
            Top món được đánh giá
          </CardTitle>
          <div className="flex rounded-md border bg-white p-0.5 text-xs">
            <button
              type="button"
              onClick={() => onPeriodChange("week")}
              className={`rounded px-2 py-1 ${period === "week" ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground"}`}
            >
              Tuần
            </button>
            <button
              type="button"
              onClick={() => onPeriodChange("month")}
              className={`rounded px-2 py-1 ${period === "month" ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground"}`}
            >
              Tháng
            </button>
          </div>
        </div>
        <CardDescription>Top 10 theo điểm trung bình từ đánh giá người dùng.</CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="py-8 text-center text-sm text-muted-foreground">
            <Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Đang tải bảng xếp hạng…
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
            Chưa có đánh giá trong {period === "week" ? "tuần này" : "tháng này"}.
          </div>
        ) : (
          <ol className="space-y-2">
            {items.map((item, index) => (
              <li key={`${item.food_id ?? item.food_name}-${index}`} className="rounded-lg border bg-white/70 p-3">
                <div className="flex items-start gap-3">
                  <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="line-clamp-1 font-semibold">{item.food_name}</div>
                    <div className="mt-1 flex flex-wrap gap-2 text-[11px] text-muted-foreground">
                      <span>{Math.round(item.calories)} kcal</span>
                      <span>P {Math.round(item.protein_g)}g</span>
                      <span>C {Math.round(item.net_carbs_g)}g</span>
                      <span>F {Math.round(item.fat_g)}g</span>
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="flex items-center justify-end gap-1 text-sm font-bold text-amber-600">
                      <Star className="h-3.5 w-3.5 fill-amber-400" />
                      {item.avg_rating.toFixed(1)}
                    </div>
                    <div className="text-[10px] text-muted-foreground">{item.rating_count} lượt</div>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  )
}

function MacroCard({ icon, label, value, targetRange, color, soft }: {
  icon: React.ReactNode; label: string; value: number; targetRange: MacroGramRange; color: string; soft: string
}) {
  const pct = Math.min(100, (value / Math.max(1, targetRange.max)) * 100)
  const status = macroRangeStatus(value, targetRange)
  return (
    <Card>
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <span className={`grid h-9 w-9 place-items-center rounded-full ${soft}`} style={{ color }}>{icon}</span>
            <span className="font-semibold">{label}</span>
          </div>
          <MoreVertical className="h-4 w-4 text-muted-foreground" />
        </div>
        <div className="mt-5 text-3xl font-bold">
          {value.toFixed(0)}<span className="ml-1 text-base font-medium">g</span>
        </div>
        <div className="mt-2 text-sm text-muted-foreground">
          Khuyến nghị: {targetRange.min.toFixed(0)}-{targetRange.max.toFixed(0)} g
        </div>
        <SourceBadge kind="standard" className="mt-2" />
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-secondary">
          <div className="h-full rounded-full" style={{ width: `${pct}%`, background: color }} />
        </div>
        <div className="mt-2 flex items-center justify-between gap-2 text-sm">
          <span className={`rounded px-1.5 py-0.5 text-xs font-semibold ${status.badge}`}>{status.label}</span>
          <span className="font-semibold" style={{ color }}>{Math.round(pct)}%</span>
        </div>
      </CardContent>
    </Card>
  )
}

function MealGlyph({ meal }: { meal: string }) {
  const icon = meal === "breakfast" ? Sun : meal === "dinner" ? Moon : meal === "snack" ? Apple : Sparkles
  const Icon = icon
  const cls = meal === "breakfast" ? "text-emerald-600" : meal === "dinner" ? "text-indigo-500" : meal === "snack" ? "text-emerald-500" : "text-amber-500"
  return <Icon className={`h-5 w-5 ${cls}`} />
}

function ProfileTargetRequiredCard() {
  return (
    <Card className="border-amber-200 bg-amber-50/55">
      <CardContent className="flex flex-col gap-4 p-6 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="text-lg font-bold text-amber-950">Chưa đủ dữ liệu hồ sơ</div>
          <p className="mt-1 max-w-2xl text-sm text-amber-900/80">
            Ứng dụng chưa tính TDEE hoặc mục tiêu cá nhân khi thiếu hồ sơ người trưởng thành hợp lệ. Dữ liệu bữa ăn vẫn được ghi lại, nhưng các so sánh mục tiêu và macro cá nhân sẽ tạm ẩn.
          </p>
        </div>
        <Button asChild className="shrink-0">
          <Link href="/profile">Hoàn thiện hồ sơ</Link>
        </Button>
      </CardContent>
    </Card>
  )
}

// ============================================================================
// WEEK view — 7 days bar + macros aggregate
// ============================================================================
function WeekView({ data, highlights, token, onChange }: { data: TimeRangeDashboard; highlights: HighlightsOut | null; token: string; onChange: () => void }) {
  const chart = data.daily.map((d) => ({
    date: new Date(d.date).toLocaleDateString("vi-VN", { weekday: "short", day: "numeric" }),
    "Đã ăn": Math.round(d.calories),
  }))
  const totalProtein = data.daily.reduce((s, d) => s + d.protein_g, 0)
  const totalFat = data.daily.reduce((s, d) => s + d.fat_g, 0)
  const totalCarbs = data.daily.reduce((s, d) => s + d.net_carbs_g, 0)
  if (data.target_cal == null) {
    return <TargetlessPeriodView data={data} highlights={highlights} title="Calo từng ngày trong tuần" />
  }
  const targetCal = data.target_cal
  const targetWeek = targetCal * 7
  const macroRanges = adultMacroGramRanges(targetCal)
  const weekMacroRanges = {
    protein: scaleMacroRange(macroRanges.protein, 7),
    carbs: scaleMacroRange(macroRanges.carbs, 7),
    fat: scaleMacroRange(macroRanges.fat, 7),
  }

  return (
    <>
      <div className="grid gap-3 md:grid-cols-4">
        <KPI icon={<Flame className="h-5 w-5" />} label="Streak" value={`${highlights?.streak_days ?? 0} ngày`} hint="liên tiếp" highlight />
        <KPI icon={<Flame />} label="Calo tuần" value={data.total_calories.toFixed(0)} hint={`Mục tiêu ${targetWeek.toFixed(0)}`} />
        <KPI icon={<TrendingUp />} label="TB/ngày" value={data.avg_daily_calories.toFixed(0)} hint="kcal" />
        <KPI icon={<Award />} label="Ngày gần mục tiêu" value={`${Math.round(data.daily.filter(d => d.calories > 0 && Math.abs(d.calories - targetCal) / targetCal < 0.15).length / Math.max(1, data.days_logged) * 100)}%`} />
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Calo từng ngày trong tuần</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-2 flex flex-wrap gap-3 text-xs">
            <Legend2 color="hsl(var(--primary))" label="Đã ăn" />
            <Legend2 color="hsl(0 70% 55%)" label="Mục tiêu (line đỏ)" dashed />
          </div>
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={chart} margin={{ top: 10, right: 20, bottom: 5, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} label={{ value: "kcal", position: "insideLeft", offset: 10, fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number) => [`${v.toFixed(0)} kcal`, "Đã ăn"]} />
                <ReferenceLine y={targetCal} stroke="hsl(0 70% 55%)" strokeWidth={2} strokeDasharray="6 4"
                  label={{ value: `${targetCal.toFixed(0)}`, position: "right", fontSize: 10, fill: "hsl(0 70% 55%)" }} />
                <Bar dataKey="Đã ăn" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} maxBarSize={50} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Macros tổng tuần</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-3">
          <MacroTotal icon={<Drumstick />} label="Protein" value={totalProtein} targetRange={weekMacroRanges.protein} color="hsl(212 80% 45%)" />
          <MacroTotal icon={<Wheat />} label="Carbs" value={totalCarbs} targetRange={weekMacroRanges.carbs} color="hsl(35 90% 50%)" />
          <MacroTotal icon={<Cookie />} label="Fat" value={totalFat} targetRange={weekMacroRanges.fat} color="hsl(0 70% 55%)" />
        </CardContent>
      </Card>
    </>
  )
}

// ============================================================================
// MONTH view — line MA-7 + stacked area macros + adherence
// ============================================================================
function MonthView({ data, highlights }: { data: TimeRangeDashboard; highlights: HighlightsOut | null }) {
  if (data.target_cal == null) {
    return (
      <>
        <StreakHeatmapCard
          dailyData={data.daily}
          streakDays={highlights?.streak_days ?? 0}
          daysLogged={data.days_logged}
          targetCal={null}
        />
        <TargetlessPeriodView data={data} highlights={highlights} title="Calo đã ghi trong 30 ngày" />
      </>
    )
  }
  const targetCal = data.target_cal
  const chart = data.daily.map((d) => ({
    date: new Date(d.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
    "Đã ăn": Math.round(d.calories),
    "Mục tiêu": Math.round(targetCal),
  }))
  const ma7 = chart.map((d, i) => {
    const slice = chart.slice(Math.max(0, i - 6), i + 1)
    const avg = slice.reduce((sum, x) => sum + x["Đã ăn"], 0) / slice.length
    return { ...d, "Trung bình 7 ngày": Math.round(avg) }
  })
  const macros = data.daily.map((d) => ({
    date: new Date(d.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
    Protein: d.protein_g, Carbs: d.net_carbs_g, Fat: d.fat_g,
  }))
  const adherence = data.daily.filter((d) =>
    d.calories > 0 && Math.abs(d.calories - targetCal) / targetCal < 0.15
  ).length
  const adherencePct = data.days_logged > 0 ? Math.round((adherence / data.days_logged) * 100) : 0

  return (
    <>
      <StreakHeatmapCard
        dailyData={data.daily}
        streakDays={highlights?.streak_days ?? 0}
        daysLogged={data.days_logged}
        targetCal={targetCal}
      />

      <div className="grid gap-3 md:grid-cols-4">
        <KPI icon={<Flame className="h-5 w-5" />} label="Streak" value={`${highlights?.streak_days ?? 0} ngày`} hint="liên tiếp" highlight />
        <KPI icon={<Flame />} label="TB kcal/ngày" value={data.avg_daily_calories.toFixed(0)} />
        <KPI icon={<TrendingUp />} label="Tổng kcal" value={data.total_calories.toLocaleString("en-US", { maximumFractionDigits: 0 })} />
        <KPI icon={<Award />} label="Ngày gần mục tiêu" value={`${adherencePct}%`} hint={`${adherence} ngày theo ngưỡng app`} />
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Calo + Trung bình 7 ngày</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-72">
            <ResponsiveContainer>
              <LineChart data={ma7} margin={{ top: 10, right: 20, bottom: 5, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={2} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number) => `${v.toFixed(0)} kcal`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="Đã ăn" stroke="hsl(var(--primary))" strokeWidth={2} dot={{ r: 2 }} />
                <Line type="monotone" dataKey="Trung bình 7 ngày" stroke="hsl(var(--accent))" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="Mục tiêu" stroke="hsl(0 70% 55%)" strokeWidth={1.5} strokeDasharray="5 5" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Macros 30 ngày (gam/ngày)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-56">
            <ResponsiveContainer>
              <AreaChart data={macros}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={2} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number) => `${v.toFixed(1)}g`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" dataKey="Protein" stackId="1" stroke="hsl(212 80% 45%)" fill="hsl(212 80% 45% / 0.6)" />
                <Area type="monotone" dataKey="Carbs"   stackId="1" stroke="hsl(35 90% 50%)"  fill="hsl(35 90% 50% / 0.6)" />
                <Area type="monotone" dataKey="Fat"     stackId="1" stroke="hsl(0 70% 55%)"   fill="hsl(0 70% 55% / 0.6)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
    </>
  )
}

function TargetlessPeriodView({ data, highlights, title }: {
  data: TimeRangeDashboard
  highlights: HighlightsOut | null
  title: string
}) {
  const chart = data.daily.map((day) => ({
    date: new Date(day.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
    "Đã ghi": Math.round(day.calories),
    Bữa: day.log_count,
  }))

  return (
    <div className="space-y-5">
      <ProfileTargetRequiredCard />
      <div className="grid gap-3 md:grid-cols-3">
        <KPI icon={<Flame className="h-5 w-5" />} label="Streak" value={`${highlights?.streak_days ?? 0} ngày`} hint="ngày đã ghi liên tiếp" highlight />
        <KPI icon={<TrendingUp />} label="Calo đã ghi" value={data.total_calories.toFixed(0)} hint="kcal trong kỳ" />
        <KPI icon={<Calendar />} label="Ngày có dữ liệu" value={`${data.days_logged}`} hint="không so mục tiêu khi thiếu hồ sơ" />
      </div>
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={chart} margin={{ top: 10, right: 20, bottom: 5, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="Đã ghi" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} maxBarSize={48} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// ============================================================================
// YEAR view — 12 monthly bars + summary + protein/fat/carbs trend
// ============================================================================
function YearView({ data }: { data: TimeRangeDashboard }) {
  // data.daily here is already aggregated to 12 months by backend
  const chart = data.daily.map((d) => {
    const m = new Date(d.date).getMonth()
    return {
      month: MONTHS_VI[m],
      Calo: Math.round(d.calories),
      Bữa: d.log_count,
    }
  })
  const macrosYear = data.daily.map((d) => {
    const m = new Date(d.date).getMonth()
    return {
      month: MONTHS_VI[m],
      Protein: d.protein_g, Carbs: d.net_carbs_g, Fat: d.fat_g,
    }
  })
  const totalLogs = data.daily.reduce((s, d) => s + d.log_count, 0)
  const monthsActive = data.daily.filter((d) => d.log_count > 0).length

  return (
    <>
      <div className="grid gap-3 md:grid-cols-4">
        <KPI icon={<Calendar />} label="Tháng có log" value={`${monthsActive}/12`} />
        <KPI icon={<Flame />} label="Tổng calo năm" value={data.total_calories.toLocaleString("en-US", { maximumFractionDigits: 0 })} hint="kcal" />
        <KPI icon={<TrendingUp />} label="Tổng số bữa" value={totalLogs.toLocaleString()} />
        <KPI icon={<Award />} label="TB calo/tháng" value={(data.total_calories / Math.max(1, monthsActive)).toFixed(0)} />
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Calo theo tháng</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={chart} margin={{ top: 10, right: 20, bottom: 5, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} label={{ value: "kcal", position: "insideLeft", offset: 10, fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number, n: string) => [n === "Calo" ? `${v.toFixed(0)} kcal` : `${v} bữa`, n]} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Calo" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Số bữa logged theo tháng</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="Bữa" fill="hsl(var(--accent))" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">Macros tổng theo tháng (gam)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-56">
            <ResponsiveContainer>
              <AreaChart data={macrosYear}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number) => `${v.toFixed(0)}g`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" dataKey="Protein" stackId="1" stroke="hsl(212 80% 45%)" fill="hsl(212 80% 45% / 0.6)" />
                <Area type="monotone" dataKey="Carbs"   stackId="1" stroke="hsl(35 90% 50%)"  fill="hsl(35 90% 50% / 0.6)" />
                <Area type="monotone" dataKey="Fat"     stackId="1" stroke="hsl(0 70% 55%)"   fill="hsl(0 70% 55% / 0.6)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
    </>
  )
}

// ============================================================================
// Shared sub-components
// ============================================================================
function CalorieCard({ token, consumed, target, percent, over, remaining, logCount, onTargetChanged }: {
  token: string; consumed: number; target: number; percent: number; over: boolean
  remaining: number; logCount: number; onTargetChanged: () => void
}) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(target)
  const [saving, setSaving] = useState(false)

  useEffect(() => { setValue(target) }, [target])

  async function save() {
    const today = new Date().toISOString().slice(0, 10)
    setSaving(true)
    try {
      await dailyGoals.upsert(token, today, value)
      setEditing(false); await onTargetChanged()
    } finally { setSaving(false) }
  }

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center justify-between text-lg">
          <span>Mục tiêu hôm nay</span>
          {!editing && (
            <button onClick={() => setEditing(true)} className="rounded p-1 text-muted-foreground hover:bg-secondary" title="Đổi target">
              <MoreVertical className="h-4 w-4" />
            </button>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-center pb-7">
        <div className="relative">
          <CalorieRing percent={percent} over={over} />
          <div className="absolute inset-0 grid place-items-center text-center">
            <div>
              <div className="text-4xl font-bold text-foreground">{consumed.toFixed(0)}</div>
              <div className="mt-1 text-sm text-muted-foreground">/ {target.toFixed(0)} kcal</div>
            </div>
          </div>
        </div>
        <div className="mt-3 w-full text-center">
          <div className={`text-sm font-semibold ${over ? "text-destructive" : "text-primary"}`}>
            {over ? "Đã vượt mục tiêu" : `Đã nạp ${Math.round(percent)}%`}
          </div>

          <div className="mt-8 border-t pt-7 text-sm text-muted-foreground">
            {over ? `Vượt ${Math.abs(remaining).toFixed(0)} kcal` : `Còn lại ${remaining.toFixed(0)} kcal`}
          </div>
          <div className="mt-1 text-xs text-muted-foreground">{logCount} bữa đã log</div>

          {editing && (
            <div className="mt-4 flex items-center justify-center gap-1">
              <Input type="number" min="500" max="5000" value={value}
                onChange={(e) => setValue(Number(e.target.value))} className="h-8 w-24 text-center" />
              <span className="text-sm text-muted-foreground">kcal</span>
              <Button size="icon" className="h-8 w-8" onClick={save} disabled={saving}>
                {saving ? <Loader2 className="h-3 w-3 animate-spin" /> : <Check className="h-3 w-3" />}
              </Button>
              <Button size="icon" variant="outline" className="h-8 w-8" onClick={() => { setEditing(false); setValue(target) }}>
                <X className="h-3 w-3" />
              </Button>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

function CalorieRing({ percent, over }: { percent: number; over: boolean }) {
  const size = 220, stroke = 14, r = (size - stroke) / 2
  const circ = 2 * Math.PI * r
  const offset = circ - (Math.min(percent, 100) / 100) * circ
  const ringColor = over ? "hsl(var(--destructive))" : "hsl(var(--primary))"
  return (
    <svg width={size} height={size} className="-rotate-90">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="hsl(160 12% 92%)" strokeWidth={stroke} />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={ringColor} strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={circ} strokeDashoffset={offset} style={{ transition: "stroke-dashoffset 0.6s ease-out" }} />
    </svg>
  )
}

function MacroBar({ icon, label, value, target, color }:
  { icon: React.ReactNode; label: string; value: number; target: number; color: string }) {
  const pct = Math.min(100, (value / target) * 100)
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-sm">
        <div className="flex items-center gap-1.5 text-muted-foreground"><span style={{ color }}>{icon}</span> {label}</div>
        <div><span className="font-bold">{value.toFixed(1)}</span><span className="text-muted-foreground"> / {target.toFixed(0)}g</span></div>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-secondary">
        <div className="h-full rounded-full transition-all duration-500" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  )
}

function MacroTotal({ icon, label, value, targetRange, color }:
  { icon: React.ReactNode; label: string; value: number; targetRange: MacroGramRange; color: string }) {
  const pct = Math.min(100, (value / Math.max(1, targetRange.max)) * 100)
  return (
    <div className="rounded-md border p-3">
      <div className="flex items-center justify-between text-sm">
        <div className="flex items-center gap-1.5 font-semibold" style={{ color }}>{icon} {label}</div>
        <div className="text-right text-xs text-muted-foreground">{targetRange.min.toFixed(0)}-{targetRange.max.toFixed(0)}g khuyến nghị</div>
      </div>
      <div className="mt-2 text-2xl font-bold" style={{ color }}>{value.toFixed(0)}<span className="text-sm">g</span></div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-secondary">
        <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  )
}

function scaleMacroRange(targetRange: MacroGramRange, factor: number): MacroGramRange {
  return {
    min: targetRange.min * factor,
    max: targetRange.max * factor,
  }
}

function HighlightCard({ icon, title, description, kind }:
  { icon: string; title: string; description: string; kind: string }) {
  const styles: Record<string, string> = {
    achievement: "bg-accent/10 border-accent/30",
    warning: "bg-destructive/5 border-destructive/30",
    info: "bg-secondary border-border",
  }
  return (
    <div className={`rounded-lg border p-4 ${styles[kind]}`}>
      <div className="flex items-start gap-3">
        <span className="text-2xl leading-none">{icon}</span>
        <div className="flex-1">
          <div className="font-semibold">{title}</div>
          <div className="mt-0.5 text-xs text-muted-foreground">{description}</div>
        </div>
      </div>
    </div>
  )
}

function KPI({ icon, label, value, hint, highlight }: { icon: React.ReactNode; label: string; value: string; hint?: string; highlight?: boolean }) {
  return (
    <Card className={highlight ? "border-primary/40 bg-primary/5" : ""}>
      <CardContent className="pt-6">
        <div className="flex items-center justify-between">
          <span className={`text-xs uppercase tracking-wider ${highlight ? "text-primary font-semibold" : "text-muted-foreground"}`}>{label}</span>
          <span className={highlight ? "text-primary" : "text-primary"}>{icon}</span>
        </div>
        <div className={`mt-2 text-2xl font-bold ${highlight ? "text-primary" : ""}`}>{value}</div>
        {hint && <div className="mt-1 text-xs text-muted-foreground">{hint}</div>}
      </CardContent>
    </Card>
  )
}

// ============================================================================
// STREAK HEATMAP — GitHub-style 5-week activity grid
// ============================================================================
function heatLevel(cal: number, targetCal: number | null): number {
  if (cal <= 0) return 0
  if (targetCal == null) return 4
  const pct = cal / Math.max(1, targetCal)
  if (pct < 0.25) return 1
  if (pct < 0.50) return 2
  if (pct < 0.75) return 3
  return 4
}

const HEAT_CLASSES = [
  "bg-muted/60",       // 0 — chưa log
  "bg-primary/20",     // 1 — < 25 % target
  "bg-primary/40",     // 2 — 25–50 %
  "bg-primary/65",     // 3 — 50–75 %
  "bg-primary",        // 4 — ≥ 75 %
]
const DAY_VI = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

function StreakHeatmapCard({
  dailyData,
  streakDays,
  daysLogged,
  targetCal,
}: {
  dailyData: DayBreakdown[]
  streakDays: number
  daysLogged: number
  targetCal: number | null
}) {
  const calMap = new Map<string, number>()
  const logMap = new Map<string, number>()
  for (const d of dailyData) {
    const k = d.date.slice(0, 10)
    calMap.set(k, d.calories)
    logMap.set(k, d.log_count)
  }

  // Build 13 weeks (91 cells) aligned to Mon–Sun, ending at end of current week
  const WEEKS = 13
  const TOTAL_CELLS = WEEKS * 7
  const today = new Date(); today.setHours(0, 0, 0, 0)
  const daysFromMon = (today.getDay() + 6) % 7  // Mon=0 … Sun=6
  // Monday of WEEKS weeks ago
  const start = new Date(today)
  start.setDate(start.getDate() - daysFromMon - (WEEKS - 1) * 7)

  type Cell = { dateStr: string; cal: number; level: number; isFuture: boolean; isToday: boolean }
  const cells: Cell[] = []
  for (let i = 0; i < TOTAL_CELLS; i++) {
    const d = new Date(start); d.setDate(d.getDate() + i)
    const dateStr = d.toISOString().slice(0, 10)
    const isFuture = d > today
    const cal = isFuture ? 0 : (calMap.get(dateStr) ?? 0)
    cells.push({ dateStr, cal, level: isFuture ? 0 : heatLevel(cal, targetCal), isFuture, isToday: d.getTime() === today.getTime() })
  }

  // Group into WEEKS columns
  const weeks: Cell[][] = []
  for (let i = 0; i < TOTAL_CELLS; i += 7) weeks.push(cells.slice(i, i + 7))

  // Column labels: show "dd/mm" only every 3 weeks to avoid clutter
  const weekLabels = weeks.map((w, wi) => {
    if (wi % 3 !== 0) return ""
    return new Date(w[0].dateStr).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })
  })

  const totalMeals = dailyData.reduce((s, d) => s + d.log_count, 0)
  const longestStreak = (() => {
    let best = 0, cur = 0
    const sorted = [...dailyData].sort((a, b) => a.date.localeCompare(b.date))
    for (const d of sorted) { cur = d.calories > 0 ? cur + 1 : 0; best = Math.max(best, cur) }
    return best
  })()
  const activeDays = dailyData.filter((d) => d.log_count > 0).length
  const averageMeals = activeDays ? totalMeals / activeDays : 0

  return (
    <Card className="h-full overflow-hidden border-primary/20 bg-[linear-gradient(110deg,hsl(var(--card)),hsl(var(--primary)/0.06))]">
      <CardContent className="flex h-full flex-col justify-between gap-3 p-5">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
              <Flame className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-baseline gap-1 leading-none">
                <span className="text-3xl font-bold text-primary">{streakDays}</span>
                <span className="text-sm text-muted-foreground">ngày</span>
              </div>
              <div className="mt-1 text-xs font-medium text-muted-foreground">Streak hiện tại</div>
            </div>
          </div>
          <SourceBadge kind="manual" />
        </div>

        <div className="rounded-lg border bg-white/75 px-3 py-2 shadow-sm">
          <div className="overflow-x-auto">
            <div className="flex items-start gap-[3px]" style={{ width: "max-content" }}>
              {/* Day-of-week labels */}
              <div className="flex flex-col gap-[3px] pt-[18px] mr-0.5">
                {DAY_VI.map((d, i) => (
                  <div key={d} className="h-[11px] w-[14px] text-[8px] leading-[11px] text-muted-foreground text-right">
                    {i % 2 === 0 ? d : ""}
                  </div>
                ))}
              </div>

              {/* Week columns */}
              {weeks.map((week, wi) => (
                <div key={wi} className="flex flex-col gap-[3px]">
                  <div className="h-[14px] text-[8px] leading-[14px] text-muted-foreground whitespace-nowrap">
                    {weekLabels[wi]}
                  </div>
                  {week.map((cell, di) => (
                    <div
                      key={di}
                      title={cell.isFuture ? "" : `${cell.dateStr}: ${cell.cal > 0 ? Math.round(cell.cal) + " kcal" : "Chưa log"}`}
                      className={[
                        "h-[12px] w-[12px] rounded-[2px] transition-colors",
                        cell.isFuture ? "opacity-0 pointer-events-none" : HEAT_CLASSES[cell.level],
                        cell.isToday ? "ring-1 ring-primary ring-offset-[1px] ring-offset-background" : "",
                      ].join(" ")}
                    />
                  ))}
                </div>
              ))}
            </div>

            <div className="mt-2 flex items-center gap-[3px] pl-[18px] text-[10px] text-muted-foreground">
              <span className="mr-0.5">{targetCal == null ? "Chưa log" : "Ít"}</span>
              {HEAT_CLASSES.map((cls, i) => (
                <div key={i} className={`h-[9px] w-[9px] rounded-[1px] ${cls}`} />
              ))}
              <span className="ml-0.5">{targetCal == null ? "Đã log" : "Nhiều"}</span>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2 text-xs">
          <div>
            <div className="font-bold text-foreground">{longestStreak} ngày</div>
            <div className="text-muted-foreground">Dài nhất</div>
          </div>
          <div>
            <div className="font-bold text-foreground">{daysLogged}/30</div>
            <div className="text-muted-foreground">Ngày log</div>
          </div>
          <div>
            <div className="font-bold text-foreground">{averageMeals.toFixed(1)}</div>
            <div className="text-muted-foreground">Bữa/ngày</div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

function HeroStat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="rounded-lg border bg-white/70 p-3">
      <div className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{label}</div>
      <div className="mt-1 text-2xl font-bold text-primary">{value}</div>
      <div className="mt-1 text-xs text-muted-foreground">{note}</div>
    </div>
  )
}

function Legend2({ color, label, dashed }: { color: string; label: string; dashed?: boolean }) {
  return (
    <span className="flex items-center gap-1.5 text-muted-foreground">
      <span className="inline-block h-2 w-4 rounded-sm"
        style={{ background: dashed ? `repeating-linear-gradient(90deg, ${color} 0 4px, transparent 4px 8px)` : color }} />
      {label}
    </span>
  )
}

// ============================================================================
function WeightWidget({ token, weightLogs, onChange, period }:
  { token: string; weightLogs: WeightLogOut[]; onChange: () => void; period: Period }) {
  const [open, setOpen] = useState(false)
  const days = period === "today" ? 7 : period === "week" ? 7 : period === "month" ? 30 : 365
  const cutoff = new Date(); cutoff.setDate(cutoff.getDate() - days)
  const sortedLogs = [...weightLogs].sort((a, b) => new Date(a.logged_at).getTime() - new Date(b.logged_at).getTime())
  const filtered = sortedLogs.filter((w) => new Date(w.logged_at) >= cutoff)
  const chart = filtered.map((w) => ({
    date: new Date(w.logged_at).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
    "Cân nặng": w.weight_kg,
  }))
  const latest = sortedLogs[sortedLogs.length - 1]
  const firstInPeriod = filtered[0]
  const lastInPeriod = filtered[filtered.length - 1]
  const periodChange = firstInPeriod && lastInPeriod ? lastInPeriod.weight_kg - firstInPeriod.weight_kg : null
  const periodSpanDays = firstInPeriod && lastInPeriod
    ? Math.max(1, (new Date(lastInPeriod.logged_at).getTime() - new Date(firstInPeriod.logged_at).getTime()) / 86400000)
    : null
  const weeklyRate = periodChange != null && periodSpanDays ? periodChange / (periodSpanDays / 7) : null
  const tenDayCutoff = new Date(); tenDayCutoff.setDate(tenDayCutoff.getDate() - 10)
  const recentLogs = sortedLogs.filter((w) => new Date(w.logged_at) >= tenDayCutoff)
  const tenDayLow = recentLogs.length ? Math.min(...recentLogs.map((w) => w.weight_kg)) : latest?.weight_kg
  const trendDirection = periodChange != null && periodChange > 0 ? "up" : "down"
  const nextMilestone = latest ? getNextWeightMilestone(latest.weight_kg, trendDirection) : null
  const milestoneGap = latest && nextMilestone != null ? Math.abs(latest.weight_kg - nextMilestone) : null

  return (
    <Card>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
            <Scale className="h-4 w-4 text-accent" /> Cân nặng ({periodLabel(period)})
          </CardTitle>
          <AddWeightDialog token={token} open={open} setOpen={setOpen} onSaved={onChange} />
        </div>
      </CardHeader>
      <CardContent>
        {latest && (
          <div className="mb-2 flex items-center justify-between">
            <div>
              <div className="text-2xl font-bold text-primary">{latest.weight_kg.toFixed(1)} kg</div>
              <div className="text-xs text-muted-foreground">Cập nhật {new Date(latest.logged_at).toLocaleDateString("vi-VN")}</div>
            </div>
            {filtered.length > 1 && (
              <div className="text-right text-sm">
                <span className={periodChange != null && periodChange < 0 ? "text-primary" : "text-amber-700"}>
                  {formatSignedKg(periodChange ?? 0)}
                </span>
                <div className="text-xs text-muted-foreground">trong {days} ngày</div>
              </div>
            )}
          </div>
        )}

        {latest && (
          <div className="mb-4 overflow-hidden rounded-md border bg-background shadow-sm">
            <div className="flex items-center justify-between border-b px-4 py-3">
              <div className="text-sm font-bold uppercase tracking-normal text-muted-foreground">Cân nặng</div>
              <div className="text-xs text-muted-foreground">{periodLabel(period)}</div>
            </div>
            <div className="grid sm:grid-cols-2">
              <WeightMetric
                icon={<Sparkles className="h-5 w-5 text-accent" />}
                value={`${tenDayLow?.toFixed(1) ?? latest.weight_kg.toFixed(1)} kg`}
                label="10 ngày thấp nhất"
              />
              <WeightMetric
                icon={<ArrowDown className={`h-5 w-5 ${periodChange != null && periodChange <= 0 ? "text-primary" : "rotate-180 text-amber-700"}`} />}
                value={periodChange == null ? "—" : formatSignedKg(periodChange)}
                label={`Từ ${firstInPeriod ? new Date(firstInPeriod.logged_at).toLocaleDateString("vi-VN") : "log đầu"}`}
              />
              <WeightMetric
                icon={<TrendingDown className={`h-5 w-5 ${weeklyRate != null && weeklyRate <= 0 ? "text-primary" : "rotate-180 text-amber-700"}`} />}
                value={weeklyRate == null ? "—" : `${formatSignedKg(weeklyRate)}/tuần`}
                label="Tốc độ thay đổi"
              />
              <WeightMetric
                icon={<Flag className="h-5 w-5 text-primary" />}
                value={nextMilestone == null ? "—" : `${nextMilestone.toFixed(0)} kg`}
                label={milestoneGap == null ? "Mốc kế tiếp" : `Còn ${milestoneGap.toFixed(1)} kg`}
              />
            </div>
          </div>
        )}

        {chart.length > 1 ? (
          <div className="h-40">
            <ResponsiveContainer>
              <LineChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={Math.floor(chart.length / 8)} />
                <YAxis tick={{ fontSize: 10 }} domain={["dataMin - 1", "dataMax + 1"]} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} formatter={(v: number) => `${v.toFixed(1)} kg`} />
                <Line type="monotone" dataKey="Cân nặng" stroke="hsl(var(--primary))" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="grid h-32 place-items-center text-center text-sm text-muted-foreground">
            <div><Scale className="mx-auto h-6 w-6 opacity-50" /><p className="mt-2">Cần ≥ 2 lần log để thấy biểu đồ.</p></div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function WeightMetric({ icon, value, label }: { icon: ReactNode; value: string; label: string }) {
  return (
    <div className="flex items-center gap-3 border-b px-4 py-4 odd:sm:border-r last:border-b-0 sm:[&:nth-last-child(-n+2)]:border-b-0">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-secondary">
        {icon}
      </div>
      <div className="min-w-0">
        <div className="truncate text-xl font-bold text-foreground">{value}</div>
        <div className="truncate text-sm text-muted-foreground">{label}</div>
      </div>
    </div>
  )
}

function formatSignedKg(value: number): string {
  return `${value > 0 ? "+" : ""}${value.toFixed(1)} kg`
}

function getNextWeightMilestone(weight: number, direction: "up" | "down"): number {
  if (direction === "up") {
    const next = Math.ceil(weight / 5) * 5
    return next === weight ? next + 5 : next
  }
  const next = Math.floor(weight / 5) * 5
  return next === weight ? next - 5 : next
}

function AddWeightDialog({ token, open, setOpen, onSaved }:
  { token: string; open: boolean; setOpen: (v: boolean) => void; onSaved: () => void }) {
  const [weight, setWeight] = useState<number>(55)
  const [date, setDate] = useState<string>(new Date().toISOString().slice(0, 16))
  const [saving, setSaving] = useState(false)

  async function save() {
    setSaving(true)
    try {
      await weights.add(token, weight, new Date(date).toISOString())
      setOpen(false); await onSaved()
    } finally { setSaving(false) }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button size="sm"><Plus className="h-4 w-4" /></Button></DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Scale className="h-5 w-5 text-primary" /> Thêm cân nặng</DialogTitle>
          <DialogDescription>Ghi lại số cân để theo dõi xu hướng.</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div><Label>Cân nặng (kg)</Label>
            <Input type="number" step="0.1" min="20" max="300" value={weight} onChange={(e) => setWeight(Number(e.target.value))} /></div>
          <div><Label>Thời gian</Label>
            <Input type="datetime-local" value={date} onChange={(e) => setDate(e.target.value)} /></div>
          <Button onClick={save} disabled={saving} className="w-full">
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />} Lưu
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
