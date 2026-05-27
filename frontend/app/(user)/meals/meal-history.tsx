"use client"
import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { History, Trash2, AlertTriangle, ChevronLeft, ChevronRight, Loader2 } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { meals, type MealLogOut } from "@/lib/api"
import { RateFoodButton } from "@/components/food-rating-button"
import { SourceBadge } from "@/components/source-badge"

const PAGE_SIZE = 50

export function MealHistory() {
  const token = useAuth((s) => s.accessToken)!
  const [items, setItems] = useState<MealLogOut[]>([])
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(1)
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)

  async function load(p: number) {
    setLoading(true)
    try {
      const r = await meals.history(token, p, PAGE_SIZE)
      setItems(r.items); setPages(r.pages); setTotal(r.total); setPage(r.page)
    } finally { setLoading(false) }
  }
  useEffect(() => { load(1) }, [token])

  async function del(id: number) {
    if (!confirm("Xóa bữa ăn này khỏi lịch sử?")) return
    await meals.delete(token, id)
    await load(page)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <History className="h-5 w-5 text-primary" /> Lịch sử ăn uống ({total.toLocaleString()} bữa)
        </CardTitle>
      </CardHeader>
      <CardContent>
        {loading && items.length === 0 ? (
          <div className="text-muted-foreground"><Loader2 className="inline h-4 w-4 animate-spin" /> Đang tải…</div>
        ) : items.length === 0 ? (
          <div className="rounded-lg border-2 border-dashed py-12 text-center text-muted-foreground">
            <History className="mx-auto h-10 w-10 opacity-50" />
            <p className="mt-3">Chưa có bữa ăn nào.</p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto rounded-md border">
              <table className="w-full text-sm">
                <thead className="bg-secondary text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 text-left">Ngày</th>
                    <th className="px-3 py-2 text-left">Bữa</th>
                    <th className="px-3 py-2 text-left">Món</th>
                    <th className="px-3 py-2 text-right">Gam</th>
                    <th className="px-3 py-2 text-right">Calo</th>
                    <th className="px-3 py-2 text-right">Protein</th>
                    <th className="px-3 py-2 text-right">Fat</th>
                    <th className="px-3 py-2 text-right">Carbs</th>
                    <th className="px-3 py-2 text-center">Score</th>
                    <th className="px-3 py-2"></th>
                  </tr>
                </thead>
                <tbody className="divide-y bg-card">
                  {items.map((m) => (
                    <tr key={m.id} className="hover:bg-accent/5">
                      <td className="whitespace-nowrap px-3 py-2 text-xs text-muted-foreground">
                        {new Date(m.log_date).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" })}
                      </td>
                      <td className="px-3 py-2 capitalize">{m.meal_type}</td>
                      <td className="px-3 py-2 max-w-[200px]">
                        <div className="truncate font-medium">{m.food_name_snapshot}</div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          <SourceBadge kind={m.food_id ? "food-db" : "manual"} />
                          {m.ai_nutriscore && <SourceBadge kind="ai" />}
                        </div>
                        {m.allergy_alert && (
                          <span className="inline-flex items-center gap-1 rounded bg-destructive/10 px-1.5 py-0.5 text-[10px] text-destructive">
                            <AlertTriangle className="h-3 w-3" /> {m.allergy_alert}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2 text-right">{m.serving_grams.toFixed(0)}g</td>
                      <td className="px-3 py-2 text-right font-semibold text-primary">{m.calories.toFixed(0)}</td>
                      <td className="px-3 py-2 text-right">{m.protein_g.toFixed(0)}g</td>
                      <td className="px-3 py-2 text-right">{m.fat_g.toFixed(0)}g</td>
                      <td className="px-3 py-2 text-right">{m.net_carbs_g.toFixed(0)}g</td>
                      <td className="px-3 py-2 text-center">
                        <span className={`rounded px-1.5 py-0.5 text-xs font-semibold ${
                          m.ai_nutriscore === "A" || m.ai_nutriscore === "B" ? "bg-green-100 text-green-800" :
                          m.ai_nutriscore === "C" ? "bg-amber-100 text-amber-800" :
                          m.ai_nutriscore ? "bg-red-100 text-red-800" : "bg-secondary text-muted-foreground"
                        }`}>{m.ai_nutriscore || "—"}</span>
                      </td>
                      <td className="px-3 py-2 text-center">
                        <div className="flex justify-center gap-1">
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
                          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => del(m.id)}>
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            <div className="mt-4 flex items-center justify-between text-sm">
              <div className="text-muted-foreground">
                Trang {page}/{pages} · {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, total)} / {total} bữa
              </div>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" disabled={page <= 1 || loading} onClick={() => load(page - 1)}>
                  <ChevronLeft className="h-4 w-4" /> Trước
                </Button>
                <Button variant="outline" size="sm" disabled={page >= pages || loading} onClick={() => load(page + 1)}>
                  Sau <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  )
}
