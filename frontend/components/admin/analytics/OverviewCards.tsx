import { CheckCircle2, Database, LayoutDashboard, Send } from "lucide-react";

import type { OverviewData } from "@/types/analytics";

export function OverviewCards({ data }: { data: OverviewData }) {
  const cards = [
    { code: "TOTAL", label: "Submitted responses", value: String(data.total_responses), detail: "Exact campaign total", icon: Send },
    ...(data.kpis ?? []).map((item) => ({
      code: item.code,
      label: item.label,
      value: item.average === null ? "—" : `${item.average.toFixed(2)} / 5`,
      detail: item.valid_scored.suppressed ? item.valid_scored.display : `${item.valid_scored.count ?? 0} scored responses`,
      icon: item.code === "F_AVAILABILITY" ? Database : CheckCircle2,
    })),
  ];
  return <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">{cards.map(({ code, label, value, detail, icon: Icon }) => <article key={code} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex items-start justify-between gap-3"><span className="grid size-10 place-items-center rounded-xl bg-blue-50 text-blue-600"><Icon className="size-5" /></span><span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-400">{code}</span></div><p className="mt-5 text-2xl font-extrabold tracking-tight text-slate-950">{value}</p><p className="mt-1 text-sm font-bold text-slate-700">{label}</p><p className="mt-1 text-xs text-slate-400">{detail}</p></article>)}</div>;
}

export function SuppressedPanel({ display }: { display: string }) {
  return <div className="rounded-2xl border border-amber-200 bg-amber-50 p-8 text-center"><LayoutDashboard className="mx-auto size-8 text-amber-600"/><h3 className="mt-3 font-extrabold text-amber-950">Analytics protected</h3><p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-amber-800">{display}. Details are hidden to protect respondent anonymity.</p></div>;
}
