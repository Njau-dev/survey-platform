import { Building2 } from "lucide-react";

import type { BreakdownBucket } from "@/types/analytics";

export function InstitutionTable({ buckets }: { buckets: BreakdownBucket[] }) {
  return <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white"><div className="border-b border-slate-100 p-5"><h3 className="flex items-center gap-2 font-extrabold text-slate-900"><Building2 className="size-5 text-blue-600"/>Responses by institution</h3><p className="mt-1 text-sm text-slate-500">Historical institution names captured for this campaign.</p></div><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-[10px] font-extrabold uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Institution</th><th className="px-5 py-3 text-right">Responses</th></tr></thead><tbody className="divide-y divide-slate-100">{buckets.map((item)=><tr key={item.key}><td className="px-5 py-4 font-semibold text-slate-800">{item.label}</td><td className={`px-5 py-4 text-right font-bold ${item.suppressed?"text-amber-700":"text-slate-900"}`}>{item.suppressed?"Withheld":item.count}</td></tr>)}</tbody></table></div></section>;
}
