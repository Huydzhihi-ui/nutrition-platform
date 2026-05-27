"use client"
import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Server, RefreshCw, Loader2, Terminal, FileText } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { adminSystem, type ServiceStatus } from "@/lib/api"

const SERVICES = ["backend", "frontend", "ml-worker", "postgres", "kafka", "debezium", "zookeeper", "kafka-ui", "pgadmin"]

export default function AdminSystemPage() {
  const token = useAuth((s) => s.accessToken)!
  const [services, setServices] = useState<ServiceStatus[]>([])
  const [loading, setLoading] = useState(true)
  const [logService, setLogService] = useState<string>("backend")
  const [logs, setLogs] = useState<string>("")
  const [loadingLogs, setLoadingLogs] = useState(false)
  const [logsError, setLogsError] = useState<string | null>(null)

  async function refreshServices() {
    setLoading(true)
    try { setServices(await adminSystem.services(token)) }
    catch { setServices([]) }
    finally { setLoading(false) }
  }
  useEffect(() => { refreshServices() }, [token])

  async function fetchLogs(service = logService) {
    setLogService(service)
    setLoadingLogs(true); setLogsError(null)
    try {
      const r = await adminSystem.logs(token, service, 100)
      setLogs(r.log)
    } catch (e: any) {
      setLogsError(e?.message || "Lỗi")
      setLogs("")
    } finally { setLoadingLogs(false) }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary">Hệ thống</h1>
          <p className="text-muted-foreground">Services health · Container logs viewer</p>
        </div>
        <Button variant="outline" onClick={refreshServices}>
          <RefreshCw className="h-4 w-4" />
        </Button>
      </div>

      {/* Services health */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Server className="h-5 w-5 text-primary" /> Services Health</CardTitle>
          <CardDescription>Probe HTTP/TCP từ trong Docker network</CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="text-muted-foreground"><Loader2 className="inline h-4 w-4 animate-spin" /> Đang probe…</div>
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {services.map((s) => (
                <div key={s.container} className={`rounded-lg border p-4 ${s.healthy ? "border-primary/30 bg-primary/5" : "border-destructive/30 bg-destructive/5"}`}>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{s.name}</span>
                    <span className={`text-2xl ${s.healthy ? "text-primary" : "text-destructive"}`}>●</span>
                  </div>
                  <div className="mt-1 font-mono text-xs text-muted-foreground">{s.container}</div>
                  <div className="mt-2 text-xs">
                    <span className={s.healthy ? "text-primary" : "text-destructive"}>
                      {s.healthy ? "✓ Healthy" : "✗ " + s.detail}
                    </span>
                  </div>
                  {s.url && (
                    <div className="mt-1 truncate text-[10px] text-muted-foreground">{s.url}</div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Logs viewer */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Terminal className="h-5 w-5 text-accent" /> Container Logs</CardTitle>
          <CardDescription>Tail 100 dòng gần nhất từ các container Docker local.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="mb-3 flex flex-wrap gap-2">
            {SERVICES.map((s) => (
              <Button
                key={s} size="sm"
                variant={logService === s ? "default" : "outline"}
                onClick={() => fetchLogs(s)}
              >
                {s}
              </Button>
            ))}
            <Button size="sm" onClick={() => fetchLogs()} disabled={loadingLogs}>
              {loadingLogs ? <Loader2 className="h-3 w-3 animate-spin" /> : <FileText className="h-3 w-3" />}
              Tail
            </Button>
          </div>

          {logsError && (
            <div className="mb-2 rounded bg-amber-50 p-3 text-sm text-amber-800">
              <strong>⚠</strong> {logsError}
            </div>
          )}

          <pre className="max-h-[500px] overflow-auto rounded-md bg-[#1e1e1e] p-3 font-mono text-xs text-green-300">
            {logs || "(Chưa có log — click 'Tail' để load)"}
          </pre>
        </CardContent>
      </Card>
    </div>
  )
}
