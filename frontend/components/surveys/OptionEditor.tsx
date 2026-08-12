"use client";

import { ArrowDown, ArrowUp, CirclePlus, Save, Trash2 } from "lucide-react";
import { useState } from "react";

import {
  createMatrixRow,
  createOption,
  deleteMatrixRow,
  deleteOption,
  moveMatrixRow,
  moveOption,
  updateMatrixRow,
  updateOption,
} from "@/lib/api/admin/templates";
import type { SurveyQuestion, SurveyTemplate } from "@/lib/types/survey";

type Props = {
  template: SurveyTemplate;
  question: SurveyQuestion;
  revision: number;
  onChange: (template: SurveyTemplate) => void;
  onReload: () => Promise<void>;
  onError: (message: string) => void;
};

export function OptionEditor({ template, question, revision, onChange, onReload, onError }: Props) {
  const matrix = question.question_type === "matrix";
  const sourceOptions = template.sections.flatMap((section) => section.questions).find((item) => item.id === question.option_filter_source_question_id)?.options ?? [];
  const [label, setLabel] = useState("");
  const [code, setCode] = useState("");
  const [newSource, setNewSource] = useState("");
  const [newExclusive, setNewExclusive] = useState(false);
  const [busy, setBusy] = useState(false);
  const predefined = ["agreement_scale", "satisfaction_scale", "ease_scale", "frequency_scale", "likelihood_scale"].includes(question.question_type);

  async function perform(action: () => Promise<{ data: SurveyTemplate }>) {
    setBusy(true);
    try { onChange((await action()).data); } catch (error) { onError(error instanceof Error ? error.message : "The change could not be saved."); }
    finally { setBusy(false); }
  }

  async function add() {
    if (!label.trim()) return;
    if (matrix) {
      if (!code.trim()) return onError("A matrix row code is required.");
      await perform(() => createMatrixRow(question.id, { code: code.trim(), label: label.trim(), expected_revision: revision }));
      setCode("");
    } else {
      if (sourceOptions.length > 0 && !newSource) return onError("Map this option to a source answer.");
      await perform(() => createOption(question.id, { label: label.trim(), score: null, is_exclusion_option: newExclusive, source_option_id: newSource ? Number(newSource) : null, expected_revision: revision }));
      setNewSource("");
      setNewExclusive(false);
    }
    setLabel("");
  }

  return <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
    <div className="flex items-center justify-between"><div><h5 className="text-sm font-bold text-slate-800">{matrix ? "Matrix rows" : "Answer options"}</h5><p className="mt-1 text-xs text-slate-500">Order is used exactly as shown in the questionnaire.</p></div></div>
    <div className="mt-3 space-y-2">
      {(matrix ? question.matrix_rows : question.options).map((item, index) => matrix
        ? <MatrixRowItem key={item.id} row={item as SurveyQuestion["matrix_rows"][number]} first={index === 0} last={index === question.matrix_rows.length - 1} busy={busy} revision={revision} perform={perform} onReload={onReload} onError={onError}/>
        : <OptionItem key={item.id} option={item as SurveyQuestion["options"][number]} sourceOptions={sourceOptions} locked={predefined && !(item as SurveyQuestion["options"][number]).is_exclusion_option} first={index === 0} last={index === question.options.length - 1} busy={busy} revision={revision} perform={perform} onReload={onReload} onError={onError}/>) }
    </div>
    <div className="mt-3 flex flex-col gap-2 sm:flex-row">
      {matrix && <input value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder="Row code" className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm sm:w-32"/>}
      <input value={label} onChange={(event) => setLabel(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); void add(); } }} placeholder={matrix ? "Row label" : "Option label"} className="h-10 min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-sm"/>
      {!matrix&&sourceOptions.length>0&&<select value={newSource} onChange={(event)=>setNewSource(event.target.value)} className="h-10 rounded-lg border border-slate-300 bg-white px-2 text-xs"><option value="">Map to source…</option>{sourceOptions.map((item)=><option key={item.id} value={item.id}>{item.label}</option>)}</select>}
      {!matrix&&<label className="flex h-10 items-center gap-2 rounded-lg bg-white px-3 text-xs font-semibold text-slate-600 ring-1 ring-slate-200"><input type="checkbox" checked={newExclusive} onChange={(event)=>setNewExclusive(event.target.checked)}/>Not scored</label>}
      <button type="button" onClick={() => void add()} disabled={busy || !label.trim() || (predefined && !newExclusive)} className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-white px-4 text-sm font-bold text-blue-700 ring-1 ring-slate-200 disabled:opacity-50"><CirclePlus className="size-4"/>Add</button>
    </div>
  </div>;
}

type Action = (action: () => Promise<{ data: SurveyTemplate }>) => Promise<void>;

function OptionItem({ option, sourceOptions, locked, first, last, busy, revision, perform, onReload, onError }: { option: SurveyQuestion["options"][number]; sourceOptions: SurveyQuestion["options"]; locked: boolean; first: boolean; last: boolean; busy: boolean; revision: number; perform: Action; onReload: () => Promise<void>; onError: (message: string) => void }) {
  const [value, setValue] = useState(option.label); const [score, setScore] = useState(option.score?.toString() ?? ""); const [exclusive, setExclusive] = useState(option.is_exclusion_option); const [source,setSource]=useState(option.source_option_id?.toString()??"");
  async function remove() { if (!window.confirm(`Delete “${option.label}”?`)) return; try { await deleteOption(option.id, revision); await onReload(); } catch (error) { onError(error instanceof Error ? error.message : "Could not delete option."); } }
  return <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white p-2">
    <div className="flex"><button disabled={first||busy||locked} onClick={() => void perform(() => moveOption(option.id,"up",revision))} className="p-1.5 text-slate-400 disabled:opacity-25"><ArrowUp className="size-4"/></button><button disabled={last||busy||locked} onClick={() => void perform(() => moveOption(option.id,"down",revision))} className="p-1.5 text-slate-400 disabled:opacity-25"><ArrowDown className="size-4"/></button></div>
    <input disabled={locked} value={value} onChange={(event)=>setValue(event.target.value)} className="h-9 min-w-44 flex-1 rounded-lg border border-slate-200 px-2 text-sm disabled:bg-slate-50"/>
    <input disabled={locked} value={score} onChange={(event)=>setScore(event.target.value)} type="number" placeholder="Score" className="h-9 w-20 rounded-lg border border-slate-200 px-2 text-sm disabled:bg-slate-50"/>
    {sourceOptions.length>0&&<select value={source} onChange={(event)=>setSource(event.target.value)} className="h-9 max-w-44 rounded-lg border border-slate-200 bg-white px-2 text-xs"><option value="">Map to source…</option>{sourceOptions.map((item)=><option key={item.id} value={item.id}>{item.label}</option>)}</select>}
    <label className="flex items-center gap-2 px-1 text-xs font-semibold text-slate-600"><input disabled={locked} type="checkbox" checked={exclusive} onChange={(event)=>setExclusive(event.target.checked)}/>Exclusive</label>
    <button disabled={busy||locked||!value.trim()} onClick={() => void perform(() => updateOption(option.id,{ label:value.trim(), score:score===""?null:Number(score), is_exclusion_option:exclusive, source_option_id:source?Number(source):null, expected_revision:revision }))} className="p-2 text-blue-600 disabled:opacity-25"><Save className="size-4"/></button>
    <button disabled={busy||locked} onClick={() => void remove()} className="p-2 text-red-500 disabled:opacity-25"><Trash2 className="size-4"/></button>
  </div>;
}

function MatrixRowItem({ row, first, last, busy, revision, perform, onReload, onError }: { row: SurveyQuestion["matrix_rows"][number]; first: boolean; last: boolean; busy: boolean; revision: number; perform: Action; onReload: () => Promise<void>; onError: (message: string) => void }) {
  const [label,setLabel]=useState(row.label); const [code,setCode]=useState(row.code);
  async function remove(){if(!window.confirm(`Delete row “${row.label}”?`))return;try{await deleteMatrixRow(row.id,revision);await onReload();}catch(error){onError(error instanceof Error?error.message:"Could not delete row.");}}
  return <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white p-2"><div className="flex"><button disabled={first||busy} onClick={()=>void perform(()=>moveMatrixRow(row.id,"up",revision))} className="p-1.5 text-slate-400 disabled:opacity-25"><ArrowUp className="size-4"/></button><button disabled={last||busy} onClick={()=>void perform(()=>moveMatrixRow(row.id,"down",revision))} className="p-1.5 text-slate-400 disabled:opacity-25"><ArrowDown className="size-4"/></button></div><input value={code} onChange={(e)=>setCode(e.target.value.toUpperCase())} className="h-9 w-24 rounded-lg border border-slate-200 px-2 text-sm"/><input value={label} onChange={(e)=>setLabel(e.target.value)} className="h-9 min-w-44 flex-1 rounded-lg border border-slate-200 px-2 text-sm"/><button disabled={busy||!label.trim()||!code.trim()} onClick={()=>void perform(()=>updateMatrixRow(row.id,{code:code.trim(),label:label.trim(),expected_revision:revision}))} className="p-2 text-blue-600"><Save className="size-4"/></button><button disabled={busy} onClick={()=>void remove()} className="p-2 text-red-500"><Trash2 className="size-4"/></button></div>;
}
