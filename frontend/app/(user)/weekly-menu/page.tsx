"use client"
import { useState, useCallback, useEffect, useRef } from "react"
import { useRouter } from "next/navigation"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import {
  CalendarDays, ChevronLeft, ChevronRight, Loader2,
  AlertCircle, Shield, RefreshCw, Coffee, Sun, Sunset, Apple,
  Save, History, FolderOpen,
} from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { weeklyMenu, ApiError, type WeeklyMenuOut, type WeeklyDayPlan, type SavedWeeklyMenuSummary } from "@/lib/api"
import { RateFoodButton } from "@/components/food-rating-button"

const MEAL_META: Record<string, { label: string; Icon: React.ElementType; color: string }> = {
  breakfast: { label: "Bữa sáng", Icon: Coffee,  color: "text-amber-600" },
  lunch:     { label: "Bữa trưa", Icon: Sun,     color: "text-orange-600" },
  dinner:    { label: "Bữa tối",  Icon: Sunset,  color: "text-indigo-600" },
  snack:     { label: "Snack",    Icon: Apple,   color: "text-emerald-600" },
}

function addDays(iso: string, n: number): string {
  const d = new Date(iso)
  d.setDate(d.getDate() + n)
  return d.toISOString().slice(0, 10)
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10)
}

function formatWeekRange(start: string): string {
  const s = new Date(start)
  const e = new Date(start)
  e.setDate(e.getDate() + 6)
  const fmt = (d: Date) =>
    d.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })
  return `${fmt(s)} – ${fmt(e)}, ${s.getFullYear()}`
}

function DayCard({ day }: { day: WeeklyDayPlan }) {
  const dateObj = new Date(day.date)
  const dateLabel = dateObj.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" })

  return (
    <Card className="flex flex-col">
      <CardHeader className="pb-2 pt-4 px-4">
        <div className="flex items-center justify-between">
          <CardTitle className="text-sm font-bold text-primary">{day.day_label}</CardTitle>
          <span className="text-xs text-muted-foreground">{dateLabel}</span>
        </div>
      </CardHeader>
      <CardContent className="flex-1 px-4 pb-4 space-y-3">
        {day.meals.map((slot) => {
          const meta = MEAL_META[slot.meal_type] ?? {
            label: slot.meal_type, Icon: CalendarDays, color: "text-muted-foreground",
          }
          const Icon = meta.Icon
          return (
            <div key={slot.meal_type}>
              <div className={`flex items-center gap-1.5 mb-1 ${meta.color}`}>
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="text-xs font-semibold">{meta.label}</span>
                <span className="ml-auto text-[10px] text-muted-foreground">
                  ~{Math.round(slot.cal_budget)} kcal
                </span>
              </div>
              {slot.foods.length > 0 ? (
                <ul className="space-y-1">
                  {slot.foods.map((f) => (
                    <li
                      key={f.food_id}
                      className="rounded-md bg-secondary/50 px-2.5 py-1.5 text-xs"
                    >
                      <div className="font-medium leading-snug line-clamp-1">{f.food_name}</div>
                      <div className="flex flex-wrap gap-x-2 text-[10px] text-muted-foreground mt-0.5">
                        <span>{Math.round(f.calories)} kcal</span>
                        {f.protein_g > 0 && <span>P {f.protein_g.toFixed(0)}g</span>}
                        {f.carbs_g > 0 && <span>C {f.carbs_g.toFixed(0)}g</span>}
                        {f.fat_g > 0 && <span>F {f.fat_g.toFixed(0)}g</span>}
                        {f.nutriscore_grade && (
                          <span className="bg-primary/10 text-primary px-1 rounded font-semibold">
                            {f.nutriscore_grade}
                          </span>
                        )}
                      </div>
                      <div className="mt-1.5">
                        <RateFoodButton
                          foodId={f.food_id}
                          foodName={f.food_name}
                          calories={f.calories}
                          proteinG={f.protein_g}
                          fatG={f.fat_g}
                          netCarbsG={f.carbs_g}
                          compact
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[10px] text-muted-foreground italic">Không có gợi ý</p>
              )}
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}

export default function WeeklyMenuPage() {
  const router = useRouter()
  const token = useAuth((s) => s.accessToken)!
  const [weekStart, setWeekStart] = useState(todayIso)
  const [data, setData] = useState<WeeklyMenuOut | null>(null)
  const [savedId, setSavedId] = useState<number | null>(null)
  const [history, setHistory] = useState<SavedWeeklyMenuSummary[]>([])
  const [view, setView] = useState<"menu" | "history">("menu")
  const [isDraft, setIsDraft] = useState(false)
  const [loading, setLoading] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [leaveDialogOpen, setLeaveDialogOpen] = useState(false)
  const pendingLeaveRef = useRef<null | (() => void)>(null)

  const generate = useCallback(async (start: string) => {
    setError(null)
    setLoading(true)
    try {
      const result = await weeklyMenu.generate(token, start)
      setData(result)
      setSavedId(null)
      setIsDraft(true)
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Đã xảy ra lỗi. Vui lòng thử lại.")
    } finally {
      setLoading(false)
    }
  }, [token])

  const loadSaved = useCallback(async (id: number) => {
    setError(null)
    setLoading(true)
    try {
      const saved = await weeklyMenu.getSaved(token, id)
      setData(saved.menu)
      setWeekStart(saved.week_start)
      setSavedId(saved.id)
      setIsDraft(false)
      setView("menu")
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Không tải được thực đơn đã lưu.")
    } finally {
      setLoading(false)
    }
  }, [token])

  const refreshHistory = useCallback(async () => {
    setHistoryLoading(true)
    try {
      const items = await weeklyMenu.history(token)
      setHistory(items)
      return items
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Không tải được lịch sử thực đơn.")
      return []
    } finally {
      setHistoryLoading(false)
    }
  }, [token])

  useEffect(() => {
    refreshHistory().then((items) => {
      if (items[0]) loadSaved(items[0].id)
    })
  }, [loadSaved, refreshHistory])

  async function saveCurrent(): Promise<boolean> {
    if (!data || !isDraft) return true
    setSaving(true)
    setError(null)
    try {
      const saved = await weeklyMenu.save(token, data)
      setSavedId(saved.id)
      setIsDraft(false)
      setHistory((items) => [saved, ...items])
      return true
    } catch (e) {
      setError(e instanceof ApiError ? String(e.detail || e.message) : "Không lưu được thực đơn tuần.")
      return false
    } finally {
      setSaving(false)
    }
  }

  function runAfterDraftDecision(action: () => void) {
    if (!isDraft) {
      action()
      return
    }
    pendingLeaveRef.current = action
    setLeaveDialogOpen(true)
  }

  function continueWithoutSaving() {
    setLeaveDialogOpen(false)
    setIsDraft(false)
    const action = pendingLeaveRef.current
    pendingLeaveRef.current = null
    action?.()
  }

  async function saveThenContinue() {
    if (!(await saveCurrent())) return
    setLeaveDialogOpen(false)
    const action = pendingLeaveRef.current
    pendingLeaveRef.current = null
    action?.()
  }

  useEffect(() => {
    function guardUnload(event: BeforeUnloadEvent) {
      if (!isDraft) return
      event.preventDefault()
      event.returnValue = ""
    }

    function guardAnchorClick(event: MouseEvent) {
      if (!isDraft || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
      const target = event.target as HTMLElement | null
      const anchor = target?.closest("a[href]") as HTMLAnchorElement | null
      if (!anchor || anchor.target === "_blank") return
      const next = new URL(anchor.href, window.location.href)
      if (next.origin !== window.location.origin || next.pathname === window.location.pathname) return
      event.preventDefault()
      event.stopPropagation()
      runAfterDraftDecision(() => router.push(`${next.pathname}${next.search}${next.hash}`))
    }

    window.addEventListener("beforeunload", guardUnload)
    document.addEventListener("click", guardAnchorClick, true)
    return () => {
      window.removeEventListener("beforeunload", guardUnload)
      document.removeEventListener("click", guardAnchorClick, true)
    }
  }, [isDraft, router])

  async function showWeek(start: string) {
    setWeekStart(start)
    const savedForWeek = history.find((item) => item.week_start === start)
    if (savedForWeek) {
      await loadSaved(savedForWeek.id)
      return
    }
    setData(null)
    setSavedId(null)
    setIsDraft(false)
    setView("menu")
  }

  function prevWeek() {
    const s = addDays(weekStart, -7)
    runAfterDraftDecision(() => { void showWeek(s) })
  }

  function nextWeek() {
    const s = addDays(weekStart, 7)
    runAfterDraftDecision(() => { void showWeek(s) })
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary flex items-center gap-2">
            <CalendarDays className="h-7 w-7" /> Thực đơn theo tuần
          </h1>
          <p className="text-muted-foreground text-sm mt-1">
            Kế hoạch ăn 7 ngày tự động theo mục tiêu calo và dị ứng của bạn.
          </p>
        </div>

        {/* Week nav + draft actions */}
        <div className="flex items-center gap-2 flex-wrap">
          <Button variant="outline" size="icon" onClick={prevWeek} disabled={loading} title="Tuần trước">
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <span className="text-sm font-medium min-w-[140px] text-center">
            {formatWeekRange(weekStart)}
          </span>
          <Button variant="outline" size="icon" onClick={nextWeek} disabled={loading} title="Tuần sau">
            <ChevronRight className="h-4 w-4" />
          </Button>

          <Button onClick={() => generate(weekStart)} disabled={loading || saving} className="ml-1">
            {loading
              ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" /> Đang tạo…</>
              : data
              ? <><RefreshCw className="h-4 w-4 mr-2" /> Refresh</>
              : <><CalendarDays className="h-4 w-4 mr-2" /> Tạo thực đơn</>
            }
          </Button>
          <Button variant="outline" onClick={() => void saveCurrent()} disabled={!data || !isDraft || loading || saving}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save
          </Button>
        </div>
      </div>

      <Tabs value={view} onValueChange={(next) => setView(next as "menu" | "history")}>
        <TabsList>
          <TabsTrigger value="menu"><CalendarDays className="mr-1 h-4 w-4" /> Thực đơn</TabsTrigger>
          <TabsTrigger value="history"><History className="mr-1 h-4 w-4" /> Lịch sử đã lưu</TabsTrigger>
        </TabsList>

        <TabsContent value="menu" className="space-y-6">
          {data && (
            <div className={`flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-sm ${
              isDraft ? "border-amber-200 bg-amber-50 text-amber-800" : "border-emerald-200 bg-emerald-50 text-emerald-800"
            }`}>
              <span className="font-semibold">{isDraft ? "Draft chưa lưu" : "Đã lưu"}</span>
              <span>Thực đơn tuần {formatWeekRange(data.week_start)}</span>
              {!isDraft && savedId && <span className="text-xs opacity-80">Bản lưu #{savedId}</span>}
            </div>
          )}

      {/* Allergen warning */}
      {data && data.blocked_unsafe_count > 0 && (
        <div className="flex items-center gap-2 text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-md p-3">
          <Shield className="h-4 w-4 shrink-0" />
          Đã loại {data.blocked_unsafe_count} món do dị ứng khi lập kế hoạch.
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      {/* Empty state */}
      {!data && !loading && !error && (
        <div className="rounded-xl border-2 border-dashed border-muted bg-muted/30 py-16 text-center">
          <CalendarDays className="mx-auto h-12 w-12 text-muted-foreground/50 mb-4" />
          <p className="text-muted-foreground font-medium">Nhấn "Tạo thực đơn" để lập kế hoạch cho tuần này.</p>
          <p className="text-muted-foreground text-sm mt-1">
            Thực đơn được cá nhân hoá theo mục tiêu calo và dị ứng trong hồ sơ của bạn.
          </p>
        </div>
      )}

      {/* Loading skeleton */}
      {loading && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 7 }).map((_, i) => (
            <Card key={i} className="animate-pulse">
              <CardHeader className="pb-2 pt-4 px-4">
                <div className="h-4 bg-muted rounded w-20" />
              </CardHeader>
              <CardContent className="px-4 pb-4 space-y-3">
                {Array.from({ length: 4 }).map((_, j) => (
                  <div key={j} className="space-y-1">
                    <div className="h-3 bg-muted rounded w-16" />
                    <div className="h-8 bg-muted/60 rounded" />
                  </div>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Weekly grid */}
      {data && !loading && (
        <>
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Mục tiêu: <strong>{Math.round(data.target_cal)} kcal/ngày</strong></span>
            <span>·</span>
            <span>{data.days.length} ngày</span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {data.days.map((day) => (
              <DayCard key={day.day_index} day={day} />
            ))}
          </div>

          {/* Legend */}
          <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
            {Object.entries(MEAL_META).map(([key, meta]) => {
              const Icon = meta.Icon
              return (
                <span key={key} className={`flex items-center gap-1 ${meta.color}`}>
                  <Icon className="h-3 w-3" /> {meta.label}
                </span>
              )
            })}
            <span className="ml-auto">
              <span className="inline rounded border px-1.5 py-0.5 text-[10px] font-medium">nutriscore</span> = nhãn NutriScore A-E từ dữ liệu/AI
            </span>
          </div>
        </>
      )}
        </TabsContent>

        <TabsContent value="history">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <History className="h-5 w-5 text-primary" />
                Lịch sử thực đơn đã lưu
              </CardTitle>
            </CardHeader>
            <CardContent>
              {historyLoading ? (
                <div className="py-8 text-sm text-muted-foreground">
                  <Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Đang tải lịch sử…
                </div>
              ) : history.length === 0 ? (
                <div className="rounded-lg border border-dashed py-12 text-center text-muted-foreground">
                  <FolderOpen className="mx-auto mb-3 h-10 w-10 opacity-50" />
                  Chưa có thực đơn nào được Save.
                </div>
              ) : (
                <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {history.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => runAfterDraftDecision(() => { void loadSaved(item.id) })}
                      className={`rounded-lg border bg-white p-4 text-left shadow-sm transition hover:border-accent hover:bg-accent/5 ${
                        savedId === item.id ? "border-primary ring-1 ring-primary/20" : ""
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="font-semibold text-primary">Tuần {formatWeekRange(item.week_start)}</div>
                        <span className="rounded bg-secondary px-1.5 py-0.5 text-[10px] font-semibold">#{item.id}</span>
                      </div>
                      <div className="mt-3 text-sm text-muted-foreground">
                        Mục tiêu {Math.round(item.target_cal)} kcal/ngày
                      </div>
                      <div className="mt-1 text-xs text-muted-foreground">
                        Lưu {new Date(item.created_at).toLocaleString("vi-VN")}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <Dialog open={leaveDialogOpen} onOpenChange={(open) => {
        setLeaveDialogOpen(open)
        if (!open) pendingLeaveRef.current = null
      }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Lưu draft thực đơn tuần?</DialogTitle>
            <DialogDescription>
              Thực đơn vừa tạo chưa được lưu vào database. Nếu rời trang, draft này sẽ mất.
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button variant="outline" onClick={() => { setLeaveDialogOpen(false); pendingLeaveRef.current = null }}>
              Ở lại
            </Button>
            <Button variant="outline" onClick={continueWithoutSaving}>
              Không lưu
            </Button>
            <Button onClick={() => void saveThenContinue()} disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Save rồi tiếp tục
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
