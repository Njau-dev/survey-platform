"use client";

import { AlertCircle, ArrowLeft, ArrowRight, Check, CheckCircle2, LoaderCircle, RotateCcw, Send, WifiOff } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { PublicSurveyFrame } from "@/components/surveys/PublicSurveyFrame";
import { getDraft, getParticipation, getPublicDefinition, saveDraft, submitQuestionnaire } from "@/lib/api/public/surveys";
import { ApiError } from "@/lib/api/client";
import { useAutosave } from "@/lib/hooks/useAutosave";
import { useSurveyProgress } from "@/lib/hooks/useSurveyProgress";
import type { Draft, DraftAnswer, PublicDefinition, PublicQuestion, PublicRoute } from "@/lib/types/public-survey";
import { evaluatePublicVisibility, questionComplete } from "@/lib/validation/publicSurvey";

export function PublicQuestionnaire({ route }: { route: PublicRoute }) {
  const router = useRouter();
  const base = `/s/${route.campaignSlug}/${route.institutionSlug}/${route.token}`;
  const [definition, setDefinition] = useState<PublicDefinition | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [answers, setAnswers] = useState<Record<number, DraftAnswer>>({});
  const [sectionIndex, setSectionIndex] = useState(0);
  const [reviewing, setReviewing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [saveError, setSaveError] = useState("");
  const idempotencyKey = useRef<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const session = (await getParticipation(route)).data;
        if (session.status === "submitted") return router.replace(`${base}/completion`);
        if (session.status !== "in_progress") return router.replace(`${base}/verify`);
        const [definitionResult, draftResult] = await Promise.all([getPublicDefinition(route), getDraft(route)]);
        setDefinition(definitionResult.data);
        setDraft(draftResult.data);
        setAnswers(Object.fromEntries(draftResult.data.answers.map((answer) => [answer.question_id, answer])));
        const visible = definitionResult.data.sections.filter((section) => draftResult.data.visible_section_ids.includes(section.id));
        const restored = visible.findIndex((section) => section.id === draftResult.data.last_section_id);
        if (restored >= 0) setSectionIndex(restored);
      } catch (reason) {
        setError(reason instanceof ApiError ? reason.message : "The questionnaire could not be loaded.");
      } finally { setLoading(false); }
    })();
  }, [base, route, router]);

  const visibility = useMemo(() => definition ? evaluatePublicVisibility(definition, answers) : null, [answers, definition]);
  const sections = useMemo(() => definition && visibility ? definition.sections.filter((section) => visibility.sectionIds.has(section.id)) : [], [definition, visibility]);
  const currentSection = sections[Math.min(sectionIndex, Math.max(0, sections.length - 1))];
  const answerList = useMemo(() => Object.values(answers).sort((left, right) => left.question_id - right.question_id), [answers]);
  const progress = useSurveyProgress(definition, answers, visibility);

  useEffect(() => {
    if (!definition || !visibility) return;
    // Visibility changes invalidate answers that the server will reject; pruning is the effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setAnswers((current) => {
      let changed = false;
      const next: Record<number, DraftAnswer> = {};
      for (const [rawId, answer] of Object.entries(current)) {
        const questionId = Number(rawId);
        if (!visibility.questionIds.has(questionId)) { changed = true; continue; }
        const available = visibility.availableOptions[questionId] ?? new Set<number>();
        let value = answer.value;
        if (value && "option_id" in value && !available.has(value.option_id)) { value = null; changed = true; }
        if (value && "option_ids" in value) {
          const filtered = value.option_ids.filter((id) => available.has(id));
          if (filtered.length !== value.option_ids.length) { value = filtered.length ? { option_ids: filtered } : null; changed = true; }
        }
        if (value && "matrix" in value) {
          const filtered = value.matrix.filter((item) => available.has(item.option_id));
          if (filtered.length !== value.matrix.length) { value = filtered.length ? { matrix: filtered } : null; changed = true; }
        }
        if (value || answer.comment_text) next[questionId] = { ...answer, value };
        else if (answer.value || answer.comment_text) changed = true;
      }
      return changed ? next : current;
    });
  }, [definition, visibility]);

  const performSave = useCallback(async (revision: number, lastSectionId: number | null, values: DraftAnswer[]) => {
    return (await saveDraft(route, { expected_revision: revision, last_section_id: lastSectionId, answers: values })).data;
  }, [route]);
  const onSaved = useCallback((saved: Draft) => { setDraft(saved); setSaveError(""); }, []);
  const onSaveError = useCallback((message: string) => { setSaveError(message); }, []);
  const autosave = useAutosave({
    enabled: Boolean(draft && definition),
    revision: draft?.revision ?? 1,
    lastSectionId: currentSection?.id ?? draft?.last_section_id ?? null,
    answers: answerList,
    save: performSave,
    onSaved,
    onError: onSaveError,
  });

  function update(questionId: number, value: DraftAnswer["value"], comment?: string | null) {
    setAnswers((current) => {
      const previous = current[questionId];
      const next = { question_id: questionId, value, comment_text: comment === undefined ? previous?.comment_text ?? null : comment };
      if (!next.value && !next.comment_text) { const copy = { ...current }; delete copy[questionId]; return copy; }
      return { ...current, [questionId]: next };
    });
  }
  async function navigate(next: number) { await autosave.flush(); setReviewing(false); setSectionIndex(Math.max(0, Math.min(next, sections.length - 1))); window.scrollTo({ top: 0, behavior: "smooth" }); }
  async function review() { await autosave.flush(); setReviewing(true); window.scrollTo({ top: 0, behavior: "smooth" }); }
  async function submit() {
    if (!definition || !visibility) return;
    setError("");
    const incomplete = definition.sections.flatMap((section) => section.questions).find((question) => visibility.questionIds.has(question.id) && question.is_required && question.question_type !== "information_block" && !questionComplete(question, answers[question.id]));
    if (incomplete) {
      const target = sections.findIndex((section) => section.questions.some((question) => question.id === incomplete.id));
      setSectionIndex(Math.max(0, target)); setReviewing(false); setError("Please complete all required questions before submitting."); return;
    }
    setSubmitting(true);
    try {
      await autosave.flush();
      idempotencyKey.current ??= crypto.randomUUID();
      await submitQuestionnaire(route, idempotencyKey.current);
      router.replace(`${base}/completion`);
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : "Your response could not be submitted."); setSubmitting(false); }
  }

  if (loading) return <PublicSurveyFrame><div className="py-24 text-center text-sm font-semibold text-slate-500">Loading your saved questionnaire…</div></PublicSurveyFrame>;
  if (error && !definition) return <PublicSurveyFrame compact><div className="rounded-2xl border border-red-200 bg-white p-8 text-center text-red-700">{error}</div></PublicSurveyFrame>;
  if (!definition || !draft || !visibility || sections.length === 0) return <PublicSurveyFrame compact><div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">This questionnaire has no visible sections for your verified role.</div></PublicSurveyFrame>;

  return <PublicSurveyFrame>
    <div className="mb-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"><div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-xs font-extrabold uppercase tracking-[0.16em] text-blue-600">{definition.campaign_name}</p><h1 className="mt-1 text-xl font-extrabold">{definition.questionnaire_name}</h1><p className="mt-1 text-xs text-slate-500">{definition.institution_name}</p></div><SaveIndicator state={autosave.state}/></div><div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-blue-600 transition-all" style={{width:`${progress.percent}%`}}/></div><div className="mt-2 flex justify-between text-xs font-semibold text-slate-500"><span>{progress.completed} of {progress.total} required items completed</span><span>{progress.percent}%</span></div></div>
    {(error||saveError)&&<div role="alert" className="mb-5 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-semibold text-red-700"><AlertCircle className="mt-0.5 size-4 shrink-0"/>{error||saveError}</div>}
    {reviewing?<Review definition={definition} answers={answers} visibility={visibility} onEdit={(index)=>void navigate(index)} onSubmit={()=>void submit()} submitting={submitting}/>:<section className="overflow-hidden rounded-[26px] border border-slate-200 bg-white shadow-sm"><header className="border-b border-slate-100 bg-gradient-to-r from-blue-50/90 to-white px-5 py-6 sm:px-8"><p className="text-xs font-extrabold uppercase tracking-[0.16em] text-blue-600">Section {sectionIndex+1} of {sections.length}</p><h2 className="mt-2 text-2xl font-extrabold tracking-tight">{currentSection.title}</h2>{currentSection.description&&<p className="mt-3 whitespace-pre-line text-sm leading-7 text-slate-600">{currentSection.description}</p>}</header><div className="divide-y divide-slate-100 px-5 sm:px-8">{currentSection.questions.filter((question)=>visibility.questionIds.has(question.id)).map((question)=><PublicQuestionField key={question.id} question={question} answer={answers[question.id]} available={visibility.availableOptions[question.id]??new Set()} onChange={(value)=>update(question.id,value)} onComment={(comment)=>update(question.id,answers[question.id]?.value??null,comment)}/>)}</div><footer className="flex flex-col-reverse gap-3 border-t border-slate-100 bg-slate-50 px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-8"><button disabled={sectionIndex===0||submitting} onClick={()=>void navigate(sectionIndex-1)} className="inline-flex h-11 items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-5 text-sm font-bold text-slate-700 disabled:opacity-40"><ArrowLeft className="size-4"/>Previous</button>{sectionIndex===sections.length-1?<button onClick={()=>void review()} className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 text-sm font-extrabold text-white">Review answers<Check className="size-4"/></button>:<button onClick={()=>void navigate(sectionIndex+1)} className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 text-sm font-extrabold text-white">Save and continue<ArrowRight className="size-4"/></button>}</footer></section>}
  </PublicSurveyFrame>;
}

function SaveIndicator({ state }: { state: string }) {
  const value = state === "saving" ? [LoaderCircle,"Saving…","text-blue-600"] : state === "offline" ? [WifiOff,"Offline / retrying","text-amber-600"] : state === "error" ? [RotateCcw,"Save failed","text-red-600"] : [CheckCircle2,"Saved","text-emerald-600"];
  const Icon = value[0] as typeof CheckCircle2;
  return <span className={`inline-flex items-center gap-2 text-xs font-bold ${value[2]}`}><Icon className={`size-4 ${state==="saving"?"animate-spin":""}`}/>{value[1] as string}</span>;
}

function PublicQuestionField({ question, answer, available, onChange, onComment }: { question: PublicQuestion; answer: DraftAnswer|undefined; available: Set<number>; onChange:(value:DraftAnswer["value"])=>void; onComment:(value:string|null)=>void }) {
  if(question.question_type==="information_block") return <div className="py-7"><div className="whitespace-pre-line rounded-2xl border border-blue-100 bg-blue-50/70 p-5 text-sm leading-7 text-slate-700">{question.prompt}</div></div>;
  const options=question.options.filter((option)=>available.has(option.id));
  function choose(optionId:number){if(question.question_type==="multiple_choice"){const current=answer?.value&&"option_ids"in answer.value?answer.value.option_ids:[];const clicked=question.options.find((option)=>option.id===optionId);const exclusions=new Set(question.options.filter((option)=>option.is_exclusion_option).map((option)=>option.id));let next:number[];if(clicked?.is_exclusion_option)next=[optionId];else{const ordinary=current.filter((id)=>!exclusions.has(id));next=ordinary.includes(optionId)?ordinary.filter((id)=>id!==optionId):question.max_choices&&ordinary.length>=question.max_choices?ordinary:[...ordinary,optionId];}onChange(next.length?{option_ids:next}:null);}else onChange({option_id:optionId});}
  function matrix(rowId:number,optionId:number){const current=answer?.value&&"matrix"in answer.value?answer.value.matrix:[];onChange({matrix:[...current.filter((item)=>item.row_id!==rowId),{row_id:rowId,option_id:optionId}].sort((a,b)=>a.row_id-b.row_id)});}
  return <div className="py-7"><div className="flex items-start gap-3">{question.code&&<span className="mt-0.5 rounded-md bg-slate-100 px-2 py-1 font-mono text-[11px] font-extrabold text-blue-700">{question.code}</span>}<div><p className="whitespace-pre-line text-[15px] font-bold leading-6 text-slate-900">{question.prompt}{question.is_required&&<span className="ml-1 text-red-500">*</span>}</p>{question.question_type==="multiple_choice"&&(question.min_choices||question.max_choices)&&<p className="mt-1 text-xs text-slate-500">Select{question.min_choices?` at least ${question.min_choices}`:""}{question.max_choices?` up to ${question.max_choices}`:""}.</p>}</div></div><div className="mt-4 sm:ml-12">
    {["short_text","long_text"].includes(question.question_type)&&(question.question_type==="long_text"?<textarea value={answer?.value&&"text"in answer.value?answer.value.text:""} onChange={(event)=>onChange(event.target.value?{text:event.target.value}:null)} maxLength={question.max_length??undefined} rows={5} className="w-full rounded-xl border border-slate-300 p-3 text-sm leading-6 outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" placeholder="Enter your response"/>:<input value={answer?.value&&"text"in answer.value?answer.value.text:""} onChange={(event)=>onChange(event.target.value?{text:event.target.value}:null)} maxLength={question.max_length??undefined} className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" placeholder="Enter your response"/>)}
    {question.question_type!=="matrix"&&options.length>0&&<div className="grid gap-2.5 sm:grid-cols-2">{options.map((option)=>{const selected=answer?.value?("option_id"in answer.value?answer.value.option_id===option.id:"option_ids"in answer.value?answer.value.option_ids.includes(option.id):false):false;return <label key={option.id} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 text-sm leading-5 ${selected?"border-blue-300 bg-blue-50 text-blue-950":"border-slate-200 hover:border-slate-300"}`}><input type={question.question_type==="multiple_choice"?"checkbox":"radio"} name={`question-${question.id}`} checked={selected} onChange={()=>choose(option.id)} className="mt-0.5"/><span>{option.label}</span></label>})}</div>}
    {question.question_type==="matrix"&&<div className="overflow-x-auto rounded-xl border border-slate-200"><table className="w-full min-w-[720px] border-collapse text-sm"><thead><tr className="bg-slate-50"><th className="w-2/5 border-b border-slate-200 p-3 text-left text-xs font-bold uppercase text-slate-500">Item</th>{options.map((option)=><th key={option.id} className="border-b border-slate-200 p-3 text-center text-xs font-semibold text-slate-600">{option.label}</th>)}</tr></thead><tbody>{question.matrix_rows.map((row)=><tr key={row.id} className="border-b border-slate-100 last:border-0"><td className="p-3 font-medium text-slate-700">{row.label}</td>{options.map((option)=><td key={option.id} className="p-3 text-center"><input type="radio" name={`matrix-${question.id}-${row.id}`} checked={Boolean(answer?.value&&"matrix"in answer.value&&answer.value.matrix.some((item)=>item.row_id===row.id&&item.option_id===option.id))} onChange={()=>matrix(row.id,option.id)} aria-label={`${row.label}: ${option.label}`}/></td>)}</tr>)}</tbody></table></div>}
    {question.comments_enabled&&<div className="mt-4"><textarea value={answer?.comment_text??""} onChange={(event)=>onComment(event.target.value||null)} maxLength={2000} rows={3} placeholder={question.comments_prompt??"Optional comment"} className="w-full rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm leading-6 outline-none focus:border-blue-500 focus:bg-white"/><p className="mt-1 text-[11px] text-slate-400">Do not include your name, email address, admission number, or contact details.</p></div>}
  </div></div>;
}

function Review({definition,answers,visibility,onEdit,onSubmit,submitting}:{definition:PublicDefinition;answers:Record<number,DraftAnswer>;visibility:ReturnType<typeof evaluatePublicVisibility>;onEdit:(index:number)=>void;onSubmit:()=>void;submitting:boolean}){
  const sections=definition.sections.filter((section)=>visibility.sectionIds.has(section.id));
  return <section className="rounded-[26px] border border-slate-200 bg-white p-5 shadow-sm sm:p-8"><p className="text-xs font-extrabold uppercase tracking-[0.16em] text-blue-600">Final review</p><h2 className="mt-2 text-2xl font-extrabold">Review your visible answers</h2><p className="mt-2 text-sm leading-6 text-slate-500">Only the answers shown below will be submitted. You cannot change your response after submission.</p><div className="mt-7 space-y-5">{sections.map((section,index)=><div key={section.id} className="overflow-hidden rounded-2xl border border-slate-200"><div className="flex items-center justify-between bg-slate-50 px-4 py-3"><h3 className="font-extrabold">{section.title}</h3><button onClick={()=>onEdit(index)} className="text-xs font-bold text-blue-600">Edit section</button></div><div className="divide-y divide-slate-100">{section.questions.filter((question)=>visibility.questionIds.has(question.id)&&question.question_type!=="information_block").map((question)=><div key={question.id} className="p-4"><p className="text-sm font-bold text-slate-800">{question.prompt}</p><p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-600">{answerLabel(question,answers[question.id])}</p>{answers[question.id]?.comment_text&&<p className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-500">Comment: {answers[question.id].comment_text}</p>}</div>)}</div></div>)}</div><button disabled={submitting} onClick={onSubmit} className="mt-7 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 text-sm font-extrabold text-white disabled:opacity-50">{submitting?<LoaderCircle className="size-4 animate-spin"/>:<Send className="size-4"/>}Submit final response</button></section>;
}

function answerLabel(question:PublicQuestion,answer:DraftAnswer|undefined){const value=answer?.value;if(!value)return "Not answered";if("text"in value)return value.text||"Not answered";if("option_id"in value)return question.options.find((option)=>option.id===value.option_id)?.label??"Selected answer";if("option_ids"in value)return value.option_ids.map((id)=>question.options.find((option)=>option.id===id)?.label).filter(Boolean).join(", ")||"Not answered";return value.matrix.map((entry)=>`${question.matrix_rows.find((row)=>row.id===entry.row_id)?.label}: ${question.options.find((option)=>option.id===entry.option_id)?.label}`).join("\n");}
