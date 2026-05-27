"use client"
import { useState, useRef } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Plus, Trash2, Save, Loader2, Sparkles, ChefHat, Lightbulb, Search, Check } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { foods, recipes, type FoodOut, type RecipeIngredientIn, type AISuggestedIngredient } from "@/lib/api"
import { translateIngredient } from "@/lib/ingredient-translations"

interface IngredientRow extends RecipeIngredientIn {
  _key: string
  _resolvedFood?: FoodOut
  _searching?: boolean
  _matchStatus?: "matched" | "unmatched" | "pending" | null
}

const blankRow = (): IngredientRow => ({
  _key: crypto.randomUUID(),
  food_id: null,
  ingredient_name: "",
  grams: 0,
})

export function RecipeBuilder() {
  const token = useAuth((s) => s.accessToken)!
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [rows, setRows] = useState<IngredientRow[]>([blankRow(), blankRow()])
  const [saving, setSaving] = useState(false)
  const [savedMessage, setSavedMessage] = useState<string | null>(null)

  const totals = rows.reduce(
    (acc, r) => {
      const food = r._resolvedFood
      const ratio = (r.grams || 0) / 100
      acc.cal += (food?.calories ?? 0) * ratio
      acc.protein += (food?.protein_g ?? 0) * ratio
      acc.fat += (food?.fat_g ?? 0) * ratio
      const carbs = (food?.carbs_g ?? 0) * ratio
      const fiber = (food?.fiber_g ?? 0) * ratio
      acc.netCarbs += Math.max(0, carbs - fiber)
      acc.grams += r.grams || 0
      return acc
    },
    { cal: 0, protein: 0, fat: 0, netCarbs: 0, grams: 0 },
  )

  function addRow() { setRows((r) => [...r, blankRow()]) }
  function removeRow(key: string) { setRows((r) => r.filter((x) => x._key !== key)) }
  function updateRow(key: string, patch: Partial<IngredientRow>) {
    setRows((r) => r.map((x) => (x._key === key ? { ...x, ...patch } : x)))
  }

  async function applyAISuggestions(items: AISuggestedIngredient[]) {
    const newRows: IngredientRow[] = []
    for (const s of items) {
      const enQuery = translateIngredient(s.name)
      let food: FoodOut | undefined
      try {
        const r = await foods.search(token, enQuery, 1)
        food = r.items[0]
      } catch {}
      newRows.push({
        _key: crypto.randomUUID(),
        food_id: food?.id ?? null,
        ingredient_name: s.name,
        grams: s.estimated_grams,
        _resolvedFood: food,
        _matchStatus: food ? "matched" : "unmatched",
      })
    }
    setRows(newRows)
  }

  async function save() {
    if (!name.trim()) {
      setSavedMessage("⚠️ Vui lòng nhập tên món."); return
    }
    const validRows = rows.filter((r) => r.ingredient_name.trim() && r.grams > 0)
    if (validRows.length === 0) {
      setSavedMessage("⚠️ Vui lòng nhập ít nhất 1 nguyên liệu."); return
    }
    setSaving(true); setSavedMessage(null)
    try {
      const recipe = await recipes.create(token, {
        name, description: description || undefined,
        ingredients: validRows.map(({ _key, _resolvedFood, _matchStatus, _searching, ...rest }) => rest),
      })
      setSavedMessage(`✓ Đã lưu "${recipe.name}" (${recipe.total_calories.toFixed(0)} kcal). Vào "My Recipes" để dùng lại.`)
      setName(""); setDescription("")
      setRows([blankRow(), blankRow()])
    } catch (e: any) {
      setSavedMessage(`✗ ${e?.message || "Lỗi lưu công thức"}`)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ChefHat className="h-5 w-5 text-primary" /> Recipe Builder
            </CardTitle>
            <CardDescription>
              Chỉ cần <strong>tên</strong> + <strong>gam</strong>. Hệ thống tự tính calo/protein/fat/carbs từ database.
            </CardDescription>
          </div>
          <AISuggestDialog onApply={applyAISuggestions} />
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="recipe-name">Tên món <span className="text-destructive">*</span></Label>
            <Input id="recipe-name" placeholder="Vd: Gà rang Việt Nam" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label htmlFor="recipe-desc">Mô tả (tuỳ chọn)</Label>
            <Input id="recipe-desc" placeholder="Vd: Cay nhẹ, ăn 1 phần" value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>
        </div>

        <div className="overflow-hidden rounded-lg border">
          <table className="w-full text-sm">
            <thead className="bg-secondary text-xs uppercase tracking-wider text-muted-foreground">
              <tr>
                <th className="w-[45%] px-3 py-2 text-left">Thành phần</th>
                <th className="w-[12%] px-3 py-2 text-right">Gam</th>
                <th className="w-[10%] px-3 py-2 text-right">Calo</th>
                <th className="w-[9%] px-3 py-2 text-right">Protein</th>
                <th className="w-[9%] px-3 py-2 text-right">Fat</th>
                <th className="w-[9%] px-3 py-2 text-right">Carbs</th>
                <th className="w-[6%] px-3 py-2"></th>
              </tr>
            </thead>
            <tbody className="divide-y bg-card">
              {rows.map((row) => (
                <IngredientRowEditor key={row._key} row={row}
                  onChange={(patch) => updateRow(row._key, patch)}
                  onRemove={() => removeRow(row._key)}
                />
              ))}
            </tbody>
            <tfoot className="bg-primary/5">
              <tr className="font-semibold">
                <td className="px-3 py-2 text-right text-primary">Tổng</td>
                <td className="px-3 py-2 text-right">{totals.grams.toFixed(0)}g</td>
                <td className="px-3 py-2 text-right text-primary">{totals.cal.toFixed(0)}</td>
                <td className="px-3 py-2 text-right">{totals.protein.toFixed(1)}g</td>
                <td className="px-3 py-2 text-right">{totals.fat.toFixed(1)}g</td>
                <td className="px-3 py-2 text-right">{totals.netCarbs.toFixed(1)}g</td>
                <td></td>
              </tr>
            </tfoot>
          </table>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={addRow}><Plus className="h-4 w-4" /> Thêm thành phần</Button>
          <Button onClick={save} disabled={saving || !name.trim()}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Lưu công thức
          </Button>
          {savedMessage && (
            <span className={`text-sm ${savedMessage.startsWith("✓") ? "text-primary" : "text-destructive"}`}>
              {savedMessage}
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

// ============================================================================
// Single ingredient row — auto-link first match on debounced typing
// ============================================================================
function IngredientRowEditor({
  row, onChange, onRemove,
}: {
  row: IngredientRow
  onChange: (patch: Partial<IngredientRow>) => void
  onRemove: () => void
}) {
  const token = useAuth((s) => s.accessToken)!
  const debounceRef = useRef<NodeJS.Timeout>()

  function onNameChange(v: string) {
    onChange({ ingredient_name: v, _matchStatus: v.length >= 2 ? "pending" : null })
    // Debounce search
    clearTimeout(debounceRef.current)
    if (v.length < 2) {
      onChange({ food_id: null, _resolvedFood: undefined, _matchStatus: null })
      return
    }
    debounceRef.current = setTimeout(async () => {
      const enQuery = translateIngredient(v)
      try {
        const r = await foods.search(token, enQuery, 1)
        const food = r.items[0]
        if (food) {
          onChange({ food_id: food.id, _resolvedFood: food, _matchStatus: "matched" })
        } else {
          onChange({ food_id: null, _resolvedFood: undefined, _matchStatus: "unmatched" })
        }
      } catch {
        onChange({ _matchStatus: "unmatched" })
      }
    }, 350)
  }

  const ratio = (row.grams || 0) / 100
  const food = row._resolvedFood
  const cal = ((food?.calories ?? 0) * ratio).toFixed(0)
  const protein = ((food?.protein_g ?? 0) * ratio).toFixed(1)
  const fat = ((food?.fat_g ?? 0) * ratio).toFixed(1)
  const carbs = (food?.carbs_g ?? 0) * ratio
  const fiber = (food?.fiber_g ?? 0) * ratio
  const netCarbs = Math.max(0, carbs - fiber).toFixed(1)

  return (
    <tr className="hover:bg-accent/5">
      <td className="px-3 py-2">
        <Input value={row.ingredient_name}
          onChange={(e) => onNameChange(e.target.value)}
          placeholder="Vd: gà, nấm, cà chua..."
          className="h-8" />
        <div className="mt-1 text-[10px]">
          {row._matchStatus === "matched" && row._resolvedFood && (
            <span className="text-primary"><Check className="inline h-3 w-3" /> Khớp DB: <strong>{row._resolvedFood.food_name.slice(0, 40)}</strong></span>
          )}
          {row._matchStatus === "pending" && (
            <span className="text-muted-foreground"><Loader2 className="inline h-3 w-3 animate-spin" /> Đang tìm…</span>
          )}
          {row._matchStatus === "unmatched" && (
            <span className="text-amber-700">⚠ Không tìm thấy trong DB — macros = 0</span>
          )}
        </div>
      </td>
      <td className="px-3 py-2 text-right">
        <Input type="number" step="1" min="0" value={row.grams || ""}
          onChange={(e) => onChange({ grams: Number(e.target.value) })}
          className="h-8 w-20 text-right" placeholder="0" />
      </td>
      <td className="px-3 py-2 text-right text-muted-foreground">{cal}</td>
      <td className="px-3 py-2 text-right text-muted-foreground">{protein}g</td>
      <td className="px-3 py-2 text-right text-muted-foreground">{fat}g</td>
      <td className="px-3 py-2 text-right text-muted-foreground">{netCarbs}g</td>
      <td className="px-3 py-2 text-center">
        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onRemove}>
          <Trash2 className="h-3.5 w-3.5" />
        </Button>
      </td>
    </tr>
  )
}

// ============================================================================
function AISuggestDialog({ onApply }: { onApply: (items: AISuggestedIngredient[]) => void | Promise<void> }) {
  const token = useAuth((s) => s.accessToken)!
  const [open, setOpen] = useState(false)
  const [dish, setDish] = useState("")
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<{ ingredients: AISuggestedIngredient[]; cal: number | null; note: string | null } | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function ask() {
    if (!dish.trim()) return
    setLoading(true); setError(null); setResult(null)
    try {
      const r = await recipes.aiSuggest(token, dish)
      setResult({ ingredients: r.ingredients, cal: r.estimated_total_calories, note: r.cooking_note })
    } catch (e: any) { setError(e?.message || "AI lỗi") }
    finally { setLoading(false) }
  }

  async function applyAndClose() {
    if (!result) return
    await onApply(result.ingredients)
    setOpen(false); setResult(null); setDish("")
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm">
          <Sparkles className="h-4 w-4 text-accent" /> AI gợi ý
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Lightbulb className="h-5 w-5 text-accent" /> AI gợi ý nguyên liệu</DialogTitle>
          <DialogDescription>Nhập tên món Việt, Gemini gợi ý 4-8 nguyên liệu chính cho 1 phần.</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div className="flex gap-2">
            <Input placeholder="Vd: Gà rang Việt Nam, Bò kho..." value={dish}
              onChange={(e) => setDish(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && ask()} />
            <Button onClick={ask} disabled={loading || !dish.trim()}>
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />} Gợi ý
            </Button>
          </div>
          {error && <div className="rounded bg-destructive/10 p-2 text-sm text-destructive">{error}</div>}
          {result && (
            <div className="space-y-2">
              <div className="rounded-md border bg-secondary/50 p-3">
                <div className="text-xs uppercase tracking-wider text-muted-foreground">Gemini gợi ý cho "{dish}"</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {result.ingredients.map((i, idx) => (
                    <span key={idx} className="rounded-full bg-accent/20 px-3 py-1 text-sm">
                      {i.name} <strong>{i.estimated_grams}g</strong>
                    </span>
                  ))}
                </div>
                {result.cal && <div className="mt-2 text-sm">Ước tính: <strong>{result.cal} kcal</strong> / phần</div>}
                {result.note && <div className="mt-1 text-xs text-muted-foreground">💡 {result.note}</div>}
              </div>
              <Button onClick={applyAndClose} className="w-full">Áp dụng vào bảng nguyên liệu →</Button>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
