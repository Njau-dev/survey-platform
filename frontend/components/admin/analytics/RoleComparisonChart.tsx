"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { BreakdownBucket } from "@/types/analytics";

export function RoleComparisonChart({ buckets }: { buckets: BreakdownBucket[] }) {
  const chart = buckets.filter((item) => item.count !== null).map((item) => ({ name: item.label, responses: item.count }));
  return <section className="rounded-2xl border border-slate-200 bg-white p-5"><h3 className="font-extrabold text-slate-900">Responses by role</h3><p className="mt-1 text-sm text-slate-500">Only privacy-safe role cohorts are plotted.</p>{chart.length ? <><div className="mt-5 h-72" aria-label="Role response comparison chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={chart} layout="vertical" margin={{ left: 12, right: 16 }}><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" allowDecimals={false}/><YAxis type="category" dataKey="name" width={145} tick={{fontSize:11}}/><Tooltip cursor={{fill:"#f8fafc"}}/><Bar dataKey="responses" fill="#1769e0" radius={[0,6,6,0]}/></BarChart></ResponsiveContainer></div><ul className="sr-only">{chart.map((item)=><li key={item.name}>{item.name}: {item.responses} responses</li>)}</ul></> : <p className="mt-8 rounded-xl bg-slate-50 p-6 text-center text-sm text-slate-500">No role cohort can be displayed yet.</p>}</section>;
}
