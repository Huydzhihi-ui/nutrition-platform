"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { FileDown, Loader2, Printer } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/lib/auth-store"
import { adultMacroGramRanges, type MacroGramRange } from "@/lib/nutrition-standards"
import { SourceBadge } from "@/components/source-badge"
import {
  dashboard,
  foods,
  users,
  weights,
  type ProfileOut,
  type TimeRangeDashboard,
  type TopRatedFoodOut,
  type UserOut,
  type WeightLogOut,
} from "@/lib/api"

type ReportPeriod = "week" | "month"

type ReportBundle = {
  data: TimeRangeDashboard
  user: UserOut
  profile: ProfileOut | null
  weightLogs: WeightLogOut[]
  topRated: TopRatedFoodOut[]
}

export default function NutritionReportPage() {
  const token = useAuth((state) => state.accessToken)!
  const autoPrintRef = useRef(false)
  const [period, setPeriod] = useState<ReportPeriod>("month")
  const [exportRequested, setExportRequested] = useState(false)
  const [bundle, setBundle] = useState<ReportBundle | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    setPeriod(params.get("period") === "week" ? "week" : "month")
    setExportRequested(params.get("export") === "1")
  }, [])

  useEffect(() => {
    let cancelled = false
    setBundle(null)
    setError(null)
    Promise.all([
      dashboard.range(token, period),
      users.me(token),
      users.getProfile(token),
      weights.list(token),
      foods.topRated(token, period, 10),
    ]).then(([data, user, profile, weightLogs, topRated]) => {
      if (!cancelled) setBundle({ data, user, profile, weightLogs, topRated })
    }).catch((err) => {
      if (!cancelled) setError(err instanceof Error ? err.message : "Không tải được báo cáo.")
    })
    return () => { cancelled = true }
  }, [period, token])

  useEffect(() => {
    if (!bundle || !exportRequested || autoPrintRef.current) return
    autoPrintRef.current = true
    const handle = window.setTimeout(() => window.print(), 450)
    return () => window.clearTimeout(handle)
  }, [bundle, exportRequested])

  if (error) {
    return (
      <div className="mx-auto max-w-2xl rounded-lg border bg-white p-6">
        <h1 className="text-xl font-bold text-destructive">Không tạo được báo cáo</h1>
        <p className="mt-2 text-sm text-muted-foreground">{error}</p>
      </div>
    )
  }

  if (!bundle) {
    return (
      <div className="grid min-h-[420px] place-items-center text-muted-foreground">
        <div><Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Đang dựng báo cáo...</div>
      </div>
    )
  }

  return <NutritionReport bundle={bundle} period={period} onPeriodChange={setPeriod} />
}

function NutritionReport({ bundle, period, onPeriodChange }: {
  bundle: ReportBundle
  period: ReportPeriod
  onPeriodChange: (period: ReportPeriod) => void
}) {
  const { data, user, profile, topRated } = bundle
  const daily = data.daily
  const averages = useMemo(() => ({
    protein: average(daily.map((day) => day.protein_g)),
    carbs: average(daily.map((day) => day.net_carbs_g)),
    fat: average(daily.map((day) => day.fat_g)),
  }), [daily])
  const hasTarget = data.target_cal != null
  const targetCal = data.target_cal
  const adherence = hasTarget ? Math.round(
    daily.filter((day) => day.calories > 0 && Math.abs(day.calories - targetCal!) / targetCal! <= 0.15).length
    / Math.max(1, daily.length) * 100,
  ) : null
  const periodWeights = bundle.weightLogs.filter((item) => {
    const time = new Date(item.logged_at).getTime()
    return time >= startOfDay(data.start_date) && time <= endOfDay(data.end_date)
  })
  const weightChange = periodWeights.length > 1
    ? periodWeights[periodWeights.length - 1].weight_kg - periodWeights[0].weight_kg
    : null
  const macroRanges = targetCal != null ? adultMacroGramRanges(targetCal) : null

  return (
    <div className="space-y-4">
      <div className="report-screen-only flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-white p-3">
        <div className="flex rounded-md border bg-secondary/35 p-1 text-sm">
          <button className={`rounded px-3 py-1.5 ${period === "week" ? "bg-primary text-primary-foreground" : ""}`}
            onClick={() => onPeriodChange("week")}>
            7 ngày
          </button>
          <button className={`rounded px-3 py-1.5 ${period === "month" ? "bg-primary text-primary-foreground" : ""}`}
            onClick={() => onPeriodChange("month")}>
            30 ngày
          </button>
        </div>
        <Button onClick={() => window.print()}>
          <Printer className="h-4 w-4" /> In / lưu PDF
        </Button>
      </div>

      <article className="report-sheet mx-auto max-w-[920px] space-y-5 rounded-lg border bg-white p-6 shadow-sm">
        <header className="report-avoid-break flex flex-wrap justify-between gap-4 border-b pb-5">
          <div>
            <div className="text-xs font-bold uppercase tracking-[0.2em] text-primary">Nutrition Platform</div>
            <h1 className="mt-2 text-3xl font-bold">Báo cáo dinh dưỡng {period === "week" ? "7 ngày" : "30 ngày"}</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              {formatDate(data.start_date)} - {formatDate(data.end_date)}
            </p>
          </div>
          <div className="rounded-lg bg-secondary/40 p-4 text-sm">
            <div className="font-semibold">{user.full_name || user.email}</div>
            <div className="text-muted-foreground">{user.email}</div>
            <div className="mt-2 text-xs text-muted-foreground">Xuất lúc {new Date().toLocaleString("vi-VN")}</div>
          </div>
        </header>

        <section className="report-avoid-break grid gap-3 md:grid-cols-4">
          <ReportMetric label="Tổng calo" value={`${Math.round(data.total_calories).toLocaleString("vi-VN")} kcal`} />
          <ReportMetric label="TB calo/ngày" value={`${Math.round(data.avg_daily_calories).toLocaleString("vi-VN")} kcal`} />
          <ReportMetric label="Ngày gần mục tiêu" value={adherence == null ? "—" : `${adherence}%`} />
          <ReportMetric label="Mục tiêu ngày" value={targetCal != null ? `${Math.round(targetCal)} kcal` : "Chưa đủ dữ liệu"} />
        </section>
        {!hasTarget && (
          <section className="report-avoid-break rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
            <div className="font-bold">Chưa đủ dữ liệu hồ sơ</div>
            <div className="mt-1">Báo cáo không tính TDEE, mục tiêu cá nhân, so sánh mục tiêu hoặc khoảng macro theo mục tiêu khi hồ sơ chưa đủ điều kiện.</div>
          </section>
        )}

        <section className="report-avoid-break grid gap-4 md:grid-cols-[1.35fr_1fr]">
          <ReportPanel title="Calo theo ngày">
            <div className="space-y-2">
              {daily.map((day) => (
                <div key={day.date} className="grid grid-cols-[70px_1fr_86px] items-center gap-2 text-xs">
                  <span className="text-muted-foreground">{shortDate(day.date)}</span>
                  <span className="h-2 overflow-hidden rounded-full bg-secondary">
                    <span className={`block h-full rounded-full ${targetCal != null && day.calories > targetCal * 1.15 ? "bg-red-500" : "bg-primary"}`}
                      style={{ width: `${Math.min(100, day.calories / Math.max(targetCal ?? Math.max(...daily.map((item) => item.calories), 1), 1) * 100)}%` }} />
                  </span>
                  <span className="text-right font-semibold">{Math.round(day.calories)} kcal</span>
                </div>
              ))}
            </div>
          </ReportPanel>
          <ReportPanel title="Macro trung bình">
            <div className="space-y-4">
              {macroRanges ? (
                <>
                  <MacroAverage label="Protein" value={averages.protein} targetRange={macroRanges.protein} />
                  <MacroAverage label="Carbs" value={averages.carbs} targetRange={macroRanges.carbs} />
                  <MacroAverage label="Fat" value={averages.fat} targetRange={macroRanges.fat} />
                </>
              ) : (
                <div className="rounded-md border border-dashed p-3 text-sm text-muted-foreground">Chưa đối chiếu macro vì thiếu mục tiêu năng lượng hợp lệ.</div>
              )}
              <div className="rounded-md bg-secondary/35 p-3 text-xs text-muted-foreground">
                Macro tính từ dữ liệu nhật ký. Khoảng đối chiếu dùng khuyến nghị người trưởng thành của Bộ Y tế/Viện Dinh dưỡng 2016.
                <div className="mt-2"><SourceBadge kind="standard" /></div>
              </div>
            </div>
          </ReportPanel>
        </section>

        <section className="report-avoid-break">
          <ReportPanel title="Chi tiết theo ngày">
            <table className="w-full text-sm">
              <thead className="bg-secondary/50 text-xs text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 text-left">Ngày</th>
                  <th className="px-3 py-2 text-right">Calo</th>
                  <th className="px-3 py-2 text-right">Protein</th>
                  <th className="px-3 py-2 text-right">Carbs</th>
                  <th className="px-3 py-2 text-right">Fat</th>
                  <th className="px-3 py-2 text-right">So với mục tiêu</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {daily.map((day) => {
                  const delta = targetCal != null ? day.calories - targetCal : null
                  return (
                    <tr key={day.date}>
                      <td className="px-3 py-2">{formatDate(day.date)}</td>
                      <td className="px-3 py-2 text-right">{Math.round(day.calories)}</td>
                      <td className="px-3 py-2 text-right">{Math.round(day.protein_g)} g</td>
                      <td className="px-3 py-2 text-right">{Math.round(day.net_carbs_g)} g</td>
                      <td className="px-3 py-2 text-right">{Math.round(day.fat_g)} g</td>
                      <td className={`px-3 py-2 text-right font-semibold ${delta != null && targetCal != null && delta > targetCal * 0.15 ? "text-red-700" : "text-primary"}`}>
                        {delta == null ? "—" : `${delta > 0 ? "+" : ""}${Math.round(delta)} kcal`}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </ReportPanel>
        </section>

        <section className="grid gap-4 md:grid-cols-2">
          <ReportPanel title="Top món được đánh giá">
            {topRated.length ? (
              <ol className="space-y-2 text-sm">
                {topRated.slice(0, 5).map((food, index) => (
                  <li key={`${food.food_id ?? food.food_name}-${index}`} className="flex items-start justify-between gap-3 border-b pb-2 last:border-b-0">
                    <div>
                      <div className="font-semibold">{index + 1}. {food.food_name}</div>
                      <div className="text-xs text-muted-foreground">
                        {Math.round(food.calories)} kcal · P {Math.round(food.protein_g)}g · C {Math.round(food.net_carbs_g)}g · F {Math.round(food.fat_g)}g
                      </div>
                    </div>
                    <div className="shrink-0 font-bold text-amber-600">{food.avg_rating.toFixed(1)}</div>
                  </li>
                ))}
              </ol>
            ) : <div className="text-sm text-muted-foreground">Chưa có đánh giá trong khoảng báo cáo.</div>}
          </ReportPanel>

          <ReportPanel title="Cân nặng và lưu ý">
            <div className="space-y-3 text-sm">
              <div className="rounded-md bg-secondary/35 p-3">
                <div className="text-xs text-muted-foreground">Cân nặng trong kỳ</div>
                <div className="mt-1 text-xl font-bold">
                  {periodWeights.length
                    ? `${periodWeights[periodWeights.length - 1].weight_kg.toFixed(1)} kg`
                    : "Chưa có log cân nặng"}
                </div>
                {weightChange != null && <div className="text-xs text-muted-foreground">Thay đổi {weightChange > 0 ? "+" : ""}{weightChange.toFixed(1)} kg</div>}
              </div>
              <div>
                <div className="font-semibold">Dị ứng đã khai báo</div>
                <div className="mt-1 text-muted-foreground">
                  {profile?.allergies?.length ? profile.allergies.join(", ") : "Không có dị ứng nào được ghi nhận."}
                </div>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Báo cáo này tổng hợp dữ liệu người dùng đã ghi trong ứng dụng. Các ước tính, gợi ý và chỉ số theo dõi
                không phải chẩn đoán, đơn điều trị hoặc tư vấn y khoa cá nhân hóa.
              </p>
            </div>
          </ReportPanel>
        </section>
      </article>
    </div>
  )
}

function ReportMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border bg-secondary/25 p-3">
      <div className="text-xs font-semibold uppercase tracking-normal text-muted-foreground">{label}</div>
      <div className="mt-2 text-xl font-bold text-primary">{value}</div>
    </div>
  )
}

function ReportPanel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border p-4">
      <h2 className="mb-3 text-base font-bold">{title}</h2>
      {children}
    </div>
  )
}

function MacroAverage({ label, value, targetRange }: { label: string; value: number; targetRange: MacroGramRange }) {
  const pct = Math.min(100, value / Math.max(1, targetRange.max) * 100)
  return (
    <div>
      <div className="flex items-center justify-between text-sm">
        <span className="font-semibold">{label}</span>
        <span>{Math.round(value)} g / {Math.round(targetRange.min)}-{Math.round(targetRange.max)} g</span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-secondary">
        <div className="h-full rounded-full bg-primary" style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function average(values: number[]) {
  return values.reduce((sum, value) => sum + value, 0) / Math.max(1, values.length)
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString("vi-VN")
}

function shortDate(value: string) {
  return new Date(value).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })
}

function startOfDay(value: string) {
  const date = new Date(value)
  date.setHours(0, 0, 0, 0)
  return date.getTime()
}

function endOfDay(value: string) {
  const date = new Date(value)
  date.setHours(23, 59, 59, 999)
  return date.getTime()
}
