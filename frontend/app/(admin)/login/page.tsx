"use client";

import { AlertCircle, ArrowRight, CheckCircle2, Eye, EyeOff, LockKeyhole, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { BrandLogo } from "@/components/admin/BrandLogo";
import { ApiError } from "@/lib/api/client";
import { login } from "@/lib/auth/session";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      await login(email, password);
      const requestedPath = new URLSearchParams(window.location.search).get("from");
      const destination = requestedPath?.startsWith("/") ? requestedPath : "/dashboard";
      router.replace(destination);
      router.refresh();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to sign in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-screen bg-white lg:grid-cols-[minmax(420px,0.92fr)_minmax(520px,1.08fr)]">
      <section className="relative flex min-h-screen flex-col px-6 py-7 sm:px-10 lg:px-14 xl:px-20">
        <BrandLogo />

        <div className="mx-auto flex w-full max-w-[430px] flex-1 flex-col justify-center py-14">
          <div className="mb-8">
            <span className="mb-5 grid size-11 place-items-center rounded-xl border border-blue-100 bg-blue-50 text-[#1769e0]">
              <LockKeyhole className="size-5" />
            </span>
            <h1 className="text-[32px] font-bold tracking-[-0.035em] text-slate-950 sm:text-4xl">Welcome back</h1>
            <p className="mt-3 text-[15px] leading-6 text-slate-500">Sign in to manage surveys, campaigns, and insights.</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5" noValidate>
            {error && (
              <div role="alert" className="animate-fade-in flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-700">
                <AlertCircle className="mt-0.5 size-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <label className="block">
              <span className="mb-2 block text-sm font-semibold text-slate-700">Email address</span>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="admin@tvetprime.co.ke"
                autoComplete="email"
                required
                className="h-12 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-[15px] text-slate-900 shadow-sm transition placeholder:text-slate-400 hover:border-slate-400 focus:border-[#1769e0] focus:outline-none focus:ring-4 focus:ring-blue-100"
              />
            </label>

            <label className="block">
              <span className="mb-2 block text-sm font-semibold text-slate-700">Password</span>
              <span className="relative block">
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  minLength={8}
                  required
                  className="h-12 w-full rounded-xl border border-slate-300 bg-white px-3.5 pr-12 text-[15px] text-slate-900 shadow-sm transition placeholder:text-slate-400 hover:border-slate-400 focus:border-[#1769e0] focus:outline-none focus:ring-4 focus:ring-blue-100"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((value) => !value)}
                  className="absolute right-1.5 top-1/2 grid size-9 -translate-y-1/2 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="size-[18px]" /> : <Eye className="size-[18px]" />}
                </button>
              </span>
            </label>

            <button
              type="submit"
              disabled={submitting || !email || password.length < 8}
              className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#1769e0] px-4 text-sm font-semibold text-white shadow-[0_8px_22px_rgba(23,105,224,0.22)] transition hover:bg-[#1053b6] hover:shadow-[0_10px_28px_rgba(23,105,224,0.28)] disabled:cursor-not-allowed disabled:opacity-60 disabled:shadow-none"
            >
              {submitting ? (
                <>
                  <span className="size-4 animate-spin rounded-full border-2 border-white/35 border-t-white" />
                  Signing in…
                </>
              ) : (
                <>
                  Sign in securely <ArrowRight className="size-4" />
                </>
              )}
            </button>
          </form>

          <div className="mt-8 flex items-center justify-center gap-2 text-xs text-slate-400">
            <ShieldCheck className="size-4 text-emerald-600" />
            Protected administrative access
          </div>
        </div>

        <p className="text-center text-xs text-slate-400">© {new Date().getFullYear()} TVET Prime. All rights reserved.</p>
      </section>

      <aside className="relative hidden min-h-screen overflow-hidden bg-[#0d1930] lg:block">
        <div className="absolute inset-0 opacity-25 [background-image:linear-gradient(rgba(255,255,255,.06)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.06)_1px,transparent_1px)] [background-size:52px_52px]" />
        <div className="absolute -right-32 -top-32 size-[440px] rounded-full bg-[#1769e0]/30 blur-3xl" />
        <div className="absolute -bottom-48 -left-40 size-[520px] rounded-full bg-blue-600/20 blur-3xl" />
        <div className="relative z-10 flex h-full flex-col justify-between p-12 xl:p-16">
          <div className="flex justify-end">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-3 py-1.5 text-xs font-medium text-blue-100 backdrop-blur">
              <span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_0_4px_rgba(52,211,153,.12)]" />
              Platform online
            </span>
          </div>

          <div className="max-w-xl pb-12">
            <p className="text-sm font-semibold uppercase tracking-[0.2em] text-[#6daaff]">Survey administration</p>
            <h2 className="mt-5 text-4xl font-bold leading-[1.15] tracking-[-0.035em] text-white xl:text-5xl">
              Better feedback.<br />Stronger institutions.
            </h2>
            <p className="mt-6 max-w-lg text-base leading-7 text-slate-300">
              A secure, focused workspace for building surveys, coordinating campaigns, and turning responses into action.
            </p>
            <div className="mt-10 grid max-w-lg gap-3 sm:grid-cols-2">
              {["Secure administration", "Privacy-first insights"].map((item) => (
                <div key={item} className="flex items-center gap-2.5 rounded-xl border border-white/10 bg-white/[0.055] px-3.5 py-3 text-sm text-slate-200 backdrop-blur-sm">
                  <CheckCircle2 className="size-4 shrink-0 text-[#6daaff]" />
                  {item}
                </div>
              ))}
            </div>
          </div>
        </div>
      </aside>
    </main>
  );
}
