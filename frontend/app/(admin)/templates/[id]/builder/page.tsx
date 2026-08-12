"use client";
/* eslint-disable react-hooks/set-state-in-effect, react-hooks/exhaustive-deps */

import { ArrowDown, ArrowLeft, ArrowUp, CirclePlus, Eye, EyeOff, Save, Trash2, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { PreviewPane } from "@/components/surveys/PreviewPane";
import { SectionEditor } from "@/components/surveys/SectionEditor";
import { ApiError } from "@/lib/api/client";
import { createSection, deleteSection, getTemplate, moveSection, updateTemplate } from "@/lib/api/admin/templates";
import type { SurveyTemplate } from "@/lib/types/survey";

export default function TemplateBuilderPage() {
  const id = Number(useParams<{ id: string }>().id);
  const [template, setTemplate] = useState<SurveyTemplate | null>(null);
  const [sectionId, setSectionId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);

  async function load() {
    try { const next = (await getTemplate(id)).data; setTemplate(next); setSectionId((current) => current && next.sections.some((s) => s.id === current) ? current : next.sections[0]?.id ?? null); } catch (reason) { setError(reason instanceof ApiError ? reason.message : "Could not load questionnaire builder."); }
  }

  useEffect(() => { void load(); }, [id]);

  function changed(next: SurveyTemplate) {
    setTemplate(next);
    setNotice("Changes saved");
    window.setTimeout(() => setNotice(""), 1800);
  }

  async function addSection() {
    if (!template || !newTitle.trim()) return; setBusy(true); setError(""); try { const next = (await createSection(template.id, { title: newTitle.trim(), roles: [], expected_revision: template.revision })).data; changed(next); setSectionId(next.sections.at(-1)?.id ?? null); setNewTitle(""); } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not add section."); } finally { setBusy(false); }
  }

  async function reorder(sectionId: number, direction: "up" | "down") {
    if (!template) return; setBusy(true); try { changed((await moveSection(sectionId, direction, template.revision)).data); } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not reorder section."); } finally { setBusy(false); }
  }

  async function remove(sectionId: number) {
    if (!template || !window.confirm("Delete this section and all of its questions?")) return; setBusy(true); try { await deleteSection(sectionId, template.revision); await load(); } catch (reason) { if (reason instanceof Error && window.confirm(`${reason.message}\n\nDelete the section and all dependent rules?`)) { try { await deleteSection(sectionId, template.revision, true); await load(); } catch (second) { setError(second instanceof Error ? second.message : "Could not delete section."); } } else setError(reason instanceof Error ? reason.message : "Could not delete section."); } finally { setBusy(false); }
  }

  async function saveTemplateName(name: string) {
    if (!template || !name.trim() || name === template.name) return; try { changed((await updateTemplate(template.id, { name: name.trim(), expected_revision: template.revision })).data); } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not rename template."); }
  }

  if (!template)
    return <div className="py-20 text-center text-sm text-slate-500">{error || "Loading questionnaire builder…"}</div>;

  const selected = template.sections.find((section) => section.id === sectionId) ?? null;

  return <div className="-mx-4 -my-5 min-h-[calc(100vh-5rem)] bg-slate-50 sm:-mx-6 lg:-mx-8"><header className="border-b border-slate-200 bg-white px-4 py-4 sm:px-6 lg:px-8"><div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between"><div className="flex min-w-0 items-center gap-3"><Link href={`/templates/${template.id}`} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"><ArrowLeft className="size-5" /></Link><div className="min-w-0"><input defaultValue={template.name} onBlur={(e) => void saveTemplateName(e.target.value)} className="w-full truncate border-0 bg-transparent p-0 text-lg font-extrabold text-slate-950 outline-none sm:text-xl" /><p className="mt-1 text-xs font-semibold text-slate-500">Draft builder · revision {template.revision} · {template.sections.reduce((sum, s) => sum + s.questions.length, 0)} questions</p></div></div><div className="flex flex-wrap items-center gap-2"><span className={`text-xs font-bold transition ${notice ? "text-emerald-600" : "text-transparent"}`}><Save className="mr-1 inline size-3" />{notice || "Saved"}</span><Link href={`/templates/${template.id}`} className="h-10 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-700">Validate & version</Link><button onClick={() => setPreview(!preview)} className="inline-flex h-10 items-center gap-2 rounded-xl bg-slate-900 px-4 text-sm font-bold text-white">{preview ? <EyeOff className="size-4" /> : <Eye className="size-4" />}{preview ? "Hide preview" : "Show preview"}</button></div></div>{error && <div className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700"><TriangleAlert className="mt-0.5 size-4 shrink-0" /><span>{error}</span><button onClick={() => setError("")} className="ml-auto font-bold">Dismiss</button></div>}</header><div className="grid min-h-[calc(100vh-10rem)] lg:grid-cols-[250px_minmax(0,1fr)]"><nav className="border-b border-slate-200 bg-white p-4 lg:border-r lg:border-b-0"><div className="lg:sticky lg:top-4"><div className="flex items-center justify-between"><h2 className="text-xs font-extrabold uppercase tracking-widest text-slate-500">Sections</h2><span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-bold text-slate-500">{template.sections.length}</span></div><div className="mt-3 max-h-72 space-y-1 overflow-y-auto lg:max-h-[calc(100vh-19rem)]">{template.sections.map((section, index) => <div key={section.id} className={`group flex items-center rounded-xl ${section.id === sectionId ? "bg-blue-50 ring-1 ring-blue-100" : "hover:bg-slate-50"}`}><button onClick={() => setSectionId(section.id)} className="min-w-0 flex-1 px-3 py-3 text-left"><span className={`text-[10px] font-extrabold uppercase tracking-wider ${section.id === sectionId ? "text-blue-600" : "text-slate-400"}`}>Section {index + 1}</span><span className="mt-1 block truncate text-sm font-bold text-slate-800">{section.title}</span><span className="mt-1 block text-[11px] text-slate-400">{section.questions.length} questions</span></button><div className="hidden pr-1 group-hover:block"><button disabled={index === 0 || busy} onClick={() => void reorder(section.id, "up")} className="block p-1 text-slate-400 disabled:opacity-20"><ArrowUp className="size-3" /></button><button disabled={index === template.sections.length - 1 || busy} onClick={() => void reorder(section.id, "down")} className="block p-1 text-slate-400 disabled:opacity-20"><ArrowDown className="size-3" /></button><button disabled={busy} onClick={() => void remove(section.id)} className="block p-1 text-red-400"><Trash2 className="size-3" /></button></div></div>)}</div><div className="mt-4 border-t border-slate-100 pt-4"><input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void addSection(); } }} placeholder="New section title" className="h-10 w-full rounded-xl border border-slate-300 px-3 text-sm" /><button disabled={busy || !newTitle.trim()} onClick={() => void addSection()} className="mt-2 inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl border border-blue-200 bg-blue-50 text-sm font-bold text-blue-700 disabled:opacity-50"><CirclePlus className="size-4" />Add section</button></div></div></nav><main className={`grid min-w-0 gap-5 p-4 sm:p-6 ${preview ? "2xl:grid-cols-[minmax(0,1fr)_420px]" : ""}`}><div className="min-w-0">{selected ? <SectionEditor key={`${selected.id}-${template.revision}`} template={template} section={selected} onChange={changed} onReload={load} onError={setError} /> : <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-20 text-center"><p className="font-bold text-slate-800">Start with a questionnaire section</p><p className="mt-2 text-sm text-slate-500">Sections organize related questions and can be assigned to specific respondent roles.</p></div>}</div>{preview && <PreviewPane template={template} onError={setError} />}</main></div></div>;
}
