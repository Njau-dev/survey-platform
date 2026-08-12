"use client";

import { CheckCircle2, ShieldCheck } from "lucide-react";

import { PublicSurveyFrame } from "@/components/surveys/PublicSurveyFrame";
import type { PublicRoute } from "@/lib/types/public-survey";

export function PublicCompletion({ route }: { route: PublicRoute }) {
  void route;
  return <PublicSurveyFrame compact><section className="rounded-[28px] border border-slate-200 bg-white p-8 text-center shadow-[0_20px_60px_rgba(15,63,140,0.08)] sm:p-12"><span className="mx-auto grid size-20 place-items-center rounded-full bg-emerald-50 text-emerald-600"><CheckCircle2 className="size-10"/></span><p className="mt-6 text-xs font-extrabold uppercase tracking-[0.18em] text-emerald-600">Response submitted</p><h1 className="mt-3 text-3xl font-extrabold tracking-tight">Thank you for your feedback</h1><p className="mx-auto mt-4 max-w-xl text-sm leading-7 text-slate-600">Your response has been recorded. Submitted answers are stored anonymously and cannot be connected back to your verification identifier.</p><div className="mx-auto mt-7 flex max-w-md items-start gap-3 rounded-2xl bg-blue-50 p-4 text-left text-sm leading-6 text-blue-900"><ShieldCheck className="mt-0.5 size-5 shrink-0 text-blue-600"/>You may safely close this page. A second response cannot be submitted through the same verified TVET Prime identity.</div></section></PublicSurveyFrame>;
}
