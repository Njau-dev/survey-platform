"use client";

import { LockKeyhole, ShieldCheck } from "lucide-react";
import Image from "next/image";

export function PublicSurveyFrame({ children, compact = false }: { children: React.ReactNode; compact?: boolean }) {
  return <main className="min-h-screen bg-[#f4f7fb] text-slate-900">
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex h-20 max-w-6xl items-center justify-between px-5 sm:px-8">
        <div className="flex items-center gap-4"><Image src="/images/logo.png" alt="TVET Prime" width={126} height={56} priority className="h-auto w-[118px]"/><span className="hidden h-7 w-px bg-slate-200 sm:block"/><span className="hidden text-xs font-bold uppercase tracking-[0.16em] text-slate-500 sm:block">Survey Platform</span></div>
        <span className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-700"><LockKeyhole className="size-3.5"/>Secure participation</span>
      </div>
    </header>
    <div className={`mx-auto px-4 py-8 sm:px-7 sm:py-12 ${compact ? "max-w-3xl" : "max-w-6xl"}`}>{children}</div>
    <footer className="mx-auto flex max-w-6xl items-center justify-center gap-2 border-t border-slate-200 px-5 py-6 text-xs text-slate-400"><ShieldCheck className="size-4"/>Responses are handled securely and confidentially.</footer>
  </main>;
}

export function PublicErrorCard({ title, message }: { title: string; message: string }) {
  return <PublicSurveyFrame compact><div className="rounded-[28px] border border-slate-200 bg-white p-8 text-center shadow-sm sm:p-12"><span className="mx-auto grid size-14 place-items-center rounded-2xl bg-blue-50 text-blue-600"><LockKeyhole className="size-7"/></span><h1 className="mt-5 text-2xl font-extrabold">{title}</h1><p className="mx-auto mt-3 max-w-lg text-sm leading-7 text-slate-600">{message}</p></div></PublicSurveyFrame>;
}
