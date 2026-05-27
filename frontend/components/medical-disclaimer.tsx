import { AlertTriangle } from "lucide-react"
import { cn } from "@/lib/utils"

export function MedicalDisclaimer({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <div className={cn(
      "rounded-lg border border-amber-200 bg-amber-50/80 text-amber-950",
      compact ? "px-3 py-2 text-xs" : "p-4 text-sm",
      className,
    )}>
      <div className="flex items-start gap-2">
        <AlertTriangle className={cn("mt-0.5 shrink-0", compact ? "h-3.5 w-3.5" : "h-4 w-4")} />
        <p className="leading-relaxed">
          Ứng dụng hỗ trợ ghi nhận và tổng hợp dữ liệu dinh dưỡng. Các gợi ý, ước tính và điểm theo dõi không phải chẩn đoán,
          đơn điều trị hoặc tư vấn y khoa cá nhân hóa; cần đối chiếu chuyên môn khi dùng cho quyết định sức khỏe.
        </p>
      </div>
    </div>
  )
}
