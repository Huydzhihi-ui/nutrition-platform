import type { Metadata } from "next"
import "./globals.css"

export const metadata: Metadata = {
  title: "Nutrition Platform",
  description: "Nền tảng dinh dưỡng cá nhân hoá với AI và CDC",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  )
}
