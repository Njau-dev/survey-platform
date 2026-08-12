"use client";

import { ArrowRight, Building2, CheckCircle2, Clock3, FileText, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PublicErrorCard, PublicSurveyFrame } from "@/components/surveys/PublicSurveyFrame";
import { getParticipation, getPublicContext } from "@/lib/api/public/surveys";
import { ApiError } from "@/lib/api/client";
import type { PublicContext, PublicRoute } from "@/lib/types/public-survey";

export function PublicLanding({ route }: { route: PublicRoute }) {
  const router = useRouter();
  const [context, setContext] = useState<PublicContext | null>(null);
  const [destination, setDestination] = useState("verify");
  const [error, setError] = useState("");
  useEffect(() => {
    void (async () => {
      try {
        const result = await getPublicContext(route);
        setContext(result.data);
        try {
          const session = (await getParticipation(route)).data;
          setDestination(session.status === "submitted" ? "completion" : session.status === "in_progress" ? "questionnaire" : "verify");
        } catch { /* A missing participation cookie is the expected first-visit state. */ }
      } catch (reason) {
        setError(reason instanceof ApiError ? reason.message : "This survey link is unavailable.");
      }
    })();
  }, [route]);
  if (error) return <PublicErrorCard title="Survey unavailable" message={error}/>;
  if (!context) return <PublicSurveyFrame compact><div className="py-24 text-center text-sm font-semibold text-slate-500">Loading your survey…</div></PublicSurveyFrame>;
  const base = `/s/${route.campaignSlug}/${route.institutionSlug}/${route.token}`;
  return <PublicSurveyFrame>
    <section className="overflow-hidden rounded-[30px] border border-slate-200 bg-white shadow-[0_24px_80px_rgba(15,63,140,0.10)]">
      <div className="relative overflow-hidden bg-[#0f3f8c] px-6 py-10 text-white sm:px-10 sm:py-14"><div className="absolute -right-24 -top-24 size-72 rounded-full bg-blue-400/20"/><div className="relative max-w-3xl"><p className="text-xs font-extrabold uppercase tracking-[0.18em] text-blue-200">{context.campaign_name}</p><h1 className="mt-4 text-3xl font-extrabold tracking-[-0.035em] sm:text-4xl">{context.questionnaire_name}</h1>{context.questionnaire_description&&<p className="mt-5 whitespace-pre-line text-sm leading-7 text-blue-100 sm:text-base">{context.questionnaire_description}</p>}</div></div>
      <div className="grid gap-8 p-6 sm:p-10 lg:grid-cols-[1fr_320px]">
        <div><div className="flex items-start gap-3 rounded-2xl border border-blue-100 bg-blue-50/70 p-4"><Building2 className="mt-0.5 size-5 shrink-0 text-blue-600"/><div><p className="text-xs font-bold uppercase tracking-wide text-blue-600">Your institution</p><p className="mt-1 font-extrabold text-slate-900">{context.institution_name}</p></div></div>{context.campaign_description&&<p className="mt-6 whitespace-pre-line text-sm leading-7 text-slate-600">{context.campaign_description}</p>}<div className="mt-7 space-y-4">{[[ShieldCheck,"Anonymous responses","Your identifier is used only to verify eligibility and prevent duplicate participation."],[FileText,"Progress is saved","You can return through this invitation link and verify again to resume."],[CheckCircle2,"Submit once","Review your visible answers before submitting your final response."]].map(([Icon,title,copy])=><div key={String(title)} className="flex gap-3"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-600"><Icon className="size-5"/></span><div><p className="text-sm font-bold text-slate-900">{title as string}</p><p className="mt-1 text-sm leading-6 text-slate-500">{copy as string}</p></div></div>)}</div></div>
        <aside className="rounded-2xl border border-slate-200 bg-slate-50 p-5"><div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500"><Clock3 className="size-4"/>Invitation questionnaire</div><p className="mt-4 text-sm leading-6 text-slate-600">Have your TVET Prime email address or admission number ready. Enter it exactly as it appears in the main system, including uppercase and lowercase letters.</p><button onClick={()=>router.push(`${base}/${destination}`)} className="mt-6 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 text-sm font-extrabold text-white shadow-lg shadow-blue-200 hover:bg-blue-700">{destination==="questionnaire"?"Resume questionnaire":destination==="completion"?"View completion":"Continue securely"}<ArrowRight className="size-4"/></button><p className="mt-4 text-center text-[11px] leading-5 text-slate-400">Version {context.version_label}</p></aside>
      </div>
    </section>
  </PublicSurveyFrame>;
}
