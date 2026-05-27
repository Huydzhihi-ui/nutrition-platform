import { cn } from "@/lib/utils"

export type SourceKind = "manual" | "food-db" | "ai" | "standard"

const SOURCE_STYLE: Record<SourceKind, { label: string; className: string }> = {
  manual: { label: "Dữ liệu nhập tay", className: "border-slate-200 bg-slate-50 text-slate-700" },
  "food-db": { label: "Dữ liệu từ food database", className: "border-emerald-200 bg-emerald-50 text-emerald-800" },
  ai: { label: "Ước tính AI", className: "border-violet-200 bg-violet-50 text-violet-800" },
  standard: { label: "Chỉ số theo chuẩn đối chiếu", className: "border-cyan-200 bg-cyan-50 text-cyan-900" },
}

export function SourceBadge({ kind, className }: { kind: SourceKind; className?: string }) {
  const source = SOURCE_STYLE[kind]
  return (
    <span className={cn("inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-semibold leading-4", source.className, className)}>
      {source.label}
    </span>
  )
}
