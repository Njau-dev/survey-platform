"use client";

import { AlertCircle, ArrowLeft, ArrowRight, Building2, CheckCircle2, IdCard, LoaderCircle, UserRoundCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { PublicSurveyFrame } from "@/components/surveys/PublicSurveyFrame";
import { getParticipation, selectParticipantRole, startQuestionnaire, verifyParticipant } from "@/lib/api/public/surveys";
import { ApiError } from "@/lib/api/client";
import { roleLabel } from "@/lib/types/survey";
import type { Participation, PublicRoute } from "@/lib/types/public-survey";

export function PublicVerification({ route }: { route: PublicRoute }) {
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [participation, setParticipation] = useState<Participation | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const base = `/s/${route.campaignSlug}/${route.institutionSlug}/${route.token}`;
  useEffect(() => {
    void getParticipation(route).then((result) => {
      setParticipation(result.data);
      if (result.data.status === "submitted") router.replace(`${base}/completion`);
    }).catch(() => undefined);
  }, [base, route, router]);

  async function verify(event: FormEvent) {
    event.preventDefault();
    if (!identifier.trim()) return;
    setBusy(true); setError("");
    try { setParticipation((await verifyParticipant(route, identifier)).data); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Verification could not be completed."); }
    finally { setBusy(false); }
  }
  async function choose(role: string) {
    setBusy(true); setError("");
    try { setParticipation((await selectParticipantRole(route, role)).data); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "The role could not be selected."); }
    finally { setBusy(false); }
  }
  async function begin() {
    setBusy(true); setError("");
    try { await startQuestionnaire(route); router.push(`${base}/questionnaire`); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "The questionnaire could not be started."); setBusy(false); }
  }

  return <PublicSurveyFrame compact>
    <Link href={base} className="mb-5 inline-flex items-center gap-2 text-sm font-bold text-slate-500 hover:text-blue-600"><ArrowLeft className="size-4"/>Survey introduction</Link>
    <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-[0_20px_60px_rgba(15,63,140,0.08)]">
      <header className="border-b border-slate-100 bg-gradient-to-r from-blue-50 to-white px-6 py-6 sm:px-8"><p className="text-xs font-extrabold uppercase tracking-[0.16em] text-blue-600">Eligibility check</p><h1 className="mt-2 text-2xl font-extrabold tracking-tight">Confirm your TVET Prime details</h1><p className="mt-2 text-sm leading-6 text-slate-600">This verification prevents duplicate responses. Your identifier is not stored as readable text and is never attached to your submitted answers.</p></header>
      <div className="p-6 sm:p-8">
        {error&&<div role="alert" className="mb-5 flex gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-semibold text-red-700"><AlertCircle className="mt-0.5 size-4 shrink-0"/>{error}</div>}
        {!participation&&<form onSubmit={verify}><label className="block text-sm font-bold text-slate-800">Email address or admission number<input autoFocus autoComplete="off" value={identifier} onChange={(event)=>setIdentifier(event.target.value)} placeholder="Enter it exactly as stored in TVET Prime" className="mt-2 h-12 w-full rounded-xl border border-slate-300 px-4 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100"/></label><div className="mt-3 flex items-start gap-2 rounded-xl bg-amber-50 p-3 text-xs leading-5 text-amber-900"><IdCard className="mt-0.5 size-4 shrink-0"/>Uppercase and lowercase letters matter. Enter your email or admission number exactly as it appears in the main TVET Prime system.</div><button disabled={busy||!identifier.trim()} className="mt-6 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 text-sm font-extrabold text-white disabled:opacity-50">{busy?<LoaderCircle className="size-4 animate-spin"/>:<UserRoundCheck className="size-4"/>}Verify securely</button></form>}
        {participation?.status==="pending_role_selection"&&<div><h2 className="font-extrabold text-slate-900">Choose how you are responding</h2><p className="mt-2 text-sm leading-6 text-slate-500">Your account has more than one eligible role. The selected role controls which questionnaire sections you see.</p><div className="mt-5 grid gap-3 sm:grid-cols-2">{participation.allowed_roles.map((role)=><button key={role} disabled={busy} onClick={()=>void choose(role)} className="rounded-xl border border-slate-200 bg-white p-4 text-left text-sm font-bold text-slate-800 hover:border-blue-300 hover:bg-blue-50 disabled:opacity-50">{roleLabel(role)}<ArrowRight className="mt-3 size-4 text-blue-600"/></button>)}</div></div>}
        {participation?.status==="not_started"&&<div><div className="text-center"><span className="mx-auto grid size-14 place-items-center rounded-2xl bg-emerald-50 text-emerald-600"><CheckCircle2 className="size-7"/></span><h2 className="mt-4 text-xl font-extrabold">Details confirmed</h2><p className="mt-2 text-sm text-slate-500">Review this non-identifying questionnaire context before continuing.</p></div><div className="mt-6 divide-y divide-slate-100 rounded-2xl border border-slate-200">{[["Institution",participation.institution_name],["Department",participation.department_name??"Not supplied"],["Responding as",participation.selected_role?roleLabel(participation.selected_role):"Not selected"]].map(([label,value])=><div key={label} className="flex items-center justify-between gap-4 px-4 py-3.5"><span className="text-xs font-bold uppercase tracking-wide text-slate-400">{label}</span><span className="text-right text-sm font-bold text-slate-800">{value}</span></div>)}</div><button disabled={busy} onClick={()=>void begin()} className="mt-6 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 text-sm font-extrabold text-white disabled:opacity-50">{busy?<LoaderCircle className="size-4 animate-spin"/>:<Building2 className="size-4"/>}Begin questionnaire</button></div>}
        {participation?.status==="in_progress"&&<div className="text-center"><CheckCircle2 className="mx-auto size-12 text-emerald-500"/><h2 className="mt-4 text-xl font-extrabold">Your saved questionnaire is ready</h2><p className="mt-2 text-sm text-slate-500">Continue from your last saved section.</p><button onClick={()=>router.push(`${base}/questionnaire`)} className="mt-6 inline-flex h-12 items-center gap-2 rounded-xl bg-blue-600 px-6 text-sm font-extrabold text-white">Resume questionnaire<ArrowRight className="size-4"/></button></div>}
      </div>
    </section>
  </PublicSurveyFrame>;
}
