"use client"
import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Activity, RefreshCw, Loader2, Database } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { adminCdc, type CDCEvent } from "@/lib/api"

export default function CDCMonitorPage() {
  const token = useAuth((s) => s.accessToken)!
  const [events, setEvents] = useState<CDCEvent[]>([])
  const [counters, setCounters] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(false)
  const [autoRefresh, setAutoRefresh] = useState(false)

  async function refresh() {
    setLoading(true)
    try {
      const [e, c] = await Promise.all([
        adminCdc.events(token, 50),
        adminCdc.counters(token),
      ])
      setEvents(e.events.slice().reverse())
      setCounters(c)
    } finally { setLoading(false) }
  }
  useEffect(() => { refresh() }, [token])

  // Auto refresh mỗi 3s khi bật
  useEffect(() => {
    if (!autoRefresh) return
    const interval = setInterval(refresh, 3000)
    return () => clearInterval(interval)
  }, [autoRefresh])

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary">CDC Monitor</h1>
          <p className="text-muted-foreground">Live stream events từ Postgres → Debezium → Kafka</p>
        </div>
        <div className="flex gap-2">
          <Button
            variant={autoRefresh ? "default" : "outline"}
            onClick={() => setAutoRefresh(!autoRefresh)}
          >
            <Activity className="h-4 w-4" /> Auto-refresh {autoRefresh ? "ON" : "OFF"}
          </Button>
          <Button variant="outline" onClick={refresh} disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
          </Button>
        </div>
      </div>

      {/* Counters */}
      <div className="grid gap-3 md:grid-cols-4">
        <CounterCard label="Total events" value={counters.total ?? 0} highlight />
        <CounterCard label="meal_logs" value={counters["nutrition.public.meal_logs"] ?? 0} />
        <CounterCard label="foods" value={counters["nutrition.public.foods"] ?? 0} />
        <CounterCard label="user_profiles" value={counters["nutrition.public.user_profiles"] ?? 0} />
      </div>
      <div className="grid gap-3 md:grid-cols-4">
        <OpCounter op="c" label="CREATE" value={counters.op_c ?? 0} color="bg-green-100 text-green-800" />
        <OpCounter op="u" label="UPDATE" value={counters.op_u ?? 0} color="bg-blue-100 text-blue-800" />
        <OpCounter op="d" label="DELETE" value={counters.op_d ?? 0} color="bg-red-100 text-red-800" />
        <OpCounter op="r" label="READ (snapshot)" value={counters.op_r ?? 0} color="bg-amber-100 text-amber-800" />
      </div>

      {/* Live event stream */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-accent" /> Last 50 events
          </CardTitle>
          <CardDescription>
            Events stream theo thời gian thực. Bật Auto-refresh để xem live.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {events.length === 0 ? (
            <p className="text-sm text-muted-foreground">Chưa có event nào.</p>
          ) : (
            <div className="overflow-auto rounded-md border max-h-[500px]">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-secondary text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 text-left">Time</th>
                    <th className="px-3 py-2 text-left">Topic</th>
                    <th className="px-3 py-2 text-left">Op</th>
                    <th className="px-3 py-2 text-left">Payload preview</th>
                  </tr>
                </thead>
                <tbody className="divide-y bg-card">
                  {events.map((e, i) => (
                    <tr key={i} className="hover:bg-accent/5">
                      <td className="whitespace-nowrap px-3 py-2 text-xs text-muted-foreground">
                        {new Date(e.received_at).toLocaleTimeString("vi-VN")}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">
                        {e.topic.replace("nutrition.public.", "")}
                      </td>
                      <td className="px-3 py-2"><OpBadge op={e.op} /></td>
                      <td className="px-3 py-2 text-xs text-muted-foreground">
                        {Object.entries(e.payload).slice(0, 5).filter(([_, v]) =>
                          typeof v !== "object" && v !== null
                        ).map(([k, v]) => (
                          <span key={k} className="mr-2">
                            <span className="text-foreground/70">{k}=</span>
                            <span className="font-mono">{String(v).slice(0, 25)}</span>
                          </span>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function CounterCard({ label, value, highlight }: { label: string; value: number; highlight?: boolean }) {
  return (
    <Card className={highlight ? "border-accent" : ""}>
      <CardContent className="pt-6">
        <div className="text-xs uppercase tracking-wider text-muted-foreground">{label}</div>
        <div className={`mt-2 text-2xl font-bold ${highlight ? "text-primary" : ""}`}>
          {value.toLocaleString()}
        </div>
      </CardContent>
    </Card>
  )
}

function OpCounter({ op, label, value, color }: { op: string; label: string; value: number; color: string }) {
  return (
    <div className="rounded-md border bg-card p-3">
      <div className="flex items-center justify-between">
        <span className={`rounded px-2 py-0.5 text-[10px] font-semibold ${color}`}>{label}</span>
        <span className="font-mono text-xs text-muted-foreground">op_{op}</span>
      </div>
      <div className="mt-2 text-xl font-bold">{value.toLocaleString()}</div>
    </div>
  )
}

function OpBadge({ op }: { op: string }) {
  const map: Record<string, { color: string; label: string }> = {
    c: { color: "bg-green-100 text-green-800", label: "CREATE" },
    u: { color: "bg-blue-100 text-blue-800", label: "UPDATE" },
    d: { color: "bg-red-100 text-red-800", label: "DELETE" },
    r: { color: "bg-amber-100 text-amber-800", label: "READ" },
  }
  const m = map[op] || { color: "bg-gray-100 text-gray-800", label: op.toUpperCase() }
  return <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${m.color}`}>{m.label}</span>
}
