"use client"
import { useEffect, useState } from "react"
import Link from "next/link"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Database, Activity, Cpu, ArrowRight, RefreshCw, Server } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { adminDb, adminCdc, type TableInfo, type CDCEvent } from "@/lib/api"

export default function AdminDashboardPage() {
  const token = useAuth((s) => s.accessToken)!
  const [tables, setTables] = useState<TableInfo[]>([])
  const [events, setEvents] = useState<CDCEvent[]>([])
  const [counters, setCounters] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)

  async function refresh() {
    setLoading(true)
    try {
      const [t, e, c] = await Promise.all([
        adminDb.listTables(token),
        adminCdc.events(token, 10),
        adminCdc.counters(token),
      ])
      setTables(t); setEvents(e.events); setCounters(c)
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { refresh() }, [token])

  const totalRows = tables.reduce((sum, t) => sum + t.row_count, 0)

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary">Admin Dashboard</h1>
          <p className="text-muted-foreground">Quản lý hệ thống · CDC pipeline · Database</p>
        </div>
        <Button variant="outline" onClick={refresh} disabled={loading}>
          <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} /> Refresh
        </Button>
      </div>

      {/* KPI cards */}
      <div className="grid gap-4 md:grid-cols-4">
        <KPI icon={<Database />} label="Tables" value={tables.length.toString()} hint="13 user + 1 alembic" />
        <KPI icon={<Server />} label="Total rows" value={totalRows.toLocaleString()} hint="Tổng cộng tất cả bảng" />
        <KPI icon={<Activity />} label="CDC events" value={(counters.total ?? 0).toLocaleString()} hint="Từ khi backend boot" />
        <KPI icon={<Cpu />} label="ML Worker" value="Ready" hint="35,100 foods trained" />
      </div>

      {/* Quick links */}
      <div className="grid gap-4 md:grid-cols-3">
        <QuickLink href="/admin/database" icon={<Database />} title="Database Manager"
          desc="Browse 13 tables, run SELECT queries, view schema." />
        <QuickLink href="/admin/cdc" icon={<Activity />} title="CDC Events"
          desc="Real-time stream Postgres → Debezium → Kafka." />
        <QuickLink href="/admin/ml" icon={<Cpu />} title="ML Operations"
          desc="Retrain KMeans++, NutriScore, category models and view metrics." />
      </div>

      {/* Recent CDC events */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-accent" /> CDC Events gần nhất
          </CardTitle>
          <CardDescription>Stream từ Kafka topics nutrition.public.*</CardDescription>
        </CardHeader>
        <CardContent>
          {events.length === 0 ? (
            <p className="text-sm text-muted-foreground">Chưa có event nào.</p>
          ) : (
            <div className="overflow-hidden rounded border">
              <table className="w-full text-sm">
                <thead className="bg-secondary text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 text-left">Topic</th>
                    <th className="px-3 py-2 text-left">Op</th>
                    <th className="px-3 py-2 text-left">Time</th>
                    <th className="px-3 py-2 text-left">Payload</th>
                  </tr>
                </thead>
                <tbody className="divide-y bg-card">
                  {events.slice().reverse().map((e, i) => (
                    <tr key={i} className="hover:bg-accent/5">
                      <td className="px-3 py-2 font-mono text-xs">{e.topic.replace("nutrition.public.", "")}</td>
                      <td className="px-3 py-2">
                        <OpBadge op={e.op} />
                      </td>
                      <td className="px-3 py-2 text-xs text-muted-foreground">
                        {new Date(e.received_at).toLocaleTimeString("vi-VN")}
                      </td>
                      <td className="px-3 py-2 text-xs text-muted-foreground">
                        {Object.keys(e.payload).slice(0, 4).map((k) =>
                          typeof e.payload[k] === "object" ? null : (
                            <span key={k} className="mr-2">
                              <span className="text-foreground/70">{k}=</span>
                              <span className="font-mono">{String(e.payload[k]).slice(0, 30)}</span>
                            </span>
                          ),
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Table summary */}
      <Card>
        <CardHeader>
          <CardTitle>Tables overview</CardTitle>
          <Link href="/admin/database" className="text-sm text-accent hover:underline">
            Vào DB Manager →
          </Link>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-3">
            {tables.map((t) => (
              <Link key={t.name} href={`/admin/database?table=${t.name}`}
                className="flex items-center justify-between rounded border bg-card p-3 hover:border-accent">
                <div>
                  <div className="font-mono text-sm font-medium">{t.name}</div>
                  <div className="text-xs text-muted-foreground">{t.size_pretty}</div>
                </div>
                <div className="text-right">
                  <div className="text-lg font-bold text-primary">{t.row_count.toLocaleString()}</div>
                  <div className="text-[10px] uppercase tracking-wider text-muted-foreground">rows</div>
                </div>
              </Link>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function KPI({ icon, label, value, hint }: { icon: React.ReactNode; label: string; value: string; hint: string }) {
  return (
    <Card>
      <CardContent className="pt-6">
        <div className="flex items-center justify-between">
          <span className="text-xs uppercase tracking-wider text-muted-foreground">{label}</span>
          <span className="text-primary">{icon}</span>
        </div>
        <div className="mt-2 text-3xl font-bold">{value}</div>
        <div className="text-xs text-muted-foreground">{hint}</div>
      </CardContent>
    </Card>
  )
}

function QuickLink({ href, icon, title, desc }: { href: string; icon: React.ReactNode; title: string; desc: string }) {
  return (
    <Link href={href}>
      <Card className="h-full transition-all hover:-translate-y-1 hover:border-accent hover:shadow-md">
        <CardContent className="flex h-full flex-col p-6">
          <div className="inline-flex h-10 w-10 items-center justify-center rounded-md bg-primary text-white">
            {icon}
          </div>
          <h3 className="mt-4 font-semibold">{title}</h3>
          <p className="mt-2 flex-1 text-sm text-muted-foreground">{desc}</p>
          <div className="mt-3 flex items-center text-sm font-medium text-accent">
            Mở <ArrowRight className="ml-1 h-3 w-3" />
          </div>
        </CardContent>
      </Card>
    </Link>
  )
}

function OpBadge({ op }: { op: string }) {
  const map: Record<string, { color: string; label: string }> = {
    c: { color: "bg-green-100 text-green-800", label: "CREATE" },
    u: { color: "bg-blue-100 text-blue-800", label: "UPDATE" },
    d: { color: "bg-red-100 text-red-800", label: "DELETE" },
    r: { color: "bg-amber-100 text-amber-800", label: "READ (snapshot)" },
  }
  const m = map[op] || { color: "bg-gray-100 text-gray-800", label: op.toUpperCase() }
  return <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${m.color}`}>{m.label}</span>
}
