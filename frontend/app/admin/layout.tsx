"use client"
import { useEffect, useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useAuth } from "@/lib/auth-store"
import { users, type UserOut } from "@/lib/api"
import { AppShell } from "@/components/app-shell"
import {
  Database, Activity, Cpu, ArrowLeft, Shield,
  Users as UsersIcon, Layers,
} from "lucide-react"

const NAV = [
  { href: "/admin/dashboard", label: "Tổng quan", icon: Shield },
  { href: "/admin/database", label: "Database", icon: Database },
  { href: "/admin/cdc", label: "CDC Monitor", icon: Activity },
  { href: "/admin/ml", label: "ML Worker", icon: Cpu },
  { href: "/admin/users", label: "Người dùng", icon: UsersIcon },
  { href: "/admin/system", label: "Hệ thống", icon: Layers },
]

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const accessToken = useAuth((s) => s.accessToken)
  const email = useAuth((s) => s.email)
  const clear = useAuth((s) => s.clear)
  const hasHydrated = useAuth((s) => s._hasHydrated)
  const [me, setMe] = useState<UserOut | null>(null)

  useEffect(() => {
    if (!hasHydrated) return  // chờ hydration
    if (!accessToken) { router.push("/login"); return }
    users.me(accessToken).then((u) => {
      setMe(u)
      if (u.role !== "admin") {
        router.push("/dashboard")
      }
    }).catch(() => router.push("/login"))
  }, [hasHydrated, accessToken, router])

  if (!hasHydrated || !accessToken || !me || me.role !== "admin") {
    return (
      <div className="grid min-h-screen place-items-center text-muted-foreground">
        <div className="flex items-center gap-2">
          <Shield className="h-5 w-5 animate-pulse" /> Đang kiểm tra quyền…
        </div>
      </div>
    )
  }

  return (
    <AppShell
      nav={NAV}
      title="Nutrition Platform"
      eyebrow="HUPH Admin"
      userLabel={me.full_name || email}
      isAdmin
      onLogout={() => { clear(); router.push("/") }}
      rightAction={(
        <Link href="/dashboard" className="hidden items-center gap-2 rounded-lg border border-accent/30 bg-accent/15 px-3 py-2 text-sm font-medium text-primary hover:bg-accent/25 md:flex">
          <ArrowLeft className="h-4 w-4" /> User view
        </Link>
      )}
      footer="© 2026 HUPH · Admin Control Center"
    >
      {children}
    </AppShell>
  )
}
