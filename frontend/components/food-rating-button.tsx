"use client"

import { useState } from "react"
import { Loader2, Star } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { useAuth } from "@/lib/auth-store"
import { foods } from "@/lib/api"
import { cn } from "@/lib/utils"

type RateFoodButtonProps = {
  foodId?: number | null
  mealLogId?: number | null
  foodName: string
  calories?: number | null
  proteinG?: number | null
  fatG?: number | null
  netCarbsG?: number | null
  compact?: boolean
  onRated?: () => void
}

export function RateFoodButton({
  foodId,
  mealLogId,
  foodName,
  calories,
  proteinG,
  fatG,
  netCarbsG,
  compact = false,
  onRated,
}: RateFoodButtonProps) {
  const token = useAuth((s) => s.accessToken)!
  const [open, setOpen] = useState(false)
  const [rating, setRating] = useState(5)
  const [note, setNote] = useState("")
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  async function submit() {
    setSaving(true)
    try {
      await foods.rate(token, {
        food_id: foodId ?? null,
        meal_log_id: mealLogId ?? null,
        food_name: foodName,
        calories: calories ?? 0,
        protein_g: proteinG ?? 0,
        fat_g: fatG ?? 0,
        net_carbs_g: netCarbsG ?? 0,
        rating,
        note: note.trim() || null,
      })
      setSaved(true)
      onRated?.()
      window.setTimeout(() => {
        setOpen(false)
        setSaved(false)
      }, 700)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button
          type="button"
          variant="outline"
          size={compact ? "sm" : "sm"}
          className={cn("h-8 gap-1.5 px-2.5", compact && "h-7 px-2 text-xs")}
        >
          <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-500" />
          {compact ? "Rate" : "Đánh giá"}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Đánh giá món ăn</DialogTitle>
          <DialogDescription className="line-clamp-2">{foodName}</DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="rounded-lg border bg-secondary/30 p-3 text-sm">
            <div className="font-medium">{Math.round(calories ?? 0)} kcal</div>
            <div className="mt-1 flex flex-wrap gap-2 text-xs text-muted-foreground">
              <span>P {Math.round(proteinG ?? 0)}g</span>
              <span>C {Math.round(netCarbsG ?? 0)}g</span>
              <span>F {Math.round(fatG ?? 0)}g</span>
            </div>
          </div>

          <div>
            <div className="mb-2 text-sm font-medium">Mức đánh giá</div>
            <div className="flex gap-1">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setRating(value)}
                  className="rounded-md p-1.5 hover:bg-amber-50"
                  aria-label={`${value} sao`}
                >
                  <Star
                    className={cn(
                      "h-8 w-8",
                      value <= rating ? "fill-amber-400 text-amber-500" : "text-muted-foreground/35",
                    )}
                  />
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium" htmlFor="rating-note">Ghi chú</label>
            <textarea
              id="rating-note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Ngon, dễ ăn, no lâu..."
              className="min-h-[88px] w-full rounded-md border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-ring"
            />
          </div>

          <Button className="w-full" onClick={submit} disabled={saving}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Star className="h-4 w-4" />}
            {saved ? "Đã lưu đánh giá" : "Lưu đánh giá"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
