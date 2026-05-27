"use client"
import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog"
import { ScrollText, Trash2, Utensils, Loader2, ChefHat, Eye } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { recipes, type RecipeListItem, type MealType, type RecipeOut } from "@/lib/api"

export function MyRecipes() {
  const token = useAuth((s) => s.accessToken)!
  const [items, setItems] = useState<RecipeListItem[]>([])
  const [loading, setLoading] = useState(true)
  const [actionId, setActionId] = useState<number | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [openId, setOpenId] = useState<number | null>(null)
  const [detail, setDetail] = useState<RecipeOut | null>(null)
  const [loadingDetail, setLoadingDetail] = useState(false)

  const refresh = () => recipes.list(token).then(setItems).finally(() => setLoading(false))
  useEffect(() => { refresh() }, [token])

  async function openDetail(id: number) {
    setOpenId(id); setDetail(null); setLoadingDetail(true)
    try { setDetail(await recipes.get(token, id)) }
    finally { setLoadingDetail(false) }
  }

  async function logRecipe(id: number, meal: MealType) {
    setActionId(id); setMessage(null)
    try {
      const log = await recipes.log(token, id, { meal_type: meal, serving_multiplier: 1 })
      setMessage(`✓ Đã log "${log.food_name_snapshot}" — ${log.calories.toFixed(0)} kcal cho ${meal}`)
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Lỗi log meal"}`)
    } finally { setActionId(null) }
  }

  async function deleteRecipe(id: number) {
    if (!confirm("Xóa công thức này?")) return
    setActionId(id)
    try {
      await recipes.delete(token, id)
      await refresh()
    } finally { setActionId(null) }
  }

  if (loading) return <div className="text-muted-foreground">Đang tải…</div>

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ScrollText className="h-5 w-5 text-primary" /> My Recipes ({items.length})
        </CardTitle>
      </CardHeader>
      <CardContent>
        {message && (
          <div className={`mb-3 rounded p-2 text-sm ${message.startsWith("✓") ? "bg-primary/10 text-primary" : "bg-destructive/10 text-destructive"}`}>
            {message}
          </div>
        )}

        {items.length === 0 ? (
          <div className="rounded-lg border-2 border-dashed py-12 text-center">
            <ChefHat className="mx-auto h-10 w-10 text-muted-foreground" />
            <p className="mt-3 font-medium">Chưa có công thức nào</p>
            <p className="text-sm text-muted-foreground">Vào tab "Recipe Builder" để tạo công thức đầu tiên.</p>
          </div>
        ) : (
          <div className="grid gap-3">
            {items.map((r) => (
              <div key={r.id} className="rounded-lg border p-4 transition-shadow hover:shadow-sm">
                <div className="flex items-start justify-between gap-3">
                  <button onClick={() => openDetail(r.id)} className="min-w-0 flex-1 text-left hover:opacity-80">
                    <div className="flex items-center gap-2">
                      <h4 className="truncate font-semibold">{r.name}</h4>
                      {r.is_template && (
                        <span className="rounded bg-accent/20 px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-accent-foreground">
                          template
                        </span>
                      )}
                    </div>
                    <div className="mt-1 text-sm text-muted-foreground">
                      <strong className="text-primary">{r.total_calories.toFixed(0)} kcal</strong>
                      {" · "}{r.total_grams.toFixed(0)}g{" · "}
                      {new Date(r.created_at).toLocaleDateString("vi-VN")}
                    </div>
                    <div className="mt-1 text-xs text-accent">
                      <Eye className="inline h-3 w-3" /> Click để xem chi tiết →
                    </div>
                  </button>
                  <Button variant="ghost" size="icon" className="h-8 w-8"
                    onClick={() => deleteRecipe(r.id)} disabled={actionId === r.id}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
                <div className="mt-3 flex flex-wrap gap-1">
                  <span className="text-xs text-muted-foreground self-center mr-1">Log thành:</span>
                  {(["breakfast", "lunch", "dinner", "snack"] as const).map((m) => (
                    <Button key={m} size="sm" variant="outline"
                      disabled={actionId === r.id} onClick={() => logRecipe(r.id, m)}>
                      {actionId === r.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Utensils className="h-3 w-3" />}
                      {m}
                    </Button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>

      {/* Detail dialog */}
      <Dialog open={openId !== null} onOpenChange={(v) => !v && setOpenId(null)}>
        <DialogContent className="sm:max-w-3xl max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <ChefHat className="h-5 w-5 text-primary" /> {detail?.name || "Chi tiết công thức"}
            </DialogTitle>
            {detail?.description && <DialogDescription>{detail.description}</DialogDescription>}
          </DialogHeader>

          {loadingDetail || !detail ? (
            <div className="flex items-center gap-2 py-8 text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Đang tải…
            </div>
          ) : (
            <div className="space-y-4">
              {/* Summary */}
              <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
                <Stat label="Tổng calo" value={`${detail.total_calories.toFixed(0)}`} highlight />
                <Stat label="Tổng gam" value={`${detail.total_grams.toFixed(0)}g`} />
                <Stat label="Protein" value={`${detail.total_protein_g.toFixed(1)}g`} />
                <Stat label="Fat" value={`${detail.total_fat_g.toFixed(1)}g`} />
                <Stat label="Carbs" value={`${detail.total_net_carbs_g.toFixed(1)}g`} />
              </div>

              {/* Ingredients table */}
              <div>
                <h4 className="mb-2 text-sm font-semibold">Thành phần ({detail.ingredients.length})</h4>
                <div className="overflow-x-auto rounded-md border">
                  <table className="w-full text-sm">
                    <thead className="bg-secondary text-xs uppercase tracking-wider text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2 text-left">Tên</th>
                        <th className="px-3 py-2 text-right">Gam</th>
                        <th className="px-3 py-2 text-right">Calo</th>
                        <th className="px-3 py-2 text-right">Protein</th>
                        <th className="px-3 py-2 text-right">Fat</th>
                        <th className="px-3 py-2 text-right">Carbs</th>
                        <th className="px-3 py-2 text-left">Ngày thêm</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y bg-card">
                      {detail.ingredients.map((ing) => (
                        <tr key={ing.id} className="hover:bg-accent/5">
                          <td className="px-3 py-2">
                            <div className="font-medium">{ing.ingredient_name}</div>
                            {ing.food_id && (
                              <div className="text-[10px] uppercase tracking-wider text-primary">✓ DB linked</div>
                            )}
                          </td>
                          <td className="px-3 py-2 text-right font-mono">{ing.grams.toFixed(0)}g</td>
                          <td className="px-3 py-2 text-right font-mono">{ing.calories_snapshot.toFixed(0)}</td>
                          <td className="px-3 py-2 text-right font-mono">{ing.protein_g_snapshot.toFixed(1)}g</td>
                          <td className="px-3 py-2 text-right font-mono">{ing.fat_g_snapshot.toFixed(1)}g</td>
                          <td className="px-3 py-2 text-right font-mono">{ing.net_carbs_snapshot.toFixed(1)}g</td>
                          <td className="px-3 py-2 text-xs text-muted-foreground">
                            {new Date(ing.added_at).toLocaleDateString("vi-VN")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Quick log buttons */}
              <div className="border-t pt-3">
                <div className="mb-2 text-sm font-semibold">Log thành bữa:</div>
                <div className="flex flex-wrap gap-2">
                  {(["breakfast", "lunch", "dinner", "snack"] as const).map((m) => (
                    <Button key={m} variant="outline" size="sm"
                      onClick={async () => {
                        await recipes.log(token, detail.id, { meal_type: m, serving_multiplier: 1 })
                        setOpenId(null)
                      }}>
                      <Utensils className="h-3 w-3" /> {m}
                    </Button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </Card>
  )
}

function Stat({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className={`rounded-md border p-2 ${highlight ? "border-primary/30 bg-primary/5" : ""}`}>
      <div className="text-[10px] uppercase tracking-wider text-muted-foreground">{label}</div>
      <div className={`mt-1 ${highlight ? "text-lg font-bold text-primary" : "font-semibold"}`}>{value}</div>
    </div>
  )
}
