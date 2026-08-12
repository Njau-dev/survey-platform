"use client";

import { Eye, RefreshCw, ShieldCheck } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { previewTemplate } from "@/lib/api/admin/templates";
import { roleLabel, SURVEY_ROLES, type SurveyQuestion, type SurveyRole, type SurveyTemplate } from "@/lib/types/survey";

type Answer = { question_id: number; option_ids: number[]; text: string | null };
type PreviewResult = {
  visible_section_ids: number[];
  visible_question_ids: number[];
  available_option_ids: Record<string, number[]>;
};

export function FullQuestionnairePreview({ template, onError }: { template: SurveyTemplate; onError: (message: string) => void }) {
  const [role, setRole] = useState<SurveyRole>("system_administrator");
  const [answers, setAnswers] = useState<Record<number, Answer>>({});
  const [matrixAnswers, setMatrixAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<PreviewResult | null>(null);
  const [calculating, setCalculating] = useState(false);

  async function calculate() {
    setCalculating(true);
    try { setResult((await previewTemplate(template.id, role, Object.values(answers))).data); }
    catch (reason) { onError(reason instanceof Error ? reason.message : "The role preview could not be calculated."); }
    finally { setCalculating(false); }
  }

  // Preview answers are temporary and recalculated server-side; nothing is persisted.
  useEffect(() => {
    const timer = window.setTimeout(() => void calculate(), 150);
    return () => window.clearTimeout(timer);
  }, [answers, role, template.revision]); // eslint-disable-line react-hooks/exhaustive-deps

  const visibleSections = useMemo(() => new Set(result?.visible_section_ids ?? template.sections.map((section) => section.id)), [result, template.sections]);
  const visibleQuestions = useMemo(() => new Set(result?.visible_question_ids ?? template.sections.flatMap((section) => section.questions.map((question) => question.id))), [result, template.sections]);
  const sections = template.sections.filter((section) => visibleSections.has(section.id));
  const answerableCount = sections.reduce((total, section) => total + section.questions.filter((question) => visibleQuestions.has(question.id) && question.question_type !== "information_block").length, 0);

  function choose(question: SurveyQuestion, optionId: number) {
    setAnswers((current) => {
      const previous = current[question.id]?.option_ids ?? [];
      let selected = [optionId];
      if (question.question_type === "multiple_choice") {
        const clicked = question.options.find((option) => option.id === optionId);
        const exclusionIds = new Set(question.options.filter((option) => option.is_exclusion_option).map((option) => option.id));
        if (clicked?.is_exclusion_option) selected = [optionId];
        else {
          const ordinary = previous.filter((id) => !exclusionIds.has(id));
          selected = ordinary.includes(optionId)
            ? ordinary.filter((id) => id !== optionId)
            : question.max_choices && ordinary.length >= question.max_choices ? ordinary : [...ordinary, optionId];
        }
      }
      return { ...current, [question.id]: { question_id: question.id, option_ids: selected, text: null } };
    });
  }

  function enterText(question: SurveyQuestion, value: string) {
    setAnswers((current) => ({ ...current, [question.id]: { question_id: question.id, option_ids: [], text: value } }));
  }

  function changeRole(value: SurveyRole) {
    setRole(value);
    setAnswers({});
    setMatrixAnswers({});
  }

  return <div className="space-y-5">
    <div className="sticky top-[92px] z-20 rounded-2xl border border-slate-200 bg-white/95 p-4 shadow-[0_8px_30px_rgba(16,24,40,0.08)] backdrop-blur-xl">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-start gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600"><Eye className="size-5" /></span>
          <div><p className="font-bold text-slate-900">Respondent preview</p><p className="mt-1 text-xs text-slate-500">Answers are temporary and only simulate visibility rules.</p></div>
        </div>
        <label className="flex flex-col gap-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-500 sm:flex-row sm:items-center sm:gap-3">
          Preview as
          <select value={role} onChange={(event) => changeRole(event.target.value as SurveyRole)} className="h-10 min-w-64 rounded-xl border border-slate-300 bg-white px-3 text-sm font-semibold normal-case tracking-normal text-slate-800">
            {SURVEY_ROLES.map((item) => <option key={item} value={item}>{roleLabel(item)}</option>)}
          </select>
          {calculating && <RefreshCw className="size-4 animate-spin text-blue-500" />}
        </label>
      </div>
    </div>

    <div className="mx-auto max-w-7xl overflow-hidden rounded-[28px] border border-slate-200 bg-[#f7f9fc] shadow-[0_24px_80px_rgba(16,24,40,0.10)]">
      <header className="relative overflow-hidden bg-[#0f3f8c] px-6 py-10 text-white sm:px-10 sm:py-14">
        <div className="absolute -right-24 -top-24 size-72 rounded-full bg-blue-400/20" />
        <div className="absolute -bottom-32 right-24 size-64 rounded-full bg-cyan-300/10" />
        <div className="relative max-w-3xl">
          <div className="mb-5 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-blue-200"><ShieldCheck className="size-4" />TVET Prime questionnaire</div>
          <h2 className="text-3xl font-extrabold leading-tight tracking-[-0.03em] sm:text-4xl">{template.name}</h2>
          {template.description && <p className="mt-4 whitespace-pre-line text-sm leading-7 text-blue-100 sm:text-base">{template.description}</p>}
          <div className="mt-7 flex flex-wrap gap-2 text-xs font-semibold text-blue-100"><span className="rounded-full bg-white/10 px-3 py-1.5">{sections.length} visible sections</span><span className="rounded-full bg-white/10 px-3 py-1.5">{answerableCount} questions</span><span className="rounded-full bg-white/10 px-3 py-1.5">Preview: {roleLabel(role)}</span></div>
        </div>
      </header>

      <div className="border-b border-slate-200 bg-white px-6 py-5 sm:px-10">
        <p className="text-[10px] font-extrabold uppercase tracking-[0.18em] text-slate-400">Verified respondent context</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <ContextValue label="Institution" value="Supplied by campaign link" />
          <ContextValue label="Department" value="Supplied after verification" />
          <ContextValue label="Primary role" value={roleLabel(role)} />
        </div>
        <p className="mt-3 text-[11px] leading-5 text-slate-400">These values provide A1–A3 context but are not stored as ordinary questionnaire answers.</p>
      </div>

      <main className="space-y-8 p-4 sm:p-8">
        {sections.map((section, sectionIndex) => {
          const questions = section.questions.filter((question) => visibleQuestions.has(question.id));
          return <section key={section.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-100 bg-gradient-to-r from-blue-50/80 to-white px-5 py-5 sm:px-7">
              <div className="flex items-center gap-3"><span className="grid size-9 shrink-0 place-items-center rounded-xl bg-blue-600 text-xs font-extrabold text-white">{sectionIndex + 1}</span><div><p className="text-[10px] font-extrabold uppercase tracking-[0.18em] text-blue-600">Section {section.position}</p><h3 className="mt-1 text-xl font-extrabold text-slate-950">{section.title}</h3></div></div>
              {section.description && <p className="mt-4 whitespace-pre-line text-sm leading-6 text-slate-600">{section.description}</p>}
            </div>
            <div className="divide-y divide-slate-100 px-5 sm:px-7">
              {questions.map((question) => <FullQuestion key={question.id} question={question} answer={answers[question.id]} availableOptionIds={new Set(result?.available_option_ids[String(question.id)] ?? question.options.map((option) => option.id))} matrixAnswers={matrixAnswers} onChoose={choose} onText={enterText} onMatrix={(rowId, optionId) => setMatrixAnswers((current) => ({ ...current, [`${question.id}:${rowId}`]: optionId }))} />)}
              {questions.length === 0 && <p className="py-8 text-center text-sm text-slate-400">No questions are visible in this section for the selected role.</p>}
            </div>
          </section>;
        })}
        {sections.length === 0 && <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">No questionnaire sections are visible for this role.</div>}
      </main>

      <footer className="border-t border-slate-200 bg-white px-6 py-6 text-center"><p className="text-sm font-bold text-slate-800">End of questionnaire preview</p><p className="mt-1 text-xs text-slate-500">No answers entered here are saved or submitted.</p></footer>
    </div>
  </div>;
}

function ContextValue({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3"><p className="text-[10px] font-bold uppercase tracking-wide text-slate-400">{label}</p><p className="mt-1 text-sm font-semibold text-slate-700">{value}</p></div>;
}

function FullQuestion({ question, answer, availableOptionIds, matrixAnswers, onChoose, onText, onMatrix }: { question: SurveyQuestion; answer: Answer | undefined; availableOptionIds: Set<number>; matrixAnswers: Record<string, number>; onChoose: (question: SurveyQuestion, optionId: number) => void; onText: (question: SurveyQuestion, value: string) => void; onMatrix: (rowId: number, optionId: number) => void }) {
  if (question.question_type === "information_block") return <div className="py-7"><div className="rounded-2xl border border-blue-100 bg-blue-50/70 p-5 whitespace-pre-line text-sm leading-7 text-slate-700">{question.prompt}</div></div>;
  const options = question.options.filter((option) => availableOptionIds.has(option.id));
  return <div className="py-7">
    <div className="flex items-start gap-3"><span className="mt-0.5 rounded-md bg-slate-100 px-2 py-1 font-mono text-[11px] font-extrabold text-blue-700">{question.code}</span><div className="min-w-0 flex-1"><p className="whitespace-pre-line text-[15px] font-bold leading-6 text-slate-900">{question.prompt}{question.is_required && <span className="ml-1 text-red-500">*</span>}</p>{question.question_type === "multiple_choice" && (question.min_choices || question.max_choices) && <p className="mt-1.5 text-xs text-slate-500">Select{question.min_choices ? ` at least ${question.min_choices}` : ""}{question.max_choices ? ` up to ${question.max_choices}` : ""}.</p>}</div></div>
    <div className="ml-0 mt-4 sm:ml-12">
      {["short_text", "long_text"].includes(question.question_type) && (question.question_type === "long_text" ? <textarea value={answer?.text ?? ""} onChange={(event) => onText(question, event.target.value)} maxLength={question.max_length ?? undefined} rows={5} placeholder="Enter your response" className="w-full rounded-xl border border-slate-300 p-3 text-sm leading-6 outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" /> : <input value={answer?.text ?? ""} onChange={(event) => onText(question, event.target.value)} maxLength={question.max_length ?? undefined} placeholder="Enter your response" className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" />)}
      {question.question_type !== "matrix" && options.length > 0 && <div className="grid gap-2.5 sm:grid-cols-2">{options.map((option) => { const selected = answer?.option_ids.includes(option.id) ?? false; return <label key={option.id} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 text-sm leading-5 transition ${selected ? "border-blue-300 bg-blue-50 text-blue-950" : "border-slate-200 bg-white text-slate-700 hover:border-slate-300"}`}><input type={question.question_type === "multiple_choice" ? "checkbox" : "radio"} name={`question-${question.id}`} checked={selected} onChange={() => onChoose(question, option.id)} className="mt-0.5" /><span>{option.label}{option.is_exclusion_option && <small className="ml-1 text-slate-400">(not scored)</small>}</span></label>; })}</div>}
      {question.question_type === "matrix" && <div className="overflow-x-auto rounded-xl border border-slate-200"><table className="min-w-[720px] w-full border-collapse text-sm"><thead><tr className="bg-slate-50"><th className="w-2/5 border-b border-slate-200 p-3 text-left text-xs font-bold uppercase tracking-wide text-slate-500">Item</th>{options.map((option) => <th key={option.id} className="border-b border-slate-200 p-3 text-center text-xs font-semibold text-slate-600">{option.label}</th>)}</tr></thead><tbody>{question.matrix_rows.map((row) => <tr key={row.id} className="border-b border-slate-100 last:border-0"><td className="p-3 font-medium leading-5 text-slate-700"><span className="mr-2 font-mono text-[10px] font-bold text-blue-600">{row.code}</span>{row.label}</td>{options.map((option) => <td key={option.id} className="p-3 text-center"><input type="radio" name={`matrix-${question.id}-${row.id}`} checked={matrixAnswers[`${question.id}:${row.id}`] === option.id} onChange={() => onMatrix(row.id, option.id)} aria-label={`${row.label}: ${option.label}`} /></td>)}</tr>)}</tbody></table></div>}
      {question.comments_enabled && <textarea rows={3} placeholder={question.comments_prompt ?? "Optional comment"} className="mt-4 w-full rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm leading-6 outline-none focus:border-blue-500 focus:bg-white focus:ring-4 focus:ring-blue-100" />}
    </div>
  </div>;
}
