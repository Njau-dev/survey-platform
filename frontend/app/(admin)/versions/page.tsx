"use client";
import { GitBranch } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { listVersions } from "@/lib/api/admin/templates";
import type { SurveyVersion } from "@/lib/types/survey";

export default function VersionsPage() {
    const [items, setItems] = useState<SurveyVersion[]>([]);
    useEffect(() => { void listVersions().then(r => setItems(r.data)); }, []);

    return <div>
        <p className="mb-6 text-sm text-slate-500">Immutable questionnaire snapshots across all templates.</p>{items.length === 0 ?
            <div className="rounded-2xl border border-dashed border-slate-300 p-12 text-center text-slate-500"><GitBranch className="mx-auto mb-3 size-8" />No versions yet.</div> :
            <div className="overflow-hidden rounded-2xl border border-slate-200">{items.map(v => <Link key={v.id} href={`/templates/${v.template_id}/versions/${v.id}`} className="flex items-center justify-between border-b border-slate-100 p-5 last:border-0 hover:bg-slate-50"><div><p className="font-bold text-slate-900">{v.snapshot_name} · {v.version_label}</p><p className="mt-1 text-xs text-slate-500">Revision {v.source_template_revision}</p></div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold uppercase text-slate-600">{v.status}</span></Link>)}
            </div>}
    </div>
}
