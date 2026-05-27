"use client"

import Image from "next/image"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useEffect, useMemo, useState } from "react"
import { Bell, LogOut, PanelLeftClose, PanelLeftOpen, Search, ShieldCheck, UserCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { type DailyHealthScoreOut } from "@/lib/api"
import { cn } from "@/lib/utils"

export interface ShellNavItem {
  href: string
  label: string
  icon: React.ElementType
}

interface AppShellProps {
  children: React.ReactNode
  nav: ShellNavItem[]
  title: string
  eyebrow: string
  userLabel?: string | null
  isAdmin?: boolean
  healthScore?: DailyHealthScoreOut | null
  onLogout: () => void
  rightAction?: React.ReactNode
  footer?: string
}

export function AppShell({
  children, nav, title, eyebrow, userLabel, isAdmin, healthScore, onLogout, rightAction, footer,
}: AppShellProps) {
  const pathname = usePathname()
  const router = useRouter()
  const [collapsed, setCollapsed] = useState(false)
  const [healthInfoOpen, setHealthInfoOpen] = useState(false)

  useEffect(() => {
    const saved = localStorage.getItem("nutrition-sidebar-collapsed")
    if (saved) setCollapsed(saved === "1")
  }, [])

  function toggleCollapsed() {
    setCollapsed((next) => {
      localStorage.setItem("nutrition-sidebar-collapsed", next ? "0" : "1")
      return !next
    })
  }

  const activeItem = useMemo(
    () => nav.find((item) => pathname?.startsWith(item.href)) ?? nav[0],
    [nav, pathname],
  )

  const today = new Date().toLocaleDateString("vi-VN", {
    weekday: "short", day: "2-digit", month: "2-digit", year: "numeric",
  })
  const healthPercent = Math.max(0, Math.min(100, healthScore?.score ?? 0))
  const healthLabel = healthScore?.label ?? "Chưa đủ dữ liệu"

  return (
    <div className="min-h-screen bg-transparent">
      <aside
        className={cn(
          "print-shell-hidden fixed inset-y-0 left-0 z-40 hidden bg-[#003d2f] text-white shadow-2xl shadow-primary-dark/25 transition-all duration-300 lg:flex lg:flex-col",
          collapsed ? "w-[84px]" : "w-[238px]",
        )}
      >
        <div className="flex h-24 items-center gap-3 px-7">
          <div className="relative h-11 w-11 shrink-0 overflow-hidden rounded-full bg-white p-1 shadow-sm ring-1 ring-white/30">
            <Image
              src="/huph-school-logo.png"
              alt="Logo Trường Đại học Y tế Công cộng"
              fill
              sizes="44px"
              className="object-contain p-0.5"
              priority
            />
          </div>
          {!collapsed && (
            <div className="min-w-0 leading-tight">
              <div className="truncate text-xl font-bold leading-6">Nutrition</div>
              <div className="truncate text-xl font-bold leading-6">Platform</div>
            </div>
          )}
        </div>

        <nav className="flex-1 space-y-3 px-4 py-4">
          {nav.map((item) => {
            const Icon = item.icon
            const active = pathname?.startsWith(item.href)
            return (
              <Link
                key={item.href}
                href={item.href}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "group flex h-12 items-center gap-3 rounded-lg px-4 text-base font-medium text-white/85 transition-all hover:bg-white/10 hover:text-white",
                  active && "bg-white/16 text-white shadow-lg shadow-black/10 hover:bg-white/18",
                  collapsed && "justify-center px-0",
                )}
              >
                <Icon className="h-5 w-5 shrink-0" />
                {!collapsed && <span>{item.label}</span>}
              </Link>
            )
          })}
        </nav>

        {!collapsed && !isAdmin && (
          <div className="mx-5 mb-4 rounded-lg border border-white/20 bg-white/8 p-4 shadow-inner">
            <div className="flex items-center justify-between text-xs text-white/75">
              <span>Điểm theo dõi</span>
              <button
                type="button"
                onClick={() => setHealthInfoOpen(true)}
                className="grid h-5 w-5 place-items-center rounded-full border border-white/35 text-[11px] hover:bg-white/15"
                aria-label="Thông tin điểm theo dõi"
              >
                ?
              </button>
            </div>
            <div className="mt-3 flex items-end gap-1">
              <span className="text-3xl font-bold">{healthScore?.score ?? "—"}</span>
              <span className="mb-1 text-sm text-white/75">/100</span>
            </div>
            <div className="mt-1 text-sm text-lime-300">{healthLabel}</div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/18">
              <div className="h-full rounded-full bg-lime-300 transition-all" style={{ width: `${healthPercent}%` }} />
            </div>
          </div>
        )}

        <div className="border-t border-white/10 p-3">
          <button
            onClick={toggleCollapsed}
            className={cn(
              "flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm text-white/65 hover:bg-white/10 hover:text-white",
              collapsed && "justify-center px-0",
            )}
          >
            {collapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
            {!collapsed && <span>Thu gọn</span>}
          </button>
        </div>
      </aside>

      <div className={cn("app-shell-body transition-all duration-300 lg:pl-[238px]", collapsed && "lg:pl-[84px]")}>
        <header className="print-shell-hidden sticky top-0 z-30 border-b border-border/60 bg-background/88 backdrop-blur-xl">
          <div className="flex h-[86px] items-center gap-4 px-5 md:px-8">
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">
                {isAdmin && <ShieldCheck className="h-3.5 w-3.5 text-accent" />}
                {isAdmin ? activeItem?.label ?? "Admin" : "Ứng dụng theo dõi dinh dưỡng"}
              </div>
              <h1 className="truncate text-xl font-semibold text-foreground md:text-2xl">{isAdmin ? "Admin Control Center" : `Chào buổi sáng, ${userLabel?.split(" ").slice(-1)[0] || "bạn"}!`}</h1>
            </div>

            <div className="ml-auto hidden w-[320px] items-center gap-2 rounded-lg border bg-white px-3 py-2 shadow-sm md:flex">
              <Search className="h-4 w-4 text-muted-foreground" />
              <Input
                className="h-7 border-0 bg-transparent px-0 shadow-none focus-visible:ring-0"
                placeholder="Tìm món ăn, chức năng, báo cáo..."
                onKeyDown={(e) => {
                  if (e.key === "Enter") router.push("/meals")
                }}
              />
            </div>

            <div className="hidden items-center gap-2 rounded-lg border bg-white px-3 py-2 text-sm text-foreground shadow-sm md:flex">
              {today}
            </div>

            {rightAction}

            <button className="grid h-10 w-10 place-items-center rounded-lg border bg-white text-muted-foreground shadow-sm hover:text-primary" title="Thông báo">
              <Bell className="h-4 w-4" />
            </button>

            <Link
              href={isAdmin ? "/admin/users" : "/profile"}
              className="flex h-10 items-center gap-2 rounded-full border bg-white px-2.5 shadow-sm hover:border-accent"
              title={userLabel ?? "Hồ sơ"}
            >
              <div className="grid h-8 w-8 place-items-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
                {userLabel ? userLabel.trim().charAt(0).toUpperCase() : <UserCircle className="h-4 w-4" />}
              </div>
              <span className="hidden max-w-[120px] truncate text-sm font-medium md:inline">{userLabel ?? "User"}</span>
            </Link>

            <Button variant="ghost" size="icon" onClick={onLogout} title="Đăng xuất">
              <LogOut className="h-4 w-4" />
            </Button>
          </div>

          <div className="flex gap-2 overflow-x-auto px-4 pb-3 lg:hidden">
            {nav.map((item) => {
              const Icon = item.icon
              const active = pathname?.startsWith(item.href)
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "flex shrink-0 items-center gap-2 rounded-lg border bg-white/75 px-3 py-2 text-xs font-medium text-muted-foreground",
                    active && "border-accent bg-accent/15 text-primary",
                  )}
                >
                  <Icon className="h-4 w-4" /> {item.label}
                </Link>
              )
            })}
          </div>
        </header>

        <main className="app-shell-main px-5 py-6 md:px-8">
          <div className="mx-auto max-w-[1440px]">
            {children}
          </div>
        </main>

        <footer className="print-shell-hidden px-4 pb-6 text-center text-xs text-muted-foreground md:px-8">
          {footer ?? "© 2026 HUPH · Nutrition Platform"}
        </footer>
      </div>

      <Dialog open={healthInfoOpen} onOpenChange={setHealthInfoOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Điểm theo dõi dinh dưỡng hôm nay</DialogTitle>
            <DialogDescription>
              Điểm nội bộ cập nhật khi nhật ký bữa ăn hoặc mục tiêu calo ngày thay đổi. Đây là chỉ báo theo dõi của ứng dụng, không phải chỉ số chẩn đoán hoặc khuyến cáo y khoa.
            </DialogDescription>
          </DialogHeader>
          {healthScore ? (
            <>
              <div className="rounded-lg border bg-primary/5 p-4">
                <div className="flex items-end gap-1 text-primary">
                  <span className="text-4xl font-bold">{healthScore.score}</span>
                  <span className="mb-1 text-sm">/100</span>
                  <span className="mb-1 ml-auto font-semibold">{healthScore.label}</span>
                </div>
                <div className="mt-2 text-xs text-muted-foreground">
                  {healthScore.consumed_cal.toFixed(0)}/{healthScore.target_cal.toFixed(0)} kcal · {healthScore.log_count} món đã ghi
                </div>
              </div>
              <div className="space-y-3 text-sm">
                {healthScore.components.map((item) => (
                  <ScoreLine
                    key={item.key}
                    label={`${item.label} · ${item.score.toFixed(1)}/${item.max_score.toFixed(0)}`}
                    text={item.detail}
                  />
                ))}
              </div>
            </>
          ) : (
            <div className="rounded-lg border bg-secondary/40 p-3 text-sm text-muted-foreground">
              Chưa đủ dữ liệu hồ sơ để tính điểm theo dõi có mục tiêu calo.
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function ScoreLine({ label, text }: { label: string; text: string }) {
  return (
    <div className="rounded-lg border bg-white/70 p-3">
      <div className="font-semibold text-primary">{label}</div>
      <div className="mt-1 text-muted-foreground">{text}</div>
    </div>
  )
}
