"use client"
import { useEffect, useState, Suspense } from "react"
import { useSearchParams, useRouter, usePathname } from "next/navigation"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Button } from "@/components/ui/button"
import {
  Database, Table2, Code2, FileText, ChevronRight, ChevronDown,
  Loader2, Play, RefreshCw, AlertTriangle, KeyRound,
} from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import {
  adminDb,
  type TableInfo, type TableSchemaOut, type RowsResponse, type ExecResponse,
} from "@/lib/api"
import { cn } from "@/lib/utils"

function DatabasePageInner() {
  const token = useAuth((s) => s.accessToken)!
  const searchParams = useSearchParams()
  const router = useRouter()
  const pathname = usePathname()

  const [tables, setTables] = useState<TableInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [expandedTable, setExpandedTable] = useState<string | null>(searchParams.get("table"))

  const selected = searchParams.get("table")

  useEffect(() => {
    adminDb.listTables(token).then(setTables).finally(() => setLoading(false))
  }, [token])

  function selectTable(name: string) {
    router.push(`${pathname}?table=${name}`)
    setExpandedTable((prev) => (prev === name ? prev : name))
  }

  return (
    <div className="grid h-[calc(100vh-180px)] grid-cols-[280px_1fr] gap-0">
      {/* Left tree pane (SSMS-style) */}
      <aside className="overflow-y-auto border-r bg-card">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b bg-secondary/80 px-3 py-2 backdrop-blur">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider">
            <Database className="h-3.5 w-3.5 text-primary" /> Object Explorer
          </div>
          <Button variant="ghost" size="icon" className="h-6 w-6"
            onClick={() => adminDb.listTables(token).then(setTables)}>
            <RefreshCw className="h-3 w-3" />
          </Button>
        </div>
        {loading ? (
          <div className="flex items-center gap-2 p-4 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" /> Đang load tables…
          </div>
        ) : (
          <div className="p-2">
            <TreeNode label="📁 nutrition (database)" defaultOpen>
              <TreeNode label="📂 public (schema)" defaultOpen>
                <div className="ml-4">
                  <div className="mb-1 text-[10px] uppercase tracking-wider text-muted-foreground">
                    Tables ({tables.length})
                  </div>
                  {tables.map((t) => (
                    <button
                      key={t.name}
                      onClick={() => selectTable(t.name)}
                      className={cn(
                        "group flex w-full items-center justify-between rounded px-2 py-1 text-left text-xs hover:bg-accent/20",
                        selected === t.name && "bg-accent/30 font-medium",
                      )}
                    >
                      <span className="flex items-center gap-1.5 truncate">
                        <Table2 className="h-3 w-3 shrink-0 text-primary" />
                        <span className="truncate font-mono">{t.name}</span>
                      </span>
                      <span className="shrink-0 text-[10px] text-muted-foreground group-hover:text-foreground">
                        {t.row_count > 999 ? `${(t.row_count / 1000).toFixed(0)}k` : t.row_count}
                      </span>
                    </button>
                  ))}
                </div>
              </TreeNode>
            </TreeNode>
          </div>
        )}
      </aside>

      {/* Right detail pane */}
      <main className="overflow-y-auto bg-secondary/20">
        {selected ? (
          <TableDetail table={selected} token={token} />
        ) : (
          <div className="grid h-full place-items-center text-muted-foreground">
            <div className="text-center">
              <Database className="mx-auto h-12 w-12 opacity-30" />
              <p className="mt-3">Chọn 1 bảng từ Object Explorer →</p>
              <p className="mt-1 text-sm">hoặc dùng <strong>Tab SQL</strong> phía trên để query trực tiếp</p>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

export default function DatabasePage() {
  return (
    <Suspense>
      <DatabasePageInner />
    </Suspense>
  )
}

// ============================================================================
function TreeNode({ label, defaultOpen, children }: { label: string; defaultOpen?: boolean; children?: React.ReactNode }) {
  const [open, setOpen] = useState(defaultOpen ?? false)
  return (
    <div>
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-1 px-1 py-0.5 text-xs hover:bg-accent/10">
        {open ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
        <span className="font-medium">{label}</span>
      </button>
      {open && children && <div className="ml-3 border-l border-border/50 pl-2">{children}</div>}
    </div>
  )
}

// ============================================================================
function TableDetail({ table, token }: { table: string; token: string }) {
  const [info, setInfo] = useState<{ rows?: RowsResponse; schema?: TableSchemaOut } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const SIZE = 50

  useEffect(() => {
    setLoading(true); setPage(1); setError(null); setInfo(null)
    Promise.all([
      adminDb.schema(token, table),
      adminDb.rows(token, table, 1, SIZE),
    ]).then(([s, r]) => setInfo({ schema: s, rows: r }))
      .catch((e: any) => setError(e?.message || `Không load được bảng ${table}`))
      .finally(() => setLoading(false))
  }, [table, token])

  async function loadPage(p: number) {
    setLoading(true)
    setError(null)
    try {
      const r = await adminDb.rows(token, table, p, SIZE)
      setInfo((prev) => ({ ...prev!, rows: r }))
      setPage(p)
    } catch (e: any) {
      setError(e?.message || `Không load được page ${p}`)
    } finally { setLoading(false) }
  }

  if (loading) {
    return (
      <div className="flex h-full items-center gap-2 p-6 text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading {table}…
      </div>
    )
  }

  if (error || !info) {
    return (
      <div className="p-6">
        <div className="rounded-md border border-destructive bg-destructive/10 p-4 text-sm text-destructive">
          <div className="font-semibold">Không load được bảng {table}</div>
          <div className="mt-1 font-mono text-xs">{error || "Unknown error"}</div>
        </div>
      </div>
    )
  }

  const totalPages = Math.ceil((info.rows?.total ?? 0) / SIZE)

  return (
    <div className="p-6">
      {/* Header */}
      <div className="mb-4 flex items-end justify-between border-b pb-3">
        <div>
          <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-muted-foreground">
            <Database className="h-3 w-3" /> public
          </div>
          <h2 className="font-mono text-2xl font-bold text-primary">{table}</h2>
          <div className="mt-1 text-sm text-muted-foreground">
            {info.rows?.total.toLocaleString()} rows · {info.schema?.columns.length} columns ·
            PK: {info.schema?.primary_keys.join(", ") || "—"}
          </div>
        </div>
      </div>

      <Tabs defaultValue="data">
        <TabsList>
          <TabsTrigger value="data"><Table2 className="mr-1 h-4 w-4" /> Data</TabsTrigger>
          <TabsTrigger value="schema"><FileText className="mr-1 h-4 w-4" /> Schema</TabsTrigger>
          <TabsTrigger value="sql"><Code2 className="mr-1 h-4 w-4" /> SQL Editor</TabsTrigger>
        </TabsList>

        {/* DATA TAB — paginated grid */}
        <TabsContent value="data">
          <div className="overflow-auto rounded-md border bg-card">
            <table className="min-w-full text-xs">
              <thead className="sticky top-0 bg-primary text-primary-foreground">
                <tr>
                  {info.rows?.columns.map((c) => (
                    <th key={c} className="whitespace-nowrap px-3 py-2 text-left font-medium">{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y">
                {info.rows?.rows.map((row, i) => (
                  <tr key={i} className="hover:bg-accent/5">
                    {info.rows!.columns.map((c) => (
                      <td key={c} className="whitespace-nowrap px-3 py-1.5 font-mono">
                        {formatCell(row[c])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-3 flex items-center justify-between text-sm">
            <div className="text-muted-foreground">
              Page {page}/{totalPages} · showing {info.rows?.rows.length} of {info.rows?.total.toLocaleString()} rows
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => loadPage(page - 1)}>← Prev</Button>
              <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => loadPage(page + 1)}>Next →</Button>
            </div>
          </div>
        </TabsContent>

        {/* SCHEMA TAB */}
        <TabsContent value="schema">
          <div className="space-y-4">
            <div className="overflow-hidden rounded-md border bg-card">
              <table className="w-full text-sm">
                <thead className="bg-secondary text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 text-left">Column</th>
                    <th className="px-3 py-2 text-left">Type</th>
                    <th className="px-3 py-2 text-left">Nullable</th>
                    <th className="px-3 py-2 text-left">Default</th>
                    <th className="px-3 py-2 text-left">PK</th>
                  </tr>
                </thead>
                <tbody className="divide-y bg-card">
                  {info.schema?.columns.map((c) => {
                    const isPK = info.schema?.primary_keys.includes(c.name)
                    return (
                      <tr key={c.name} className="hover:bg-accent/5">
                        <td className="px-3 py-2 font-mono">{c.name}</td>
                        <td className="px-3 py-2">
                          <span className="rounded bg-secondary px-2 py-0.5 text-xs">
                            {c.data_type}{c.character_maximum_length ? `(${c.character_maximum_length})` : ""}
                          </span>
                        </td>
                        <td className="px-3 py-2">{c.is_nullable ? "✓" : <span className="text-muted-foreground">no</span>}</td>
                        <td className="px-3 py-2 text-xs font-mono text-muted-foreground">
                          {c.column_default ? c.column_default.slice(0, 30) : "—"}
                        </td>
                        <td className="px-3 py-2">{isPK && <KeyRound className="h-3 w-3 text-accent" />}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {info.schema?.indexes && info.schema.indexes.length > 0 && (
              <div>
                <h4 className="mb-2 text-sm font-semibold">Indexes ({info.schema.indexes.length})</h4>
                <div className="space-y-1 rounded-md border bg-card p-3">
                  {info.schema.indexes.map((i) => (
                    <div key={i.name} className="font-mono text-xs">
                      <span className="font-semibold text-primary">{i.name}</span>
                      <div className="ml-4 mt-0.5 text-muted-foreground">{i.definition}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </TabsContent>

        {/* SQL EDITOR TAB */}
        <TabsContent value="sql">
          <SqlEditor token={token} initialSql={`SELECT * FROM ${table} LIMIT 50;`} />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// ============================================================================
function formatCell(v: any): string {
  if (v === null || v === undefined) return "NULL"
  if (typeof v === "boolean") return v ? "TRUE" : "FALSE"
  if (typeof v === "object") return JSON.stringify(v).slice(0, 100)
  const s = String(v)
  return s.length > 80 ? s.slice(0, 80) + "…" : s
}

// ============================================================================
function SqlEditor({ token, initialSql }: { token: string; initialSql: string }) {
  const [sql, setSql] = useState(initialSql)
  const [result, setResult] = useState<ExecResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)

  async function run() {
    setRunning(true); setError(null); setResult(null)
    try {
      setResult(await adminDb.exec(token, sql))
    } catch (e: any) {
      setError(e?.message || "Lỗi SQL")
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="space-y-3">
      <div className="rounded-md border bg-[#1e1e1e] p-1 shadow-sm">
        <textarea
          value={sql}
          onChange={(e) => setSql(e.target.value)}
          spellCheck={false}
          className="h-48 w-full resize-y bg-transparent p-3 font-mono text-sm text-green-300 outline-none"
          placeholder="-- SELECT only (read-only mode)..."
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") run()
          }}
        />
      </div>

      <div className="flex items-center justify-between">
        <div className="text-xs text-muted-foreground">
          <AlertTriangle className="mr-1 inline h-3 w-3 text-amber-500" />
          Read-only mode. Only SELECT/WITH/EXPLAIN/SHOW. Auto LIMIT 1000.
          Press <kbd className="rounded border bg-secondary px-1 text-[10px]">⌘/Ctrl + Enter</kbd> to run.
        </div>
        <Button onClick={run} disabled={running || !sql.trim()}>
          {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          Execute
        </Button>
      </div>

      {error && (
        <div className="rounded border border-destructive bg-destructive/10 p-3 font-mono text-xs text-destructive">
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-2">
          <div className="text-xs text-muted-foreground">
            ✓ {result.row_count} rows in {result.elapsed_ms}ms
          </div>
          {result.row_count === 0 ? (
            <div className="rounded border bg-secondary/30 p-4 text-center text-sm text-muted-foreground">
              Query trả về 0 rows
            </div>
          ) : (
            <div className="overflow-auto rounded-md border bg-card">
              <table className="min-w-full text-xs">
                <thead className="sticky top-0 bg-primary text-primary-foreground">
                  <tr>
                    {result.columns.map((c) => (
                      <th key={c} className="whitespace-nowrap px-3 py-2 text-left font-medium">{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {result.rows.map((row, i) => (
                    <tr key={i} className="hover:bg-accent/5">
                      {result.columns.map((c) => (
                        <td key={c} className="whitespace-nowrap px-3 py-1.5 font-mono">{formatCell(row[c])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
