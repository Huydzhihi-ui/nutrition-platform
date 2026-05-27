"use client"
import { useEffect, useRef, useState } from "react"
import { Input } from "@/components/ui/input"
import { Loader2, Search, X } from "lucide-react"
import { foods, type AutocompleteItem } from "@/lib/api"

interface FoodSearchComboboxProps {
  token: string
  value: string
  onValueChange: (text: string) => void
  onSelect: (item: AutocompleteItem) => void
  onClear?: () => void
  placeholder?: string
  className?: string
  disabled?: boolean
}

export function FoodSearchCombobox({
  token,
  value,
  onValueChange,
  onSelect,
  onClear,
  placeholder = "Gõ tên món (ví dụ: ức gà, com trang, chicken...)",
  className,
  disabled,
}: FoodSearchComboboxProps) {
  const [items, setItems] = useState<AutocompleteItem[]>([])
  const [loading, setLoading] = useState(false)
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState(false)
  const debounceRef = useRef<NodeJS.Timeout>()
  const containerRef = useRef<HTMLDivElement>(null)

  function handleChange(v: string) {
    setSelected(false)
    onValueChange(v)
    clearTimeout(debounceRef.current)

    if (v.length < 2) {
      setItems([])
      setOpen(false)
      return
    }

    debounceRef.current = setTimeout(async () => {
      setLoading(true)
      try {
        const results = await foods.autocomplete(token, v, 8)
        setItems(results)
        setOpen(results.length > 0)
      } catch {
        setItems([])
      } finally {
        setLoading(false)
      }
    }, 280)
  }

  function handleSelect(item: AutocompleteItem) {
    setSelected(true)
    onValueChange(item.food_name)
    onSelect(item)
    setOpen(false)
    setItems([])
  }

  function handleClear() {
    setSelected(false)
    onValueChange("")
    setItems([])
    setOpen(false)
    onClear?.()
  }

  // Close dropdown on outside click
  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener("mousedown", onClickOutside)
    return () => document.removeEventListener("mousedown", onClickOutside)
  }, [])

  return (
    <div ref={containerRef} className={`relative ${className ?? ""}`}>
      <div className="relative">
        <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
        <Input
          value={value}
          onChange={(e) => handleChange(e.target.value)}
          onFocus={() => items.length > 0 && setOpen(true)}
          placeholder={placeholder}
          disabled={disabled}
          className={`pl-8 ${value ? "pr-8" : ""}`}
        />
        {loading && (
          <Loader2 className="absolute right-2.5 top-1/2 -translate-y-1/2 h-4 w-4 animate-spin text-muted-foreground" />
        )}
        {!loading && value && (
          <button
            type="button"
            onClick={handleClear}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground hover:text-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {open && items.length > 0 && (
        <ul className="absolute z-50 mt-1 w-full rounded-md border bg-popover shadow-md max-h-60 overflow-auto">
          {items.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onMouseDown={(e) => { e.preventDefault(); handleSelect(item) }}
                className="w-full px-3 py-2 text-left hover:bg-accent flex items-baseline justify-between gap-3 group"
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium truncate">{item.food_name}</div>
                  {item.food_name_en && item.food_name_en !== item.food_name && (
                    <div className="text-xs text-muted-foreground truncate">{item.food_name_en}</div>
                  )}
                </div>
                {item.calories != null && (
                  <span className="text-xs text-muted-foreground shrink-0 tabular-nums">
                    {item.calories.toFixed(0)} kcal
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
