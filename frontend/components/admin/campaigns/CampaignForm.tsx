"use client";

import { CalendarClock, LockKeyhole, Megaphone, X } from "lucide-react";
import { useState } from "react";

import type { SurveyVersion } from "@/lib/types/survey";

type Values = {
  name: string;
  description?: string;
  survey_version_id: number;
  opens_at?: string;
  closes_at?: string;
};

export function CampaignForm({ versions, busy, error, onCancel, onSubmit }: {
  versions: SurveyVersion[];
  busy: boolean;
  error: string;
  onCancel: () => void;
  onSubmit: (values: Values) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [versionId, setVersionId] = useState(versions[0]?.id ?? 0);
  const [opensAt, setOpensAt] = useState("");
  const [closesAt, setClosesAt] = useState("");
  const [dateError, setDateError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setDateError("");
    if (opensAt && closesAt && new Date(closesAt) <= new Date(opensAt)) {
      setDateError("Closing time must be later than opening time.");
      return;
    }
    await onSubmit({
      name: name.trim(),
      description: description.trim() || undefined,
      survey_version_id: versionId,
      opens_at: opensAt ? new Date(opensAt).toISOString() : undefined,
      closes_at: closesAt ? new Date(closesAt).toISOString() : undefined,
    });
  }

  return <div className="fixed inset-0 z-[80] grid place-items-center p-4" role="dialog" aria-modal="true" aria-labelledby="new-campaign-title">
    <button type="button" aria-label="Close new campaign dialog" className="absolute inset-0 bg-slate-950/45 backdrop-blur-sm" onClick={onCancel} disabled={busy}/>
    <form onSubmit={submit} className="relative max-h-[calc(100vh-2rem)] w-full max-w-2xl overflow-y-auto rounded-[24px] border border-white/60 bg-white p-6 shadow-[0_30px_100px_rgba(15,23,42,.32)] sm:p-7">
      <div className="flex items-start gap-4">
        <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600"><Megaphone className="size-5"/></span>
        <div className="min-w-0 flex-1"><h2 id="new-campaign-title" className="text-xl font-extrabold text-slate-950">Create campaign draft</h2><p className="mt-1 text-sm leading-6 text-slate-500">Choose the immutable questionnaire now, then configure institutions and publish from campaign details.</p></div>
        <button type="button" onClick={onCancel} disabled={busy} className="grid size-9 shrink-0 place-items-center rounded-lg text-slate-400 hover:bg-slate-100" aria-label="Close"><X className="size-5"/></button>
      </div>
      {(error || dateError) && <div role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-700">{dateError || error}</div>}
      <div className="mt-6 grid gap-5">
        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">Campaign name<input autoFocus required maxLength={150} value={name} onChange={(event)=>setName(event.target.value)} placeholder="May–August 2026 Customer Experience Campaign" className="mt-2 h-11 w-full rounded-xl border border-slate-300 px-3 text-sm font-normal normal-case outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100"/></label>
        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">Questionnaire version<select required value={versionId} onChange={(event)=>setVersionId(Number(event.target.value))} className="mt-2 h-12 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-semibold normal-case outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100"><option value={0} disabled>Select a locked version</option>{versions.map((version)=><option key={version.id} value={version.id}>{version.snapshot_name} · v{version.version_label}</option>)}</select><span className="mt-2 flex items-center gap-1.5 text-[11px] font-medium normal-case tracking-normal text-slate-400"><LockKeyhole className="size-3"/>Only the current locked version can be selected.</span></label>
        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">Description <span className="font-medium normal-case text-slate-400">(optional)</span><textarea value={description} onChange={(event)=>setDescription(event.target.value)} maxLength={5000} rows={3} placeholder="Purpose and audience for this distribution period" className="mt-2 w-full resize-none rounded-xl border border-slate-300 p-3 text-sm font-normal normal-case leading-6 outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100"/></label>
        <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><div className="flex items-center gap-2 text-sm font-bold text-slate-800"><CalendarClock className="size-4 text-blue-600"/>Campaign window</div><p className="mt-1 text-xs text-slate-500">Dates may remain empty while this campaign is a draft, but both are required before publication.</p><div className="mt-4 grid gap-4 sm:grid-cols-2"><label className="text-xs font-bold uppercase tracking-wide text-slate-600">Opens<input type="datetime-local" value={opensAt} onChange={(event)=>setOpensAt(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-normal normal-case"/></label><label className="text-xs font-bold uppercase tracking-wide text-slate-600">Closes<input type="datetime-local" value={closesAt} onChange={(event)=>setClosesAt(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-normal normal-case"/></label></div><p className="mt-3 text-[11px] text-slate-400">Times use your current device timezone and are stored as UTC.</p></div>
      </div>
      <div className="mt-7 flex justify-end gap-3"><button type="button" onClick={onCancel} disabled={busy} className="h-11 rounded-xl border border-slate-300 px-5 text-sm font-bold text-slate-700 hover:bg-slate-50">Cancel</button><button disabled={busy || !name.trim() || !versionId} className="h-11 rounded-xl bg-blue-600 px-5 text-sm font-bold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50">{busy ? "Creating…" : "Create campaign"}</button></div>
    </form>
  </div>;
}
