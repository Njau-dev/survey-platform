"use client";
/* eslint-disable react-hooks/set-state-in-effect */

import { CirclePlus, ClipboardList, Copy, Eye, MoreVertical, Search, Trash2, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ApiError } from "@/lib/api/client";
import { createTemplate, deleteTemplate, duplicateTemplate, listTemplates } from "@/lib/api/admin/templates";
import type { SurveyTemplateSummary } from "@/lib/types/survey";

export default function TemplatesPage() {
  const [templates, setTemplates] = useState<SurveyTemplateSummary[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [menuId, setMenuId] = useState<number | null>(null);

  async function load() {
    setLoading(true);
    setError("");
    try { setTemplates((await listTemplates()).data); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Could not load templates."); }
    finally { setLoading(false); }
  }

  useEffect(() => { void load(); }, []);

  const visible = useMemo(
    () => templates.filter((item) => `${item.name} ${item.description ?? ""}`.toLowerCase().includes(query.trim().toLowerCase())),
    [query, templates],
  );

  function closeCreate() {
    if (creating) return;
    setCreateOpen(false);
    setCreateError("");
    setName("");
    setDescription("");
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError("");
    setCreateError("");
    try {
      await createTemplate({ name: name.trim(), description: description.trim() || undefined });
      setCreateOpen(false);
      setName("");
      setDescription("");
      await load();
    } catch (reason) {
      setCreateError(reason instanceof ApiError ? reason.message : "Could not create the template.");
    } finally { setCreating(false); }
  }

  async function duplicate(item: SurveyTemplateSummary) {
    setMenuId(null);
    const copyName = window.prompt("Name for the duplicate template", `${item.name} Copy`);
    if (!copyName?.trim()) return;
    try {
      await duplicateTemplate(item.id, { name: copyName.trim(), expected_revision: item.revision });
      await load();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Could not duplicate the template.");
    }
  }

  async function remove(item: SurveyTemplateSummary) {
    setMenuId(null);
    if (!window.confirm(`Delete “${item.name}”? This permanently removes its editable questionnaire.`)) return;
    try {
      await deleteTemplate(item.id, item.revision);
      await load();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Could not delete the template.");
    }
  }

  return <div className="space-y-6">
    <div className="flex flex-col gap-4 border-b border-slate-100 pb-6 lg:flex-row lg:items-end lg:justify-between">
      <div>
        <p className="text-sm text-slate-500">Reusable questionnaires and their immutable versions.</p>
        <p className="mt-1 text-xs font-medium text-slate-400">Build once, publish approved snapshots to campaigns.</p>
      </div>
      <div className="flex w-full items-center gap-3 lg:w-auto">
        <label className="relative block min-w-0 flex-1 lg:w-80 lg:flex-none">
          <Search className="absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search templates" className="h-10 w-full rounded-xl border border-slate-300 pl-10 pr-4 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" />
        </label>
        <button type="button" onClick={() => { setCreateError(""); setCreateOpen(true); }} className="inline-flex h-10 shrink-0 items-center gap-2 rounded-xl bg-blue-600 px-3.5 text-sm font-bold text-white shadow-sm transition hover:bg-blue-700">
          <CirclePlus className="size-4" /><span className="hidden sm:inline">New template</span>
        </button>
      </div>
    </div>

    {error && <div role="alert" className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700"><span className="flex-1">{error}</span><button type="button" onClick={() => setError("")} aria-label="Dismiss error"><X className="size-4" /></button></div>}

    <section>
      {loading ? <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">Loading templates…</div>
        : visible.length === 0 ? <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-12 text-center"><ClipboardList className="mx-auto size-9 text-slate-400" /><h2 className="mt-3 font-bold text-slate-800">No templates found</h2><p className="mt-1 text-sm text-slate-500">Create a questionnaire template to begin building.</p></div>
          : <div className="space-y-3">{visible.map((item) => <TemplateCard key={item.id} item={item} menuOpen={menuId === item.id} onMenu={() => setMenuId((current) => current === item.id ? null : item.id)} onDuplicate={() => void duplicate(item)} onDelete={() => void remove(item)} />)}</div>}
    </section>

    {menuId !== null && <button type="button" aria-label="Close template menu" onClick={() => setMenuId(null)} className="fixed inset-0 z-40 cursor-default" />}
    {createOpen && <CreateTemplateModal name={name} description={description} error={createError} creating={creating} setName={setName} setDescription={setDescription} onClose={closeCreate} onSubmit={submit} />}
  </div>;
}

function TemplateCard({ item, menuOpen, onMenu, onDuplicate, onDelete }: { item: SurveyTemplateSummary; menuOpen: boolean; onMenu: () => void; onDuplicate: () => void; onDelete: () => void }) {
  return <article className="group relative rounded-2xl border border-slate-200 bg-white transition hover:border-blue-200 hover:shadow-[0_10px_35px_rgba(23,105,224,.08)]">
    <Link href={`/templates/${item.id}/builder`} className="flex items-start gap-4 p-5 pr-16">
      <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600"><ClipboardList className="size-5" /></span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2"><h2 className="font-bold text-slate-900 transition group-hover:text-blue-600">{item.name}</h2><StatusBadge status={item.status} /></div>
        <p className="mt-1 line-clamp-2 text-sm leading-6 text-slate-500">{item.description || "No description provided."}</p>
        <p className="mt-3 text-xs font-semibold text-slate-400">Revision {item.revision}</p>
      </div>
    </Link>
    <button type="button" aria-label={`Actions for ${item.name}`} aria-expanded={menuOpen} onClick={onMenu} className={`absolute right-4 top-4 grid size-9 place-items-center rounded-lg border border-slate-200 bg-white text-slate-500 hover:bg-slate-50 hover:text-slate-800 ${menuOpen ? "z-[60]" : "z-10"}`}><MoreVertical className="size-4" /></button>
    {menuOpen && <div className="absolute right-4 top-14 z-[60] w-48 overflow-hidden rounded-xl border border-slate-200 bg-white p-1.5 shadow-[0_18px_55px_rgba(16,24,40,0.18)]">
      <Link href={`/templates/${item.id}`} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"><ClipboardList className="size-4 text-slate-400" />View template</Link>
      <Link href={`/templates/${item.id}/preview`} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"><Eye className="size-4 text-slate-400" />Preview</Link>
      <button type="button" onClick={onDuplicate} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-semibold text-slate-700 hover:bg-slate-50"><Copy className="size-4 text-slate-400" />Duplicate</button>
      <div className="my-1 border-t border-slate-100" />
      <button type="button" onClick={onDelete} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-semibold text-red-600 hover:bg-red-50"><Trash2 className="size-4" />Delete</button>
    </div>}
  </article>;
}

function StatusBadge({ status }: { status: SurveyTemplateSummary["status"] }) {
  const color = status === "active" ? "bg-emerald-50 text-emerald-700" : status === "retired" ? "bg-slate-100 text-slate-500" : "bg-amber-50 text-amber-700";
  return <span className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide ${color}`}>{status}</span>;
}

function CreateTemplateModal({ name, description, error, creating, setName, setDescription, onClose, onSubmit }: { name: string; description: string; error: string; creating: boolean; setName: (value: string) => void; setDescription: (value: string) => void; onClose: () => void; onSubmit: (event: React.FormEvent) => void }) {
  return <div role="dialog" aria-modal="true" aria-labelledby="create-template-title" className="fixed inset-0 z-[80] grid place-items-center bg-slate-950/40 p-4 backdrop-blur-sm" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <form onSubmit={onSubmit} className="w-full max-w-lg animate-fade-in rounded-2xl border border-white/60 bg-white p-6 shadow-2xl">
      <div className="flex items-start justify-between gap-4"><div><h2 id="create-template-title" className="text-lg font-extrabold text-slate-950">Create template</h2><p className="mt-1 text-sm leading-6 text-slate-500">Start a reusable, editable questionnaire.</p></div><button type="button" onClick={onClose} disabled={creating} aria-label="Close" className="grid size-9 place-items-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"><X className="size-5" /></button></div>
      {error && <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-700">{error}</div>}
      <label className="mt-5 block text-xs font-bold uppercase tracking-wide text-slate-600">Template name<input autoFocus required maxLength={150} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Customer Experience Questionnaire" className="mt-2 h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-normal normal-case outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" /></label>
      <label className="mt-4 block text-xs font-bold uppercase tracking-wide text-slate-600">Description <span className="font-medium normal-case text-slate-400">(optional)</span><textarea maxLength={5000} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="What this questionnaire measures and when it will be used" rows={4} className="mt-2 w-full resize-none rounded-xl border border-slate-300 bg-white p-3 text-sm font-normal normal-case leading-6 outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100" /></label>
      <div className="mt-6 flex justify-end gap-3"><button type="button" onClick={onClose} disabled={creating} className="h-10 rounded-xl border border-slate-300 px-4 text-sm font-bold text-slate-700 hover:bg-slate-50">Cancel</button><button disabled={creating || !name.trim()} className="inline-flex h-10 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-60"><CirclePlus className="size-4" />{creating ? "Creating…" : "Create template"}</button></div>
    </form>
  </div>;
}
