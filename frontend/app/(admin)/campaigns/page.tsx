"use client";
/* eslint-disable react-hooks/set-state-in-effect */

import { ArrowRight, Building2, CalendarClock, CirclePlus, Megaphone, Search, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { CampaignForm } from "@/components/admin/campaigns/CampaignForm";
import { createCampaign, listCampaigns } from "@/lib/api/admin/campaigns";
import { listVersions } from "@/lib/api/admin/templates";
import { ApiError } from "@/lib/api/client";
import type { SurveyVersion } from "@/lib/types/survey";
import { CAMPAIGN_STATUSES, campaignStatusLabel, formatCampaignDate, type CampaignStatus, type CampaignSummary } from "@/types/campaign";

const statusStyle: Record<CampaignStatus, string> = {
  draft: "bg-slate-100 text-slate-600", scheduled: "bg-violet-50 text-violet-700",
  published: "bg-emerald-50 text-emerald-700", paused: "bg-amber-50 text-amber-700",
  closed: "bg-red-50 text-red-700", archived: "bg-slate-200 text-slate-600",
};

export default function CampaignsPage() {
  const router = useRouter();
  const [items, setItems] = useState<CampaignSummary[]>([]);
  const [versions, setVersions] = useState<SurveyVersion[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<CampaignStatus | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");

  async function load() {
    setLoading(true); setError("");
    try {
      const [campaigns, selectable] = await Promise.all([listCampaigns(), listVersions(true)]);
      setItems(campaigns.data); setVersions(selectable.data);
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : "Campaigns could not be loaded."); }
    finally { setLoading(false); }
  }
  useEffect(()=>{void load();},[]);

  const visible = useMemo(()=>items.filter((item)=>{
    const matchesText = `${item.name} ${item.description ?? ""} ${item.version.template_name}`.toLowerCase().includes(query.trim().toLowerCase());
    return matchesText && (!filter || item.effective_status === filter);
  }),[filter,items,query]);

  async function create(values: Parameters<typeof createCampaign>[0]) {
    setCreating(true); setCreateError("");
    try { const result=await createCampaign(values); router.push(`/campaigns/${result.data.id}`); }
    catch(reason){setCreateError(reason instanceof ApiError?reason.message:"The campaign could not be created.");}
    finally{setCreating(false);}
  }

  return <div className="space-y-6">
    <div className="flex flex-col gap-5 border-b border-slate-100 pb-6 xl:flex-row xl:items-end xl:justify-between"><div className="max-w-2xl"><p className="text-sm leading-6 text-slate-500">Create controlled distribution periods for approved questionnaire versions and issue secure institution-specific links.</p><p className="mt-1 text-xs text-slate-400">Campaign dates are stored in UTC and availability is calculated without background jobs.</p></div><button onClick={()=>{setCreateError("");setModal(true);}} disabled={versions.length===0} className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-bold text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"><CirclePlus className="size-4"/>New campaign</button></div>
    {versions.length===0&&!loading&&<div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">Approve and lock a questionnaire version before creating a campaign.</div>}
    {error&&<div role="alert" className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700"><span className="flex-1">{error}</span><button onClick={()=>setError("")} aria-label="Dismiss"><X className="size-4"/></button></div>}
    <div className="flex flex-col gap-3 lg:flex-row"><label className="relative flex-1"><Search className="absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-slate-400"/><input value={query} onChange={(event)=>setQuery(event.target.value)} placeholder="Search campaigns or questionnaire versions" className="h-11 w-full rounded-xl border border-slate-300 pl-10 pr-4 text-sm outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-100"/></label><select value={filter} onChange={(event)=>setFilter(event.target.value as CampaignStatus|"")} className="h-11 rounded-xl border border-slate-300 bg-white px-3 text-sm font-semibold text-slate-700 lg:w-48"><option value="">All statuses</option>{CAMPAIGN_STATUSES.map((status)=><option key={status} value={status}>{campaignStatusLabel(status)}</option>)}</select></div>
    {loading?<div className="rounded-2xl border border-slate-200 p-12 text-center text-sm text-slate-500">Loading campaigns…</div>:visible.length===0?<div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-14 text-center"><Megaphone className="mx-auto size-10 text-slate-400"/><h2 className="mt-4 font-bold text-slate-800">No campaigns found</h2><p className="mt-1 text-sm text-slate-500">Create the first pilot distribution when its questionnaire version is ready.</p></div>:<div className="grid gap-4 xl:grid-cols-2">{visible.map((item)=><article key={item.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-white transition hover:border-blue-200 hover:shadow-[0_12px_40px_rgba(23,105,224,.08)]"><Link href={`/campaigns/${item.id}`} className="block p-5"><div className="flex items-start gap-4"><span className="grid size-11 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600"><Megaphone className="size-5"/></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><h2 className="font-extrabold text-slate-900">{item.name}</h2><span className={`rounded-full px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-wide ${statusStyle[item.effective_status]}`}>{campaignStatusLabel(item.effective_status)}</span>{item.status!==item.effective_status&&<span className="text-[10px] font-semibold text-slate-400">stored {item.status}</span>}</div><p className="mt-2 line-clamp-2 text-sm leading-6 text-slate-500">{item.description||"No description provided."}</p></div><ArrowRight className="mt-2 size-4 shrink-0 text-slate-400"/></div><div className="mt-5 grid gap-3 rounded-xl bg-slate-50 p-3 text-xs sm:grid-cols-3"><div><p className="font-bold uppercase tracking-wide text-slate-400">Questionnaire</p><p className="mt-1 truncate font-semibold text-slate-700">v{item.version.version_label} · {item.version.template_name}</p></div><div><p className="font-bold uppercase tracking-wide text-slate-400">Opens</p><p className="mt-1 flex items-center gap-1 font-semibold text-slate-700"><CalendarClock className="size-3"/>{formatCampaignDate(item.opens_at)}</p></div><div><p className="font-bold uppercase tracking-wide text-slate-400">Institutions</p><p className="mt-1 flex items-center gap-1 font-semibold text-slate-700"><Building2 className="size-3"/>{item.enabled_institution_count} enabled</p></div></div></Link></article>)}</div>}
    {modal&&<CampaignForm versions={versions} busy={creating} error={createError} onCancel={()=>!creating&&setModal(false)} onSubmit={create}/>}
  </div>;
}
