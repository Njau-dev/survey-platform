"use client";

import { ArrowLeft, LayoutDashboard } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ExportPanel } from "@/components/admin/exports/ExportPanel";

export default function CampaignExportsPage() {
  const id=Number(useParams<{id:string}>().id);
  return <div className="space-y-6"><div className="flex flex-wrap items-center justify-between gap-3"><Link href={`/campaigns/${id}`} className="inline-flex items-center gap-2 text-sm font-semibold text-slate-500 hover:text-blue-600"><ArrowLeft className="size-4"/>Campaign overview</Link><Link href={`/campaigns/${id}/analytics`} className="inline-flex h-10 items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 text-sm font-bold text-blue-700"><LayoutDashboard className="size-4"/>View analytics</Link></div><div><p className="text-sm leading-6 text-slate-500">Download a protected, campaign-wide data extract for approved analysis. Privacy checks are completed before any file data is sent.</p></div><ExportPanel campaignId={id}/></div>;
}
