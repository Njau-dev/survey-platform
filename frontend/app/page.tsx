import type { Metadata } from "next";
import Image from "next/image";

type IconProps = { className?: string };

function LockIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <rect width="16" height="12" x="4" y="10" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </svg>
  );
}

function MessageIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4Z" />
      <path d="M8 9h8M8 13h5" />
    </svg>
  );
}

function LinkIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d="M10 13a5 5 0 0 0 7.1.1l2-2a5 5 0 0 0-7.1-7.1l-1.1 1.1" />
      <path d="M14 11a5 5 0 0 0-7.1-.1l-2 2A5 5 0 0 0 12 20l1.1-1.1" />
    </svg>
  );
}

function CheckIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="m8.5 12 2.2 2.2 4.8-5" />
    </svg>
  );
}

export const metadata: Metadata = {
  title: "Share feedback that shapes better TVET services",
  description:
    "The TVET Prime survey platform gives trainees, staff, and institutions a secure way to share meaningful feedback.",
};

export default function HomePage() {
  return (
    <main className="relative min-h-screen overflow-hidden bg-[#f7f9fc]">
      <div className="pointer-events-none absolute inset-0" aria-hidden="true">
        <div className="absolute -right-36 -top-52 size-[560px] rounded-full bg-blue-200/45 blur-3xl" />
        <div className="absolute -bottom-60 -left-40 size-[520px] rounded-full bg-sky-100/70 blur-3xl" />
        <div className="absolute inset-0 opacity-[0.025] [background-image:linear-gradient(#1769e0_1px,transparent_1px),linear-gradient(90deg,#1769e0_1px,transparent_1px)] [background-size:48px_48px]" />
      </div>

      <div className="relative mx-auto flex min-h-screen max-w-7xl flex-col px-5 sm:px-8 lg:px-12">
        <header className="flex h-24 items-center justify-between border-b border-slate-200/70">
          <div className="flex items-center gap-4">
            <Image
              src="/images/logo.png"
              alt="TVET Prime"
              width={148}
              height={66}
              priority
              className="h-auto w-[132px] sm:w-[148px]"
            />
            <span className="hidden h-7 w-px bg-slate-200 sm:block" />
            <span className="hidden text-xs font-semibold uppercase tracking-[0.16em] text-slate-500 sm:block">
              Survey Platform
            </span>
          </div>
          <span className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white/75 px-3 py-1.5 text-xs font-semibold text-[#1769e0] shadow-sm backdrop-blur">
            <LockIcon className="size-3.5" />
            Invitation only
          </span>
        </header>

        <section className="grid flex-1 items-center gap-14 py-14 lg:grid-cols-[1.05fr_0.95fr] lg:gap-20 lg:py-20">
          <div className="max-w-2xl animate-fade-in">
            <span className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-blue-50/80 px-3 py-1.5 text-xs font-semibold text-[#1769e0]">
              <MessageIcon className="size-3.5" />
              Your voice matters
            </span>
            <h1 className="mt-6 text-[42px] font-bold leading-[1.08] tracking-[-0.045em] text-slate-950 sm:text-5xl lg:text-[58px]">
              Feedback that helps build better TVET experiences.
            </h1>
            <p className="mt-6 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">
              TVET Prime surveys give trainees, staff, and institutions a focused way to share experiences and help shape services that work better for everyone.
            </p>

            <div className="mt-9 flex max-w-xl items-start gap-3 rounded-2xl border border-slate-200 bg-white/80 p-4 shadow-[0_10px_35px_rgba(16,24,40,0.055)] backdrop-blur sm:p-5">
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#eaf2ff] text-[#1769e0]">
                <LinkIcon className="size-5" />
              </span>
              <div>
                <p className="text-sm font-semibold text-slate-900">Have you been invited to participate?</p>
                <p className="mt-1 text-sm leading-6 text-slate-500">
                  Open the unique survey link shared by your institution to begin. Survey access is not available from this page.
                </p>
              </div>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[520px] lg:mx-0 lg:ml-auto">
            <div className="absolute -inset-5 rounded-[36px] bg-gradient-to-br from-blue-100/80 to-white/10 blur-2xl" aria-hidden="true" />
            <div className="animate-fade-in relative overflow-hidden rounded-[28px] border border-white/90 bg-white p-6 shadow-[0_24px_70px_rgba(23,64,128,0.13)] sm:p-8">
              <div className="flex items-center justify-between border-b border-slate-100 pb-6">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.15em] text-[#1769e0]">Simple and focused</p>
                  <h2 className="mt-2 text-xl font-bold tracking-[-0.02em] text-slate-900">How participation works</h2>
                </div>
                <span className="grid size-11 place-items-center rounded-2xl bg-[#1769e0] text-white shadow-[0_8px_22px_rgba(23,105,224,0.22)]">
                  <MessageIcon className="size-5" />
                </span>
              </div>

              <ol className="mt-7 space-y-6">
                {[
                  ["Open your invitation", "Use the secure link provided by your institution."],
                  ["Confirm your details", "Follow the short verification steps shown to you."],
                  ["Share your feedback", "Complete the survey thoughtfully and submit once."],
                ].map(([title, description], index) => (
                  <li key={title} className="flex gap-4">
                    <span className="grid size-8 shrink-0 place-items-center rounded-full border border-blue-100 bg-blue-50 text-xs font-bold text-[#1769e0]">
                      {index + 1}
                    </span>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{title}</p>
                      <p className="mt-1 text-sm leading-6 text-slate-500">{description}</p>
                    </div>
                  </li>
                ))}
              </ol>

              <div className="mt-8 flex items-center gap-2.5 rounded-xl bg-emerald-50 px-3.5 py-3 text-xs font-medium text-emerald-800">
                <CheckIcon className="size-4 shrink-0 text-emerald-600" />
                Your responses are handled with care and confidentiality.
              </div>
            </div>
          </div>
        </section>

        <footer className="flex min-h-20 flex-col items-center justify-between gap-2 border-t border-slate-200/70 py-5 text-center text-xs text-slate-400 sm:flex-row sm:text-left">
          <p>© {new Date().getFullYear()} TVET Prime. All rights reserved.</p>
          <p>Secure survey management for the TVET community</p>
        </footer>
      </div>
    </main>
  );
}
