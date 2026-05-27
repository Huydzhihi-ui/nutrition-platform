"use client"
import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Cpu, RefreshCw, Loader2, Play, Brain, Sparkles, Award, DatabaseZap } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { adminML, adminQuality, type DataQualityOut, type MLHealth } from "@/lib/api"

export default function MLOpsPage() {
  const token = useAuth((s) => s.accessToken)!
  const [health, setHealth] = useState<MLHealth | null>(null)
  const [loading, setLoading] = useState(true)
  const [retraining, setRetraining] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [quality, setQuality] = useState<DataQualityOut | null>(null)
  const [qualityLoading, setQualityLoading] = useState(false)

  async function refresh() {
    setLoading(true)
    try {
      setHealth(await adminML.health(token))
    } catch {
      setHealth(null)
    } finally { setLoading(false) }
  }
  async function loadQuality() {
    setQualityLoading(true)
    try { setQuality(await adminQuality.get(token)) } catch { } finally { setQualityLoading(false) }
  }
  useEffect(() => { refresh(); loadQuality() }, [])

  async function retrain() {
    if (!confirm("Retrain ML models? Sẽ mất ~30-60s.")) return
    setRetraining(true); setMessage(null)
    try {
      const data = await adminML.retrain(token)
      setMessage(`✓ Retrain xong: ${JSON.stringify(data.metrics).slice(0, 200)}...`)
      await refresh()
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Lỗi network"}`)
    } finally {
      setRetraining(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary">ML Worker Operations</h1>
          <p className="text-muted-foreground">Health · Metrics · Retrain</p>
        </div>
        <div className="flex gap-2">
          <Button onClick={retrain} disabled={retraining}>
            {retraining ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            Retrain
          </Button>
          <Button variant="outline" onClick={refresh}>
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {message && (
        <div className={`rounded p-3 text-sm ${message.startsWith("✓") ? "bg-primary/10 text-primary" : "bg-destructive/10 text-destructive"}`}>
          {message}
        </div>
      )}

      {/* Health */}
      <div className="grid gap-3 md:grid-cols-4">
        <StatusCard label="ML Worker" value={health?.status === "ok" ? "Online" : "Offline"}
          color={health?.status === "ok" ? "text-primary" : "text-destructive"} icon={<Cpu />} />
        <StatusCard label="Models trained" value={health?.is_trained ? "✓ Yes" : "✗ No"}
          color={health?.is_trained ? "text-primary" : "text-amber-700"} icon={<Brain />} />
        <StatusCard label="Smart Swap KMeans++" value={health?.metrics?.kmeans_inertia != null ? "✓ Ready" : "✗ No"}
          color={health?.metrics?.kmeans_inertia != null ? "text-primary" : "text-amber-700"} icon={<Sparkles />} />
        <StatusCard label="NutriScore MLP" value={health?.metrics?.nutriscore_train_acc != null ? "✓ Ready" : "✗ No"}
          color={health?.metrics?.nutriscore_train_acc != null ? "text-primary" : "text-amber-700"} icon={<Award />} />
      </div>

      {/* Data Quality Dashboard */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <DatabaseZap className="h-5 w-5 text-primary" /> Data Quality Dashboard
              </CardTitle>
              <CardDescription>
                Độ phủ dữ liệu dinh dưỡng và song ngữ trong bảng foods ({quality?.total_foods?.toLocaleString() ?? "…"} món)
              </CardDescription>
            </div>
            <Button variant="outline" size="sm" onClick={loadQuality} disabled={qualityLoading}>
              {qualityLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {quality ? (
            <div className="space-y-2">
              {quality.fields.map((f) => (
                <div key={f.field} className="flex items-center gap-3">
                  <span className="w-36 text-xs text-muted-foreground shrink-0 font-mono">{f.field}</span>
                  <div className="flex-1 h-2 rounded-full bg-muted overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${f.pct >= 80 ? "bg-emerald-500" : f.pct >= 50 ? "bg-amber-400" : "bg-red-400"}`}
                      style={{ width: `${f.pct}%` }}
                    />
                  </div>
                  <span className={`text-xs font-semibold w-12 text-right tabular-nums ${f.pct >= 80 ? "text-emerald-700" : f.pct >= 50 ? "text-amber-700" : "text-red-700"}`}>
                    {f.pct}%
                  </span>
                  <span className="text-xs text-muted-foreground w-28 text-right tabular-nums">
                    {f.missing > 0 ? `−${f.missing.toLocaleString()} thiếu` : "✓ đầy đủ"}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-sm text-muted-foreground">
              {qualityLoading ? "Đang tải..." : "Chưa tải dữ liệu chất lượng"}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Metrics */}
      {health && health.metrics && Object.keys(health.metrics).length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Training Metrics</CardTitle>
            <CardDescription>Kết quả từ lần train gần nhất</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-2">
              <MetricRow label="Foods trained on" value={health.metrics.n_foods?.toLocaleString() || "—"} />
              <MetricRow label="Train time" value={`${health.metrics.train_seconds?.toFixed(2) || "—"}s`} />
              <MetricRow label="NutriScore accuracy"
                value={health.metrics.nutriscore_train_acc != null
                  ? `${(health.metrics.nutriscore_train_acc * 100).toFixed(1)}%`
                  : "skipped"} highlight />
              <MetricRow label="Category accuracy"
                value={health.metrics.category_train_acc != null
                  ? `${(health.metrics.category_train_acc * 100).toFixed(1)}%`
                  : "—"} highlight />
              <MetricRow label="LR R² (P/F/C → Cal)" value={health.metrics.lr_r2?.toFixed(3) || "—"} />
              <MetricRow label="KMeans inertia" value={health.metrics.kmeans_inertia?.toFixed(0) || "—"} />
              <MetricRow label="NutriScore samples" value={health.metrics.nutriscore_n_samples?.toLocaleString() || "—"} />
              <MetricRow label="Category samples" value={health.metrics.category_n_samples?.toLocaleString() || "—"} />
            </div>

            {health.metrics.nutriscore_classes && (
              <div className="mt-4">
                <div className="text-xs uppercase tracking-wider text-muted-foreground">NutriScore classes</div>
                <div className="mt-1 flex gap-1">
                  {health.metrics.nutriscore_classes.map((c: string) => (
                    <span key={c} className="rounded bg-primary px-2 py-0.5 text-xs font-semibold text-primary-foreground">{c}</span>
                  ))}
                </div>
              </div>
            )}

            {health.metrics.category_classes && (
              <div className="mt-3">
                <div className="text-xs uppercase tracking-wider text-muted-foreground">
                  Top {health.metrics.category_classes.length} food categories
                </div>
                <div className="mt-1 flex flex-wrap gap-1">
                  {health.metrics.category_classes.map((c: string) => (
                    <span key={c} className="rounded bg-secondary px-2 py-0.5 text-xs">{c}</span>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}

function StatusCard({ label, value, color, icon }: { label: string; value: string; color: string; icon?: React.ReactNode }) {
  return (
    <Card>
      <CardContent className="pt-6">
        <div className="flex items-center justify-between">
          <span className="text-xs uppercase tracking-wider text-muted-foreground">{label}</span>
          {icon && <span className={color}>{icon}</span>}
        </div>
        <div className={`mt-2 text-xl font-bold ${color}`}>{value}</div>
      </CardContent>
    </Card>
  )
}

function MetricRow({ label, value, highlight }: { label: string; value: string | number; highlight?: boolean }) {
  return (
    <div className={`flex items-center justify-between rounded-md border p-3 ${highlight ? "bg-primary/5 border-primary/30" : ""}`}>
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className={`font-bold ${highlight ? "text-primary text-lg" : ""}`}>{value}</span>
    </div>
  )
}
