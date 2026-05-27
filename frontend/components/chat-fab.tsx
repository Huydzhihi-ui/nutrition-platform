"use client"
import { useEffect, useRef, useState } from "react"
import { Bot, Send, X, Loader2, Apple, GripHorizontal } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useAuth } from "@/lib/auth-store"
import { chat as chatApi, type ChatMessageOut } from "@/lib/api"
import { cn } from "@/lib/utils"

/**
 * HUPH Nutrition AI — floating chat widget.
 * Bottom-right FAB (collapsed) → click → small popup chat (open).
 * Reuses backend /chat/sessions multi-turn endpoints.
 */
export function ChatFab() {
  const token = useAuth((s) => s.accessToken)
  const [open, setOpen] = useState(false)
  const [sessionId, setSessionId] = useState<number | null>(null)
  const [messages, setMessages] = useState<ChatMessageOut[]>([])
  const [input, setInput] = useState("")
  const [loading, setLoading] = useState(false)
  const [position, setPosition] = useState({ x: 24, y: 24 })
  const [dragging, setDragging] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const dragRef = useRef<{ startX: number; startY: number; originX: number; originY: number } | null>(null)
  const positionRef = useRef(position)
  const dragMovedRef = useRef(false)

  useEffect(() => {
    try {
      const saved = localStorage.getItem("nutrition-chat-position")
      if (saved) {
        const parsed = JSON.parse(saved)
        positionRef.current = parsed
        setPosition(parsed)
      }
    } catch {}
  }, [])

  useEffect(() => {
    positionRef.current = position
  }, [position])

  // Init session on first open
  useEffect(() => {
    if (!token || !open || sessionId !== null) return
    (async () => {
      try {
        const sessions = await chatApi.listSessions(token)
        if (sessions.length > 0) {
          setSessionId(sessions[0].id)
          setMessages(await chatApi.listMessages(token, sessions[0].id))
        } else {
          const created = await chatApi.createSession(token, "HUPH Nutrition AI")
          setSessionId(created.id)
          setMessages([])
        }
      } catch (e) {
        console.error("Failed to init chat:", e)
      }
    })()
  }, [open, token, sessionId])

  // Auto-scroll to bottom
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
  }, [messages, loading])

  useEffect(() => {
    if (!dragging) return

    function onMove(e: PointerEvent) {
      const drag = dragRef.current
      if (!drag) return
      const maxX = Math.max(12, window.innerWidth - (open ? 384 : 64) - 12)
      const maxY = Math.max(12, window.innerHeight - (open ? 540 : 64) - 12)
      if (Math.abs(e.clientX - drag.startX) > 4 || Math.abs(e.clientY - drag.startY) > 4) {
        dragMovedRef.current = true
      }
      const next = {
        x: Math.min(maxX, Math.max(12, drag.originX + e.clientX - drag.startX)),
        y: Math.min(maxY, Math.max(12, drag.originY + e.clientY - drag.startY)),
      }
      positionRef.current = next
      setPosition(next)
    }

    function onUp() {
      setDragging(false)
      dragRef.current = null
      localStorage.setItem("nutrition-chat-position", JSON.stringify(positionRef.current))
    }

    window.addEventListener("pointermove", onMove)
    window.addEventListener("pointerup", onUp, { once: true })
    return () => {
      window.removeEventListener("pointermove", onMove)
      window.removeEventListener("pointerup", onUp)
    }
  }, [dragging, open])

  function startDrag(e: React.PointerEvent) {
    dragRef.current = { startX: e.clientX, startY: e.clientY, originX: position.x, originY: position.y }
    dragMovedRef.current = false
    setDragging(true)
  }

  if (!token) return null

  async function send(e: React.FormEvent) {
    e.preventDefault()
    if (!token || !input.trim() || !sessionId || loading) return
    const query = input
    setInput("")
    setLoading(true)
    setMessages((prev) => [...prev, {
      id: Date.now(), role: "user", content: query, created_at: new Date().toISOString(),
    } as ChatMessageOut])
    try {
      const res = await chatApi.ask(token, sessionId, query)
      setMessages((prev) => [...prev.slice(0, -1), res.user_message, res.assistant_message])
    } catch (err: any) {
      setMessages((prev) => [...prev, {
        id: Date.now() + 1, role: "assistant",
        content: `⚠️ ${err?.message || "AI đang offline. Thử lại sau."}`,
        created_at: new Date().toISOString(),
      } as ChatMessageOut])
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      {/* FAB collapsed */}
      {!open && (
        <button
          onPointerDown={startDrag}
          onClick={(e) => {
            if (dragMovedRef.current) {
              e.preventDefault()
              return
            }
            setOpen(true)
          }}
          style={{ right: "auto", bottom: "auto", left: position.x, top: position.y }}
          className="print-shell-hidden group fixed z-50 flex h-14 w-14 items-center justify-center rounded-2xl border border-white/50 bg-primary text-primary-foreground shadow-2xl shadow-primary/25 transition-all hover:scale-105 hover:bg-accent hover:text-accent-foreground"
          aria-label="Mở HUPH Nutrition AI"
        >
          <Bot className="h-6 w-6" />
          <span className="absolute -top-2 -right-1 flex h-3 w-3">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent opacity-75" />
            <span className="relative inline-flex h-3 w-3 rounded-full bg-accent" />
          </span>
          <span className="pointer-events-none absolute right-16 hidden whitespace-nowrap rounded-md bg-foreground px-2 py-1 text-xs text-background opacity-0 transition-opacity group-hover:opacity-100 md:block">
            Hỏi HUPH Nutrition AI
          </span>
        </button>
      )}

      {/* Popup chatbox */}
      {open && (
        <div
          style={{ right: "auto", bottom: "auto", left: position.x, top: position.y }}
          className="print-shell-hidden fixed z-50 flex h-[520px] w-[360px] max-h-[calc(100vh-3rem)] max-w-[calc(100vw-3rem)] flex-col rounded-lg border border-white/70 bg-card/95 shadow-2xl shadow-primary-dark/20 backdrop-blur"
        >
          {/* Header */}
          <div
            onPointerDown={startDrag}
            className="flex cursor-move items-center justify-between rounded-t-lg bg-primary px-4 py-3 text-primary-foreground"
          >
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent text-accent-foreground">
                <Apple className="h-4 w-4" />
              </div>
              <div className="leading-tight">
                <div className="text-sm font-semibold">HUPH Nutrition AI</div>
                <div className="text-[10px] opacity-80">Online · Trợ lý theo dõi</div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <GripHorizontal className="h-4 w-4 text-white/60" />
              <button
                onPointerDown={(e) => e.stopPropagation()}
                onClick={() => setOpen(false)}
                className="rounded p-1 hover:bg-white/10"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Messages */}
          <div ref={scrollRef} className="flex-1 space-y-2 overflow-y-auto bg-secondary/20 p-3">
            {messages.length === 0 && !loading && (
              <div className="grid h-full place-items-center text-center text-xs text-muted-foreground">
                <div>
                  <Bot className="mx-auto h-8 w-8 text-primary opacity-50" />
                  <p className="mt-2">Xin chào! Mình là HUPH Nutrition AI hỗ trợ theo dõi dinh dưỡng.</p>
                  <p>Hỏi mình về dinh dưỡng, calo, công thức món Việt nhé.</p>
                  <div className="mt-3 flex flex-wrap justify-center gap-1">
                    {["100g ức gà có bao nhiêu protein?", "Cách giảm cân hiệu quả?", "Bún chả Hà Nội có bao nhiêu calo?"].map((q) => (
                      <button key={q} onClick={() => setInput(q)}
                        className="rounded-full bg-card px-2 py-1 text-[10px] hover:bg-accent/20 border">
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
            {messages.map((m) => <Bubble key={m.id} role={m.role} content={m.content} />)}
            {loading && (
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Loader2 className="h-3 w-3 animate-spin" /> AI đang suy nghĩ…
              </div>
            )}
          </div>

          {/* Input */}
          <form onSubmit={send} className="flex gap-1 border-t bg-card p-2">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Hỏi gì đi..."
              disabled={loading || !sessionId}
              className="h-9 text-sm"
            />
            <Button type="submit" size="icon" disabled={loading || !input.trim()} className="h-9 w-9 shrink-0">
              <Send className="h-3.5 w-3.5" />
            </Button>
          </form>
        </div>
      )}
    </>
  )
}

function Bubble({ role, content }: { role: string; content: string }) {
  const isUser = role === "user"
  return (
    <div className={cn("flex", isUser && "justify-end")}>
      <div className={cn(
        "max-w-[85%] rounded-2xl px-3 py-1.5 text-sm whitespace-pre-wrap",
        isUser ? "bg-primary text-primary-foreground rounded-br-sm" : "bg-white/85 border rounded-bl-sm",
      )}>
        {content}
      </div>
    </div>
  )
}
