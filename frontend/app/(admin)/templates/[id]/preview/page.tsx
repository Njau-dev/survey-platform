"use client";
/* eslint-disable react-hooks/set-state-in-effect, react-hooks/exhaustive-deps */

import { ArrowLeft, ClipboardList } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { FullQuestionnairePreview } from "@/components/surveys/FullQuestionnairePreview";
import { getTemplate } from "@/lib/api/admin/templates";
import { ApiError } from "@/lib/api/client";
import type { SurveyTemplate } from "@/lib/types/survey";

export default function QuestionnairePreviewPage() {
  const id = Number(useParams<{ id: string }>().id);
  const [template, setTemplate] = useState<SurveyTemplate | null>(null);
  const [error, setError] = useState("");

  async function load() {
    try { setTemplate((await getTemplate(id)).data); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Could not load the questionnaire preview."); }
  }

  useEffect(() => { void load(); }, [id]);

  if (!template) return <div className="py-20 text-center text-sm text-slate-500">{error || "Loading questionnaire preview…"}</div>;

  return <div className="space-y-6">
    <div className="flex flex-col gap-4 border-b border-slate-100 pb-5 sm:flex-row sm:items-center sm:justify-between">
      <div><p className="text-sm text-slate-500">Review the complete respondent experience and switch roles to verify routing.</p><p className="mt-1 text-xs text-slate-400">This preview uses the editable template and never stores answers.</p></div>
      <div className="flex flex-wrap gap-2"><Link href={`/templates/${id}`} className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-bold text-slate-700 hover:bg-slate-50"><ArrowLeft className="size-4"/>Template details</Link><Link href={`/templates/${id}/builder`} className="inline-flex h-10 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-bold text-white hover:bg-blue-700"><ClipboardList className="size-4"/>Open builder</Link></div>
    </div>
    {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700">{error}</div>}
    <FullQuestionnairePreview template={template} onError={setError}/>
  </div>;
}
