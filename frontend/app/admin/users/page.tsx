"use client"
import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Users, Shield, ShieldOff, RefreshCw, Loader2, Trash2, Search, Filter, UserX } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { adminUsers, type UserListItem } from "@/lib/api"

export default function AdminUsersPage() {
  const token = useAuth((s) => s.accessToken)!
  const [users, setUsers] = useState<UserListItem[]>([])
  const [loading, setLoading] = useState(true)
  const [actionId, setActionId] = useState<number | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [query, setQuery] = useState("")
  const [roleFilter, setRoleFilter] = useState<"all" | "admin" | "user">("all")
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "disabled">("all")
  const [deleteTarget, setDeleteTarget] = useState<UserListItem | null>(null)

  const refresh = () => adminUsers.list(token).then(setUsers).finally(() => setLoading(false))
  useEffect(() => { refresh() }, [token])

  async function setRole(id: number, role: "user" | "admin") {
    setActionId(id); setMessage(null)
    try {
      await adminUsers.setRole(token, id, role)
      setMessage(`✓ Đã đổi role user #${id} → ${role.toUpperCase()}`)
      await refresh()
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Lỗi"}`)
    } finally { setActionId(null) }
  }

  async function setActive(id: number, active: boolean) {
    setActionId(id); setMessage(null)
    try {
      await adminUsers.setActive(token, id, active)
      setMessage(`✓ User #${id} ${active ? "enabled" : "disabled"}`)
      await refresh()
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Lỗi"}`)
    } finally { setActionId(null) }
  }

  async function deleteUser() {
    if (!deleteTarget) return
    setActionId(deleteTarget.id); setMessage(null)
    try {
      await adminUsers.delete(token, deleteTarget.id)
      setMessage(`✓ Đã xoá vĩnh viễn ${deleteTarget.email}`)
      setDeleteTarget(null)
      await refresh()
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Lỗi"}`)
    } finally { setActionId(null) }
  }

  const filteredUsers = users.filter((u) => {
    const q = query.trim().toLowerCase()
    const matchesQuery = !q || [u.email, u.full_name, String(u.id)].some((v) => (v || "").toLowerCase().includes(q))
    const matchesRole = roleFilter === "all" || u.role === roleFilter
    const matchesStatus = statusFilter === "all" || (statusFilter === "active" ? u.is_active : !u.is_active)
    return matchesQuery && matchesRole && matchesStatus
  })

  const activeCount = users.filter((u) => u.is_active).length
  const adminCount = users.filter((u) => u.role === "admin").length

  if (loading) return <div className="py-8 text-muted-foreground"><Loader2 className="inline h-4 w-4 animate-spin" /> Đang tải…</div>

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-primary">Người dùng</h1>
          <p className="text-muted-foreground">Tổng {users.length} accounts · {activeCount} active · {adminCount} admin.</p>
        </div>
        <Button variant="outline" onClick={refresh}><RefreshCw className="h-4 w-4" /></Button>
      </div>

      <div className="grid gap-3 md:grid-cols-4">
        <Metric label="Tài khoản" value={users.length} />
        <Metric label="Đang hoạt động" value={activeCount} />
        <Metric label="Admin" value={adminCount} />
        <Metric label="Đã disable" value={users.length - activeCount} />
      </div>

      {message && (
        <div className={`rounded p-2 text-sm ${message.startsWith("✓") ? "bg-primary/10 text-primary" : "bg-destructive/10 text-destructive"}`}>
          {message}
        </div>
      )}

      <Card>
        <CardHeader className="gap-4">
          <div>
            <CardTitle className="flex items-center gap-2"><Users className="h-5 w-5 text-primary" /> Danh sách users</CardTitle>
            <CardDescription>Tìm kiếm, phân quyền, disable hoặc xoá vĩnh viễn tài khoản.</CardDescription>
          </div>
          <div className="grid gap-3 md:grid-cols-[1fr_auto_auto]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input className="pl-9" placeholder="Tìm theo email, họ tên, ID..." value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value as any)}
              className="h-10 rounded-md border border-input bg-white/80 px-3 text-sm"
            >
              <option value="all">Tất cả role</option>
              <option value="admin">Admin</option>
              <option value="user">User</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as any)}
              className="h-10 rounded-md border border-input bg-white/80 px-3 text-sm"
            >
              <option value="all">Tất cả trạng thái</option>
              <option value="active">Active</option>
              <option value="disabled">Disabled</option>
            </select>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-md border">
            <table className="w-full text-sm">
              <thead className="bg-secondary/70 text-xs uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 text-left">ID</th>
                  <th className="px-3 py-2 text-left">Email</th>
                  <th className="px-3 py-2 text-left">Họ tên</th>
                  <th className="px-3 py-2 text-left">Role</th>
                  <th className="px-3 py-2 text-left">Active</th>
                  <th className="px-3 py-2 text-right">Meals</th>
                  <th className="px-3 py-2 text-left">Last log</th>
                  <th className="px-3 py-2 text-left">Created</th>
                  <th className="px-3 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y bg-card">
                {filteredUsers.map((u) => (
                  <tr key={u.id} className="hover:bg-accent/5">
                    <td className="px-3 py-2 font-mono text-xs">{u.id}</td>
                    <td className="px-3 py-2 font-medium">{u.email}</td>
                    <td className="px-3 py-2 text-muted-foreground">{u.full_name || "—"}</td>
                    <td className="px-3 py-2">
                      <RoleBadge role={u.role} />
                    </td>
                    <td className="px-3 py-2">
                      {u.is_active ? (
                        <span className="text-primary">●</span>
                      ) : (
                        <span className="text-destructive">●</span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right">{u.meal_log_count}</td>
                    <td className="px-3 py-2 text-xs text-muted-foreground">
                      {u.last_log_date ? new Date(u.last_log_date).toLocaleDateString("vi-VN") : "—"}
                    </td>
                    <td className="px-3 py-2 text-xs text-muted-foreground">
                      {new Date(u.created_at).toLocaleDateString("vi-VN")}
                    </td>
                    <td className="px-3 py-2 text-right space-x-1">
                      {u.role === "user" ? (
                        <Button size="sm" variant="outline" disabled={actionId === u.id}
                          onClick={() => setRole(u.id, "admin")}>
                          {actionId === u.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Shield className="h-3 w-3" />}
                          Promote
                        </Button>
                      ) : (
                        <Button size="sm" variant="outline" disabled={actionId === u.id}
                          onClick={() => setRole(u.id, "user")}>
                          {actionId === u.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <ShieldOff className="h-3 w-3" />}
                          Demote
                        </Button>
                      )}
                      {u.is_active ? (
                        <Button size="sm" variant="outline" disabled={actionId === u.id}
                          onClick={() => setActive(u.id, false)}>
                          Disable
                        </Button>
                      ) : (
                        <Button size="sm" variant="outline" disabled={actionId === u.id}
                          onClick={() => setActive(u.id, true)}>
                          Enable
                        </Button>
                      )}
                      <Button size="sm" variant="destructive" disabled={actionId === u.id}
                        onClick={() => setDeleteTarget(u)}>
                        {actionId === u.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Trash2 className="h-3 w-3" />}
                        Xoá
                      </Button>
                    </td>
                  </tr>
                ))}
                {filteredUsers.length === 0 && (
                  <tr>
                    <td colSpan={9} className="px-3 py-10 text-center text-sm text-muted-foreground">
                      <Filter className="mx-auto mb-2 h-5 w-5" />
                      Không có user phù hợp bộ lọc.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <Dialog open={!!deleteTarget} onOpenChange={(open) => !open && setDeleteTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-destructive">
              <UserX className="h-5 w-5" /> Xoá tài khoản vĩnh viễn?
            </DialogTitle>
            <DialogDescription>
              Hành động này sẽ xoá user và dữ liệu liên quan như hồ sơ, nhật ký bữa ăn, chat, công thức, mục tiêu ngày. Không thể hoàn tác.
            </DialogDescription>
          </DialogHeader>
          {deleteTarget && (
            <div className="rounded-lg border bg-secondary/40 p-3 text-sm">
              <div className="font-medium">{deleteTarget.email}</div>
              <div className="text-muted-foreground">ID #{deleteTarget.id} · {deleteTarget.full_name || "Chưa có họ tên"}</div>
            </div>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>Huỷ</Button>
            <Button variant="destructive" onClick={deleteUser} disabled={!deleteTarget || actionId === deleteTarget.id}>
              {actionId === deleteTarget?.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
              Xoá vĩnh viễn
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <Card>
      <CardContent className="p-4">
        <div className="text-xs uppercase tracking-wider text-muted-foreground">{label}</div>
        <div className="mt-1 text-2xl font-semibold text-primary">{value}</div>
      </CardContent>
    </Card>
  )
}

function RoleBadge({ role }: { role: string }) {
  if (role === "admin") {
    return <span className="rounded bg-accent/30 px-1.5 py-0.5 text-xs font-semibold uppercase text-accent-foreground">Admin</span>
  }
  return <span className="rounded bg-secondary px-1.5 py-0.5 text-xs">User</span>
}
