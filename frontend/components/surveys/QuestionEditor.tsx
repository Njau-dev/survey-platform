"use client";

import { ArrowDown, ArrowUp, Copy, Save, Trash2 } from "lucide-react";
import { useState } from "react";

import { OptionEditor } from "@/components/surveys/OptionEditor";
import { RuleEditor } from "@/components/surveys/RuleEditor";
import { deleteQuestion, duplicateQuestion, moveQuestion, updateQuestion } from "@/lib/api/admin/templates";
import { QUESTION_TYPES, roleLabel, SURVEY_ROLES, type QuestionType, type SurveyQuestion, type SurveyTemplate } from "@/lib/types/survey";

type Props = {
  template: SurveyTemplate;
  question: SurveyQuestion;
  first: boolean;
  last: boolean;
  onChange: (template: SurveyTemplate) => void;
  onReload: () => Promise<void>;
  onError: (message: string) => void;
};

const OPTION_TYPES: QuestionType[] = [
  "single_choice", "multiple_choice", "rating_scale", "agreement_scale",
  "satisfaction_scale", "ease_scale", "frequency_scale", "likelihood_scale", "matrix",
];

export function QuestionEditor({ template, question, first, last, onChange, onReload, onError }: Props) {
  const [open, setOpen] = useState(true);
  const [prompt, setPrompt] = useState(question.prompt);
  const [code, setCode] = useState(question.code ?? "");
  const [type, setType] = useState<QuestionType>(question.question_type);
  const [required, setRequired] = useState(question.is_required);
  const [comments, setComments] = useState(question.comments_enabled);
  const [commentsPrompt, setCommentsPrompt] = useState(question.comments_prompt ?? "Tell us more about your experience.");
  const [roles, setRoles] = useState<string[]>(question.roles);
  const [min, setMin] = useState(question.min_choices?.toString() ?? "");
  const [max, setMax] = useState(question.max_choices?.toString() ?? "");
  const [maxLength, setMaxLength] = useState(question.max_length?.toString() ?? "");
  const [filterSource, setFilterSource] = useState(question.option_filter_source_question_id?.toString() ?? "");
  const [scale, setScale] = useState(question.scale_kind ?? "agreement");
  const [busy, setBusy] = useState(false);

  const eligibleSources = template.sections.flatMap((section) => section.questions).filter(
    (item) => item.id !== question.id && item.question_type === "multiple_choice",
  );

  async function perform(action: () => Promise<{ data: SurveyTemplate }>) {
    setBusy(true);
    try { onChange((await action()).data); }
    catch (error) { onError(error instanceof Error ? error.message : "The question could not be changed."); }
    finally { setBusy(false); }
  }

  async function save() {
    await perform(() => updateQuestion(question.id, {
      code: type === "information_block" ? null : code.trim() || null,
      prompt: prompt.trim(),
      question_type: type,
      is_required: type === "information_block" ? false : required,
      comments_enabled: OPTION_TYPES.includes(type) ? comments : false,
      comments_prompt: OPTION_TYPES.includes(type) && comments ? commentsPrompt.trim() || null : null,
      min_choices: type === "multiple_choice" && min ? Number(min) : null,
      max_choices: type === "multiple_choice" && max ? Number(max) : null,
      max_length: ["short_text", "long_text"].includes(type) && maxLength ? Number(maxLength) : null,
      scale_kind: type === "matrix" ? scale : null,
      option_filter_source_question_id: type === "single_choice" && filterSource ? Number(filterSource) : null,
      roles,
      expected_revision: template.revision,
    }));
  }

  async function remove() {
    if (!window.confirm(`Delete “${question.prompt.slice(0, 80)}”?`)) return;
    setBusy(true);
    try { await deleteQuestion(question.id, template.revision); await onReload(); }
    catch (error) {
      if (error instanceof Error && window.confirm(`${error.message}\n\nDelete the question and its dependent rules?`)) {
        try { await deleteQuestion(question.id, template.revision, true); await onReload(); }
        catch (second) { onError(second instanceof Error ? second.message : "Could not delete question."); }
      } else onError(error instanceof Error ? error.message : "Could not delete question.");
    } finally { setBusy(false); }
  }

  function toggleRole(role: string) {
    setRoles((current) => current.includes(role) ? current.filter((item) => item !== role) : [...current, role]);
  }

  return <article className="rounded-2xl border border-slate-200 bg-white shadow-sm">
    <div className="flex items-start gap-3 p-4">
      <button type="button" onClick={() => setOpen(!open)} className="min-w-0 flex-1 text-left">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-blue-50 px-2 py-1 text-[11px] font-extrabold uppercase text-blue-700">{question.code || `Q${question.position}`}</span>
          <span className="text-xs font-semibold text-slate-400">{QUESTION_TYPES.find((item) => item.value === question.question_type)?.label}</span>
        </div>
        <p className="mt-2 line-clamp-2 text-sm font-semibold leading-6 text-slate-800">{question.prompt}</p>
      </button>
      <div className="flex shrink-0 items-center">
        <IconButton disabled={first || busy} title="Move up" onClick={() => void perform(() => moveQuestion(question.id, "up", template.revision))}><ArrowUp className="size-4"/></IconButton>
        <IconButton disabled={last || busy} title="Move down" onClick={() => void perform(() => moveQuestion(question.id, "down", template.revision))}><ArrowDown className="size-4"/></IconButton>
        <IconButton disabled={busy} title="Duplicate" onClick={() => void perform(() => duplicateQuestion(question.id, template.revision))}><Copy className="size-4"/></IconButton>
        <IconButton disabled={busy} title="Delete" danger onClick={() => void remove()}><Trash2 className="size-4"/></IconButton>
      </div>
    </div>
    {open && <div className="border-t border-slate-100 p-4">
      <div className="grid gap-4 lg:grid-cols-[140px_1fr]">
        <FieldLabel label="Question code"><input disabled={type === "information_block"} value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder={type === "information_block" ? "Not used" : "e.g. I1"} className="h-10 w-full rounded-lg border border-slate-300 px-3 text-sm font-normal normal-case disabled:bg-slate-50"/></FieldLabel>
        <FieldLabel label="Prompt"><textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={3} className="w-full rounded-lg border border-slate-300 p-3 text-sm font-normal normal-case leading-6"/></FieldLabel>
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <FieldLabel label="Type"><select value={type} onChange={(event) => setType(event.target.value as QuestionType)} className="h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm font-normal text-slate-800">{QUESTION_TYPES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></FieldLabel>
        {type === "matrix" && <FieldLabel label="Shared scale"><select value={scale} disabled={question.options.length > 0} onChange={(event) => setScale(event.target.value)} className="h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm font-normal text-slate-800 disabled:bg-slate-50">{["agreement", "satisfaction", "ease", "frequency", "likelihood", "custom"].map((item) => <option key={item} value={item}>{item.replace("_", " ")}</option>)}</select></FieldLabel>}
        {type === "multiple_choice" && <><NumberField label="Min choices" value={min} setValue={setMin}/><NumberField label="Max choices" value={max} setValue={setMax}/></>}
        {["short_text", "long_text"].includes(type) && <NumberField label="Max length" value={maxLength} setValue={setMaxLength}/>} 
        {type !== "information_block" && <label className="flex items-center gap-2 self-end pb-3 text-sm font-semibold text-slate-700"><input type="checkbox" checked={required} onChange={(event) => setRequired(event.target.checked)}/>Required</label>}
        {OPTION_TYPES.includes(type) && <label className="flex items-center gap-2 self-end pb-3 text-sm font-semibold text-slate-700"><input type="checkbox" checked={comments} onChange={(event) => setComments(event.target.checked)}/>Allow comments</label>}
      </div>
      {OPTION_TYPES.includes(type) && comments && <FieldLabel label="Comments prompt" className="mt-4 block"><input value={commentsPrompt} onChange={(event) => setCommentsPrompt(event.target.value)} className="h-10 w-full rounded-lg border border-slate-300 px-3 text-sm font-normal normal-case"/></FieldLabel>}
      {type === "single_choice" && eligibleSources.length > 0 && <FieldLabel label="Filter options by answer to" className="mt-4 block"><select value={filterSource} onChange={(event) => setFilterSource(event.target.value)} className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-800"><option value="">No dependent filtering</option>{eligibleSources.map((item) => <option key={item.id} value={item.id}>{item.code ? `${item.code} · ` : ""}{item.prompt}</option>)}</select></FieldLabel>}
      <div className="mt-4">
        <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Visible to roles</p>
        <div className="mt-2 flex flex-wrap gap-2">{SURVEY_ROLES.map((role) => <button type="button" key={role} onClick={() => toggleRole(role)} className={`rounded-full px-3 py-1.5 text-xs font-bold ring-1 ${roles.includes(role) ? "bg-blue-600 text-white ring-blue-600" : "bg-white text-slate-600 ring-slate-200"}`}>{roleLabel(role)}</button>)}</div>
        <p className="mt-2 text-xs text-slate-400">No selected roles means the question inherits its section visibility.</p>
      </div>
      <div className="mt-4 flex justify-end"><button disabled={busy || !prompt.trim()} onClick={() => void save()} className="inline-flex h-10 items-center gap-2 rounded-lg bg-blue-600 px-4 text-sm font-bold text-white disabled:opacity-50"><Save className="size-4"/>Save question</button></div>
      {OPTION_TYPES.includes(type) && <OptionEditor template={template} question={question} revision={template.revision} onChange={onChange} onReload={onReload} onError={onError}/>} 
      {!(["matrix", "information_block"] as QuestionType[]).includes(type) && <RuleEditor template={template} question={question} onChange={onChange} onReload={onReload} onError={onError}/>} 
    </div>}
  </article>;
}

function FieldLabel({ label, className = "", children }: { label: string; className?: string; children: React.ReactNode }) {
  return <label className={`text-xs font-bold uppercase tracking-wide text-slate-500 ${className}`}>{label}<span className="mt-2 block">{children}</span></label>;
}

function NumberField({ label, value, setValue }: { label: string; value: string; setValue: (value: string) => void }) {
  return <FieldLabel label={label}><input type="number" min="1" value={value} onChange={(event) => setValue(event.target.value)} className="h-10 w-full rounded-lg border border-slate-300 px-3 text-sm font-normal text-slate-800"/></FieldLabel>;
}

function IconButton({ children, danger = false, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { danger?: boolean }) {
  return <button type="button" {...props} className={`p-2 text-slate-400 disabled:opacity-20 ${danger ? "hover:text-red-600" : "hover:text-blue-600"}`}>{children}</button>;
}
