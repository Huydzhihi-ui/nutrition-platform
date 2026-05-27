"use client"
import { useEffect, useRef, useState } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Send, Loader2, Bot, User } from "lucide-react"
import { useAuth } from "@/lib/auth-store"
import { chat, type ChatMessageOut } from "@/lib/api"
import { MedicalDisclaimer } from "@/components/medical-disclaimer"

export default function ChatPage() {
  const token = useAuth((s) => s.accessToken)!
  const [sessionId, setSessionId] = useState<number | null>(null)
  const [messages, setMessages] = useState<ChatMessageOut[]>([])
  const [input, setInput] = useState("")
  const [loading, setLoading] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)

  // Init: get-or-create session on mount
  useEffect(() => {
    (async () => {
      const sessions = await chat.listSessions(token)
      if (sessions.length > 0) {
        setSessionId(sessions[0].id)
        const msgs = await chat.listMessages(token, sessions[0].id)
        setMessages(msgs)
      } else {
        const created = await chat.createSession(token, "Hỏi chuyên gia")
        setSessionId(created.id)
      }
    })()
  }, [token])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
  }, [messages])

  async function send(e: React.FormEvent) {
    e.preventDefault()
    if (!input.trim() || !sessionId) return
    const query = input
    setInput("")
    setLoading(true)
    // Optimistic user message
    setMessages((prev) => [...prev, {
      id: Date.now(), role: "user", content: query, created_at: new Date().toISOString(),
    } as ChatMessageOut])
    try {
      const res = await chat.ask(token, sessionId, query)
      // Replace optimistic with server's stored messages
      setMessages((prev) => [
        ...prev.slice(0, -1),
        res.user_message, res.assistant_message,
      ])
    } catch (err: any) {
      setMessages((prev) => [...prev, {
        id: Date.now() + 1, role: "assistant",
        content: `⚠️ ${err?.message || "Lỗi gọi AI"}`,
        created_at: new Date().toISOString(),
      } as ChatMessageOut])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col">
      <div className="mb-4">
        <h1 className="text-3xl font-bold">Trợ lý AI dinh dưỡng</h1>
        <p className="text-muted-foreground">Hỏi đáp hỗ trợ theo dõi dinh dưỡng, đa lượt hội thoại</p>
      </div>
      <MedicalDisclaimer compact className="mb-4" />

      <Card className="flex flex-1 flex-col overflow-hidden">
        <CardContent className="flex flex-1 flex-col p-0">
          {/* Messages */}
          <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto p-6">
            {messages.length === 0 && (
              <div className="text-center text-muted-foreground">
                <Bot className="mx-auto h-8 w-8 text-primary" />
                <p className="mt-2">Bắt đầu hỏi: "100g ức gà có bao nhiêu protein?"</p>
              </div>
            )}
            {messages.map((m) => (
              <Bubble key={m.id} role={m.role} content={m.content} />
            ))}
            {loading && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                AI dinh dưỡng đang phân tích…
              </div>
            )}
          </div>

          {/* Input */}
          <form onSubmit={send} className="border-t bg-card p-4 flex gap-2">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Nhập câu hỏi tiếng Việt…"
              disabled={loading || !sessionId}
            />
            <Button type="submit" disabled={loading || !input.trim()}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}

function Bubble({ role, content }: { role: string; content: string }) {
  const isUser = role === "user"
  return (
    <div className={`flex gap-3 ${isUser ? "flex-row-reverse" : ""}`}>
      <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${isUser ? "bg-primary text-primary-foreground" : "bg-accent text-primary"}`}>
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>
      <div className={`max-w-[80%] rounded-lg px-4 py-2 text-sm whitespace-pre-wrap ${isUser ? "bg-primary text-primary-foreground" : "bg-muted"}`}>
        {content}
      </div>
    </div>
  )
}
