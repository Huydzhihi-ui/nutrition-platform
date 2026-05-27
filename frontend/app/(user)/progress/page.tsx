"use client"
import { useEffect, useState } from "react"
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area, ResponsiveContainer,
  XAxis, YAxis, Tooltip, CartesianGrid, Legend,
} from "recharts"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { TrendingUp, Calendar, Activity, Flame, Loader2 } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { dashboard, type TimeRangeDashboard } from "@/lib/api"

export default function ProgressPage() {
  const token = useAuth((s) => s.accessToken)!
  const [data, setData] = useState<TimeRangeDashboard | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    dashboard.range(token, "month").then(setData).finally(() => setLoading(false))
  }, [token])

  if (loading || !data) return <div className="text-muted-foreground"><Loader2 className="inline h-4 w-4 animate-spin" /> Đang tải…</div>
  const hasTarget = data.target_cal != null

  // Build chart data
  const dailyChart = data.daily.map((d) => ({
    date: new Date(d.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
    Calories: d.calories,
    ...(hasTarget ? { Target: data.target_cal } : {}),
  }))

  const macrosChart = data.daily.map((d) => ({
    date: new Date(d.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
    Protein: d.protein_g,
    Carbs: d.net_carbs_g,
    Fat: d.fat_g,
  }))

  // 7-day moving average for cal
  const ma7 = dailyChart.map((d, i) => {
    const slice = dailyChart.slice(Math.max(0, i - 6), i + 1)
    const avg = slice.reduce((sum, x) => sum + x.Calories, 0) / slice.length
    return { ...d, MA7: Math.round(avg) }
  })

  // Product tracking metric: days within ±15% of the calorie goal.
  const adherence = data.daily.filter((d) =>
    hasTarget && d.calories > 0 && Math.abs(d.calories - data.target_cal!) / data.target_cal! < 0.15
  ).length
  const adherencePct = data.days_logged > 0 ? Math.round((adherence / data.days_logged) * 100) : 0

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-primary">Tiến độ 30 ngày</h1>
        <p className="text-muted-foreground">{data.start_date} → {data.end_date}</p>
      </div>
      {!hasTarget && (
        <Card className="border-amber-200 bg-amber-50/55">
          <CardContent className="p-5">
            <div className="font-bold text-amber-950">Chưa đủ dữ liệu hồ sơ</div>
            <p className="mt-1 text-sm text-amber-900/80">Chỉ hiển thị dữ liệu đã ghi. Ứng dụng chưa tính TDEE, mục tiêu cá nhân hoặc ngày gần mục tiêu.</p>
          </CardContent>
        </Card>
      )}

      {/* KPI cards */}
      <div className="grid gap-4 md:grid-cols-4">
        <KPI icon={<Calendar />} label="Ngày có log" value={`${data.days_logged}/30`} />
        <KPI icon={<Flame />} label="Trung bình kcal" value={data.avg_daily_calories.toFixed(0)} />
        <KPI icon={<TrendingUp />} label="Tổng kcal" value={data.total_calories.toLocaleString("en-US", { maximumFractionDigits: 0 })} />
        <KPI icon={<Activity />} label="Ngày gần mục tiêu" value={hasTarget ? `${adherencePct}%` : "—"} hint={hasTarget ? `${adherence} ngày trong ±15% mục tiêu calo` : "Thiếu mục tiêu cá nhân"} />
      </div>

      {/* Daily cal vs target */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Calories theo ngày + Moving Average 7-day
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-72">
            <ResponsiveContainer>
              <LineChart data={ma7}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={2} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="Calories" stroke="hsl(var(--primary))" strokeWidth={2} dot={{ r: 2 }} />
                <Line type="monotone" dataKey="MA7" stroke="hsl(var(--accent))" strokeWidth={2.5} dot={false} />
                {hasTarget && <Line type="monotone" dataKey="Target" stroke="hsl(0 70% 55%)" strokeWidth={1.5} strokeDasharray="5 5" dot={false} />}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {/* Macros distribution stacked area */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Macros theo thời gian (gam/ngày)
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-64">
            <ResponsiveContainer>
              <AreaChart data={macrosChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={2} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" dataKey="Protein" stackId="1" stroke="hsl(212 80% 45%)" fill="hsl(212 80% 45% / 0.6)" />
                <Area type="monotone" dataKey="Carbs"   stackId="1" stroke="hsl(35 90% 50%)"  fill="hsl(35 90% 50% / 0.6)" />
                <Area type="monotone" dataKey="Fat"     stackId="1" stroke="hsl(0 70% 55%)"   fill="hsl(0 70% 55% / 0.6)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {/* Bar - log count */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Số bữa log mỗi ngày
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={data.daily.map(d => ({
                date: new Date(d.date).toLocaleDateString("vi-VN", { day: "numeric", month: "numeric" }),
                logs: d.log_count,
              }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={2} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="logs" fill="hsl(var(--accent))" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function KPI({ icon, label, value, hint }: { icon: React.ReactNode; label: string; value: string; hint?: string }) {
  return (
    <Card>
      <CardContent className="pt-6">
        <div className="flex items-center justify-between">
          <span className="text-xs uppercase tracking-wider text-muted-foreground">{label}</span>
          <span className="text-primary">{icon}</span>
        </div>
        <div className="mt-2 text-3xl font-bold">{value}</div>
        {hint && <div className="mt-1 text-xs text-muted-foreground">{hint}</div>}
      </CardContent>
    </Card>
  )
}
