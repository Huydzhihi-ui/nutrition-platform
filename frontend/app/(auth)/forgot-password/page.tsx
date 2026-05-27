"use client"
import { useState } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { auth } from "@/lib/api"
import { Apple, Loader2, KeyRound, ArrowRight, AlertTriangle } from "lucide-react"

export default function ForgotPasswordPage() {
  const router = useRouter()
  const [email, setEmail] = useState("")
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [devCode, setDevCode] = useState<string | null>(null)

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!email) return
    setLoading(true); setMessage(null); setDevCode(null)
    try {
      const res = await auth.forgotPassword(email)
      setMessage(res.message)
      setDevCode(res.dev_code)
    } catch (err: any) {
      setMessage(err?.message || "Lỗi")
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card className="w-full max-w-md">
      <CardHeader className="text-center">
        <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <KeyRound className="h-6 w-6" />
        </div>
        <CardTitle>Quên mật khẩu</CardTitle>
        <CardDescription>Nhập email để nhận mã đặt lại</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" required value={email}
              onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          </div>

          <Button type="submit" className="w-full" disabled={loading || !email}>
            {loading && <Loader2 className="h-4 w-4 animate-spin" />} Gửi mã
          </Button>

          {message && (
            <div className="space-y-2">
              <div className="rounded bg-secondary p-3 text-sm">
                ✓ {message}
              </div>
              {devCode && (
                <div className="rounded border-2 border-dashed border-amber-400 bg-amber-50 p-3 text-sm">
                  <div className="flex items-center gap-2 font-semibold text-amber-700">
                    <AlertTriangle className="h-4 w-4" /> DEV MODE — SMTP chưa config
                  </div>
                  <div className="mt-1 text-xs text-amber-700">
                    Mã hiện ra ở đây thay vì gửi mail thật:
                  </div>
                  <div className="mt-2 text-center font-mono text-3xl font-bold tracking-widest text-amber-900">
                    {devCode}
                  </div>
                </div>
              )}
              <Button asChild className="w-full" variant="default">
                <Link href={`/reset-password?email=${encodeURIComponent(email)}`}>
                  Tiếp: nhập mã <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </div>
          )}

          <p className="text-center text-sm text-muted-foreground">
            <Link href="/login" className="text-primary hover:underline">← Quay lại đăng nhập</Link>
          </p>
        </form>
      </CardContent>
    </Card>
  )
}
