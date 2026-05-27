"use client"
import { useEffect, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useAuth } from "@/lib/auth-store"
import { ChatFab } from "@/components/chat-fab"
import { NUTRITION_DAY_CHANGED_EVENT, dashboard, users, type DailyHealthScoreOut, type UserOut } from "@/lib/api"
import { AppShell } from "@/components/app-shell"
import { MedicalDisclaimer } from "@/components/medical-disclaimer"
import { LayoutDashboard, Utensils, Compass, User, CalendarDays, TrendingUp, ShieldCheck } from "lucide-react"

const NAV = [
  { href: "/dashboard", label: "Trang chủ", icon: LayoutDashboard },
  { href: "/meals", label: "Nhật ký", icon: Utensils },
  { href: "/discover", label: "Khám phá", icon: Compass },
  { href: "/weekly-menu", label: "Thực đơn", icon: CalendarDays },
  { href: "/profile", label: "Hồ sơ", icon: User },
]

export default function UserLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const accessToken = useAuth((s) => s.accessToken)
  const clear = useAuth((s) => s.clear)
  const hasHydrated = useAuth((s) => s._hasHydrated)
  const [me, setMe] = useState<UserOut | null>(null)
  const [healthScore, setHealthScore] = useState<DailyHealthScoreOut | null>(null)

  useEffect(() => {
    if (accessToken) users.me(accessToken).then(setMe).catch(() => {})
  }, [accessToken])

  useEffect(() => {
    if (!accessToken) return
    let cancelled = false
    const refreshHealthScore = () => {
      dashboard.healthScore(accessToken)
        .then((value) => {
          if (!cancelled) setHealthScore(value)
        })
        .catch(() => {
          if (!cancelled) setHealthScore(null)
        })
    }
    refreshHealthScore()
    window.addEventListener(NUTRITION_DAY_CHANGED_EVENT, refreshHealthScore)
    window.addEventListener("focus", refreshHealthScore)
    return () => {
      cancelled = true
      window.removeEventListener(NUTRITION_DAY_CHANGED_EVENT, refreshHealthScore)
      window.removeEventListener("focus", refreshHealthScore)
    }
  }, [accessToken])

  useEffect(() => {
    // Chỉ redirect sau khi hydration xong (tránh false-negative khi reload)
    if (hasHydrated && !accessToken) router.push("/login")
  }, [hasHydrated, accessToken, router])

  if (!hasHydrated) {
    return (
      <div className="grid min-h-screen place-items-center text-muted-foreground">
        <div className="flex items-center gap-2">
          <span className="h-4 w-4 animate-pulse rounded-full bg-primary" />
          Đang khôi phục phiên…
        </div>
      </div>
    )
  }
  if (!accessToken) return null

  return (
    <AppShell
      nav={NAV}
      title="Nutrition Platform"
      eyebrow="HUPH"
      userLabel={me?.full_name || me?.email}
      healthScore={healthScore}
      onLogout={() => { clear(); router.push("/") }}
      rightAction={me?.role === "admin" ? (
        <Link href="/admin/dashboard" className="hidden items-center gap-2 rounded-lg border border-accent/30 bg-accent/15 px-3 py-2 text-sm font-medium text-primary hover:bg-accent/25 md:flex">
          <ShieldCheck className="h-4 w-4" /> Admin
        </Link>
      ) : null}
      footer="© 2026 Trường Đại học Y tế Công cộng · Nutrition Platform"
    >
      {children}
      <MedicalDisclaimer className="mt-6" />
      <ChatFab />
    </AppShell>
  )
}
