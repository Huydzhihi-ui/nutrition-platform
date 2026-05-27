import Image from "next/image"
import Link from "next/link"

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[minmax(20rem,0.9fr)_minmax(28rem,1.1fr)]">
      <aside className="hidden border-r border-primary/15 bg-primary px-10 py-12 text-primary-foreground lg:flex lg:flex-col lg:justify-between">
        <Link href="/dashboard" className="flex items-center gap-4">
          <span className="grid h-16 w-16 place-items-center overflow-hidden rounded-lg bg-white">
            <Image
              src="/huph-school-logo.png"
              alt="Trường Đại học Y tế Công cộng"
              width={64}
              height={64}
              className="h-full w-full object-contain"
            />
          </span>
          <span>
            <span className="block text-2xl font-bold leading-tight">Nutrition Platform</span>
            <span className="mt-1 block text-sm text-primary-foreground/70">HUPH workspace</span>
          </span>
        </Link>

        <div className="max-w-md">
          <p className="text-sm font-semibold uppercase text-accent">Dinh dưỡng cá nhân hoá</p>
          <p className="mt-4 text-4xl font-semibold leading-tight">
            Theo dõi bữa ăn, tiến độ và khuyến nghị trong một giao diện làm việc.
          </p>
        </div>
      </aside>

      <main className="app-surface flex min-h-screen items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md space-y-6">
          <Link href="/dashboard" className="flex items-center justify-center gap-3 lg:hidden">
            <span className="grid h-11 w-11 place-items-center overflow-hidden rounded-lg bg-white shadow-sm">
              <Image
                src="/huph-school-logo.png"
                alt="Trường Đại học Y tế Công cộng"
                width={44}
                height={44}
                className="h-full w-full object-contain"
              />
            </span>
            <span className="text-lg font-semibold text-primary">Nutrition Platform</span>
          </Link>
          {children}
        </div>
      </main>
    </div>
  )
}
