"use client"
import { useEffect } from "react"
import { useRouter } from "next/navigation"
import { useAuth } from "@/lib/auth-store"
import { Loader2 } from "lucide-react"

/**
 * Backend redirects here after Google OAuth success with tokens in URL fragment:
 *   /oauth/callback#access_token=xxx&refresh_token=yyy&email=zzz
 *
 * We grab them, store in Zustand, and bounce to /dashboard or /admin/dashboard.
 */
export default function OAuthCallbackPage() {
  const router = useRouter()
  const setTokens = useAuth((s) => s.setTokens)

  useEffect(() => {
    const hash = window.location.hash.replace(/^#/, "")
    const params = new URLSearchParams(hash)
    const access = params.get("access_token")
    const refresh = params.get("refresh_token")
    const email = params.get("email") || undefined

    if (access && refresh) {
      setTokens(access, refresh, email)
      // Decide redirect target by fetching user
      fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1/users/me`, {
        headers: { Authorization: `Bearer ${access}` },
      })
        .then((r) => r.json())
        .then((u) => router.replace(u?.role === "admin" ? "/admin/dashboard" : "/dashboard"))
        .catch(() => router.replace("/dashboard"))
    } else {
      router.replace("/login?error=oauth")
    }
  }, [router, setTokens])

  return (
    <div className="grid min-h-screen place-items-center bg-secondary/30">
      <div className="text-center">
        <Loader2 className="mx-auto h-8 w-8 animate-spin text-primary" />
        <p className="mt-3 text-muted-foreground">Đang xử lý đăng nhập…</p>
      </div>
    </div>
  )
}
