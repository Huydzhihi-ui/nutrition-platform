"use client"
import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { User as UserIcon, Save, Loader2, Edit2, Check, Trash2, AlertTriangle } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { users, type ProfileOut, type UserOut } from "@/lib/api"

const ALLERGEN_LABELS: Record<string, string> = {
  contains_gluten: "Gluten",
  contains_dairy: "Sữa (dairy)",
  contains_nuts: "Hạt (nuts)",
  contains_soy: "Đậu nành (soy)",
  contains_eggs: "Trứng (eggs)",
  contains_fish: "Cá (fish)",
}
const ALL_ALLERGENS = Object.keys(ALLERGEN_LABELS)

export default function ProfilePage() {
  const router = useRouter()
  const token = useAuth((s) => s.accessToken)!
  const clearAuth = useAuth((s) => s.clear)
  const [me, setMe] = useState<UserOut | null>(null)
  const [profile, setProfile] = useState<ProfileOut | null>(null)
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  // Form state
  const [form, setForm] = useState<Partial<ProfileOut>>({})
  const [meForm, setMeForm] = useState<{ full_name: string; email: string }>({ full_name: "", email: "" })

  async function refresh() {
    setLoading(true)
    try {
      const [u, p] = await Promise.all([users.me(token), users.getProfile(token)])
      setMe(u)
      setMeForm({ full_name: u.full_name || "", email: u.email })
      setProfile(p)
      if (p) setForm(p)
    } finally { setLoading(false) }
  }
  useEffect(() => { refresh() }, [token])

  async function save() {
    setSaving(true); setMessage(null)
    try {
      // Send required fields
      const payload: any = {
        weight_kg: form.weight_kg, height_cm: form.height_cm, age: form.age,
        gender: form.gender, activity_level: form.activity_level, goal: form.goal,
        allergies: form.allergies || [],
        dietary_restrictions: form.dietary_restrictions || [],
        date_of_birth: form.date_of_birth || null,
        address: form.address || null,
      }
      // 1. Update basic me (name + email) if changed
      if (me && (meForm.full_name !== (me.full_name || "") || meForm.email !== me.email)) {
        const updatedMe = await users.updateMe(token, {
          full_name: meForm.full_name || undefined,
          email: meForm.email,
        })
        setMe(updatedMe)
      }
      // 2. Update profile (medical info)
      const updated = await users.upsertProfile(token, payload)
      setProfile(updated); setForm(updated); setEditing(false)
      setMessage(updated.target_cal == null
        ? "Đã lưu hồ sơ. Chưa đủ dữ liệu hồ sơ để tính TDEE và mục tiêu cá nhân."
        : `Đã lưu hồ sơ. BMR=${updated.bmr?.toFixed(0)} TEE ước tính=${updated.tdee?.toFixed(0)} Mục tiêu duy trì=${updated.target_cal.toFixed(0)} kcal`)
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Lỗi lưu"}`)
    } finally { setSaving(false) }
  }

  function toggleAllergen(key: string) {
    const cur = form.allergies || []
    setForm({ ...form, allergies: cur.includes(key) ? cur.filter((a) => a !== key) : [...cur, key] })
  }

  async function deleteAccount() {
    setDeleting(true); setMessage(null)
    try {
      await users.deleteMe(token)
      clearAuth()
      router.push("/")
    } catch (e: any) {
      setMessage(`✗ ${e?.message || "Không thể xoá tài khoản"}`)
      setDeleteOpen(false)
    } finally {
      setDeleting(false)
    }
  }

  if (loading) return <div className="text-muted-foreground">Đang tải…</div>

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary">Hồ sơ cá nhân</h1>
          <p className="text-muted-foreground">Hồ sơ theo dõi · REE/TDEE/mục tiêu calo được ước tính lại khi lưu</p>
        </div>
        {!editing ? (
          <Button onClick={() => setEditing(true)}><Edit2 className="h-4 w-4" /> Chỉnh sửa</Button>
        ) : (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => { setForm(profile || {}); setMeForm({ full_name: me?.full_name || "", email: me?.email || "" }); setEditing(false); setMessage(null) }}>Huỷ</Button>
            <Button onClick={save} disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Lưu
            </Button>
          </div>
        )}
      </div>

      {message && (
        <div className={`rounded p-2 text-sm ${message.startsWith("✓") ? "bg-primary/10 text-primary" : "bg-destructive/10 text-destructive"}`}>
          {message}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><UserIcon className="h-5 w-5" /> {me?.full_name || me?.email}</CardTitle>
          <CardDescription>Email: {me?.email} · Vai trò: {me?.role}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {/* Personal */}
          <Section title="Thông tin cá nhân">
            <Field label="Họ tên" editing={editing}
              value={meForm.full_name || "—"}
              input={<Input value={meForm.full_name} onChange={(e) => setMeForm({ ...meForm, full_name: e.target.value })} placeholder="Vd: Catherine" />}
            />
            <Field label="Email" editing={editing}
              value={meForm.email}
              input={<Input type="email" value={meForm.email} onChange={(e) => setMeForm({ ...meForm, email: e.target.value })} />}
            />
            <Field label="Ngày sinh" editing={editing}
              value={form.date_of_birth || "—"}
              input={<Input type="date" value={form.date_of_birth || ""} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} />}
            />
            <Field label="Nơi ở" editing={editing}
              value={form.address || "—"}
              input={<Input value={form.address || ""} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Vd: Hà Nội" />}
            />
          </Section>

          {/* Anthropometric */}
          <Section title="Chỉ số cơ thể">
            <Field label="Cân nặng (kg)" editing={editing}
              value={form.weight_kg ? `${form.weight_kg} kg` : "—"}
              input={<Input type="number" step="0.1" value={form.weight_kg ?? ""} onChange={(e) => setForm({ ...form, weight_kg: Number(e.target.value) })} />}
            />
            <Field label="Chiều cao (cm)" editing={editing}
              value={form.height_cm ? `${form.height_cm} cm` : "—"}
              input={<Input type="number" step="0.5" value={form.height_cm ?? ""} onChange={(e) => setForm({ ...form, height_cm: Number(e.target.value) })} />}
            />
            <Field label="Tuổi" editing={editing}
              value={form.age ? `${form.age}` : "—"}
              input={<Input type="number" value={form.age ?? ""} onChange={(e) => setForm({ ...form, age: Number(e.target.value) })} />}
            />
            <Field label="Giới tính" editing={editing}
              value={form.gender === "nam" ? "Nam" : form.gender === "nu" ? "Nữ" : "—"}
              input={
                <select className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={form.gender || ""} onChange={(e) => setForm({ ...form, gender: e.target.value as any })}>
                  <option value="">--</option>
                  <option value="nam">Nam</option>
                  <option value="nu">Nữ</option>
                </select>
              }
            />
            <Field label="Mức hoạt động" editing={editing}
              value={form.activity_level || "—"}
              input={
                <select className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={form.activity_level || "light"} onChange={(e) => setForm({ ...form, activity_level: e.target.value as any })}>
                  <option value="none">Ít vận động</option>
                  <option value="light">Nhẹ</option>
                  <option value="moderate">Vừa</option>
                  <option value="active">Tích cực</option>
                </select>
              }
            />
            <Field label="Mục tiêu" editing={editing}
              value={form.goal === "lose" ? "Giảm cân" : form.goal === "gain" ? "Tăng cân" : "Duy trì"}
              input={
                <select className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={form.goal || "maintain"} onChange={(e) => setForm({ ...form, goal: e.target.value as any })}>
                  <option value="lose">Giảm cân</option>
                  <option value="maintain">Duy trì</option>
                  <option value="gain">Tăng cân</option>
                </select>
              }
            />
          </Section>

          {/* Allergens */}
          <div>
            <h3 className="mb-2 text-sm font-semibold">Dị ứng đã khai báo</h3>
            {editing ? (
              <div className="flex flex-wrap gap-2">
                {ALL_ALLERGENS.map((a) => {
                  const on = (form.allergies || []).includes(a)
                  return (
                    <button key={a} type="button" onClick={() => toggleAllergen(a)}
                      className={`rounded-full border px-3 py-1 text-sm transition-colors ${on ? "bg-destructive text-destructive-foreground border-destructive" : "bg-card hover:bg-accent/20"}`}>
                      {on && <Check className="inline h-3 w-3" />} {ALLERGEN_LABELS[a]}
                    </button>
                  )
                })}
              </div>
            ) : (
              <div className="flex flex-wrap gap-1">
                {(profile?.allergies || []).length === 0 ? (
                  <span className="text-sm text-muted-foreground">— Không khai báo —</span>
                ) : (
                  (profile?.allergies || []).map((a) => (
                    <span key={a} className="rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-800">{ALLERGEN_LABELS[a] || a}</span>
                  ))
                )}
              </div>
            )}
          </div>

          {/* Computed metrics (read-only) */}
          <div>
            <h3 className="mb-2 text-sm font-semibold">Chỉ số tự tính</h3>
            <div className="grid gap-3 md:grid-cols-3">
              <Metric label="REE (Mifflin-St Jeor)" value={profile?.bmr ? `${profile.bmr.toFixed(0)} kcal` : "—"} />
              <Metric label="TDEE ước tính" value={profile?.tdee ? `${profile.tdee.toFixed(0)} kcal` : "—"} />
              <Metric label="Mục tiêu calo ngày" value={profile?.target_cal ? `${profile.target_cal.toFixed(0)} kcal` : "—"} highlight />
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              💡 Override target cho 1 ngày cụ thể (vd ngày tập nặng): vào <strong>Trang chủ</strong>.
            </p>
          </div>
        </CardContent>
      </Card>

      <Card className="border-destructive/25 bg-destructive/5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-destructive">
            <AlertTriangle className="h-5 w-5" /> Vùng nguy hiểm
          </CardTitle>
          <CardDescription>
            Xoá tài khoản sẽ xoá vĩnh viễn hồ sơ, nhật ký bữa ăn, chat, công thức, mục tiêu ngày và dữ liệu tiến độ liên quan.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="destructive" onClick={() => setDeleteOpen(true)}>
            <Trash2 className="h-4 w-4" /> Xoá tài khoản của tôi
          </Button>
        </CardContent>
      </Card>

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-destructive">
              <Trash2 className="h-5 w-5" /> Xoá tài khoản vĩnh viễn?
            </DialogTitle>
            <DialogDescription>
              Hành động này không thể hoàn tác. Sau khi xoá, bạn sẽ bị đăng xuất và toàn bộ dữ liệu liên quan tới tài khoản sẽ bị xoá khỏi database.
            </DialogDescription>
          </DialogHeader>
          <div className="rounded-lg border bg-secondary/40 p-3 text-sm">
            <div className="font-medium">{me?.email}</div>
            <div className="text-muted-foreground">{me?.full_name || "Tài khoản người dùng"}</div>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteOpen(false)} disabled={deleting}>Huỷ</Button>
            <Button variant="destructive" onClick={deleteAccount} disabled={deleting}>
              {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
              Xoá vĩnh viễn
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-muted-foreground">{title}</h3>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{children}</div>
    </div>
  )
}

function Field({ label, value, editing, input }: { label: string; value: string; editing: boolean; input: React.ReactNode }) {
  return (
    <div>
      <Label className="mb-1 block">{label}</Label>
      {editing ? input : <div className="rounded-md border bg-secondary/30 px-3 py-2 text-sm">{value}</div>}
    </div>
  )
}

function Metric({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className={`rounded-md border p-3 ${highlight ? "border-primary/30 bg-primary/5" : ""}`}>
      <div className="text-xs uppercase tracking-wider text-muted-foreground">{label}</div>
      <div className={`mt-1 ${highlight ? "text-2xl font-bold text-primary" : "text-lg font-semibold"}`}>{value}</div>
    </div>
  )
}
