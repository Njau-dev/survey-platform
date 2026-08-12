"use client";

import {
  AlertCircle,
  ArrowLeft,
  Building2,
  CalendarClock,
  CheckCircle2,
  Clock3,
  Copy,
  Database,
  Hash,
  Layers3,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError } from "@/lib/api/client";
import {
  type Department,
  type DepartmentListResponse,
  getInstitution,
  getInstitutionDepartments,
  type Institution,
  refreshInstitutionDepartments,
} from "@/lib/institutions";

type Notice = { tone: "success" | "error"; message: string } | null;

function formatDate(value: string | null) {
  if (!value) return "Not yet available";
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value);
  const date = new Date(hasTimezone ? value : `${value}Z`);
  if (Number.isNaN(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat("en-KE", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Africa/Nairobi",
  }).format(date);
}

function errorMessage(reason: unknown, fallback: string) {
  return reason instanceof ApiError ? reason.message : fallback;
}

function DetailSkeleton() {
  return (
    <div className="space-y-6" aria-label="Loading institution details">
      <div className="h-5 w-32 animate-pulse rounded bg-slate-100" />
      <div className="rounded-2xl border border-slate-200 p-6">
        <div className="flex gap-4">
          <span className="size-14 animate-pulse rounded-2xl bg-slate-100" />
          <span className="flex-1">
            <span className="block h-6 w-72 max-w-full animate-pulse rounded bg-slate-100" />
            <span className="mt-3 block h-4 w-52 animate-pulse rounded bg-slate-100" />
          </span>
        </div>
        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {[0, 1, 2].map((item) => (
            <span key={item} className="h-24 animate-pulse rounded-xl bg-slate-100" />
          ))}
        </div>
      </div>
    </div>
  );
}

function PageNotice({ notice, onClose }: { notice: Notice; onClose: () => void }) {
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(onClose, 4500);
    return () => window.clearTimeout(timer);
  }, [notice, onClose]);

  if (!notice) return null;
  return (
    <div
      role="status"
      className={`fixed bottom-5 right-5 z-[70] flex max-w-sm items-start gap-3 rounded-2xl border bg-white p-4 shadow-[0_18px_55px_rgba(16,24,40,0.18)] ${notice.tone === "success" ? "border-emerald-200" : "border-red-200"}`}
    >
      {notice.tone === "success" ? (
        <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-600" />
      ) : (
        <AlertCircle className="mt-0.5 size-5 shrink-0 text-red-600" />
      )}
      <span className="text-sm font-medium leading-5 text-slate-700">{notice.message}</span>
      <button
        type="button"
        onClick={onClose}
        className="ml-2 grid size-6 shrink-0 place-items-center rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-700"
        aria-label="Dismiss notification"
      >
        <X className="size-4" />
      </button>
    </div>
  );
}

export default function InstitutionDetailsPage() {
  const params = useParams<{ id: string }>();
  const institutionId = Number(params.id);
  const [institution, setInstitution] = useState<Institution | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [departmentMeta, setDepartmentMeta] = useState<DepartmentListResponse["data"] | null>(null);
  const [loading, setLoading] = useState(true);
  const [departmentsLoading, setDepartmentsLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [pageError, setPageError] = useState("");
  const [departmentError, setDepartmentError] = useState("");
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState<Notice>(null);

  const loadDepartments = useCallback(async () => {
    if (!Number.isInteger(institutionId) || institutionId < 1) return;
    setDepartmentsLoading(true);
    setDepartmentError("");
    try {
      const response = await getInstitutionDepartments(institutionId);
      setDepartments(response.data.departments.filter((department) => department.is_active));
      setDepartmentMeta(response.data);
    } catch (reason) {
      setDepartmentError(
        errorMessage(reason, "Unable to load the institution department directory."),
      );
    } finally {
      setDepartmentsLoading(false);
    }
  }, [institutionId]);

  const loadPage = useCallback(async () => {
    setLoading(true);
    setPageError("");
    if (!Number.isInteger(institutionId) || institutionId < 1) {
      setPageError("The institution identifier is invalid.");
      setLoading(false);
      return;
    }

    try {
      const response = await getInstitution(institutionId);
      if (!response.data.is_active) {
        setPageError("This institution is no longer available in the active directory.");
        return;
      }
      setInstitution(response.data);
    } catch (reason) {
      setPageError(errorMessage(reason, "Unable to load institution details."));
      return;
    } finally {
      setLoading(false);
    }
  }, [institutionId]);

  useEffect(() => {
    const task = window.setTimeout(() => void loadPage(), 0);
    return () => window.clearTimeout(task);
  }, [loadPage]);

  useEffect(() => {
    if (!institution?.is_active) return;
    const task = window.setTimeout(() => void loadDepartments(), 0);
    return () => window.clearTimeout(task);
  }, [institution, loadDepartments]);

  const filteredDepartments = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase();
    if (!normalizedQuery) return departments;
    return departments.filter(
      (department) =>
        department.name.toLocaleLowerCase().includes(normalizedQuery) ||
        String(department.external_id).includes(normalizedQuery),
    );
  }, [departments, query]);

  async function refreshDepartments() {
    setRefreshing(true);
    setDepartmentError("");
    try {
      const response = await refreshInstitutionDepartments(institutionId);
      setDepartments(response.data.departments.filter((department) => department.is_active));
      setDepartmentMeta(response.data);
      setNotice({ tone: "success", message: "Department directory refreshed successfully." });
    } catch (reason) {
      const message = errorMessage(reason, "Unable to refresh the department directory.");
      setDepartmentError(message);
      setNotice({ tone: "error", message });
    } finally {
      setRefreshing(false);
    }
  }

  async function copyDomain() {
    if (!institution) return;
    try {
      await navigator.clipboard.writeText(institution.domain);
      setNotice({ tone: "success", message: "Institution domain copied." });
    } catch {
      setNotice({ tone: "error", message: "Unable to copy the institution domain." });
    }
  }

  if (loading) return <DetailSkeleton />;

  if (pageError || !institution) {
    return (
      <div className="py-12 text-center">
        <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-red-50 text-red-600">
          <AlertCircle className="size-6" />
        </span>
        <h2 className="mt-4 text-lg font-bold text-slate-900">Institution unavailable</h2>
        <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-500">
          {pageError || "The requested institution could not be found."}
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Link
            href="/institutions"
            className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="size-4" /> Back to institutions
          </Link>
          <button
            type="button"
            onClick={() => void loadPage()}
            className="h-10 rounded-xl bg-[#1769e0] px-4 text-sm font-semibold text-white hover:bg-[#1053b6]"
          >
            Try again
          </button>
        </div>
      </div>
    );
  }

  return (
    <>
      <Link
        href="/institutions"
        className="inline-flex items-center gap-2 text-sm font-semibold text-slate-500 transition hover:text-[#1769e0]"
      >
        <ArrowLeft className="size-4" /> Back to institutions
      </Link>

      <section className="mt-5 overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <div className="relative border-b border-slate-100 bg-gradient-to-br from-slate-50 via-white to-blue-50/60 p-5 sm:p-6">
          <div className="absolute right-0 top-0 size-40 rounded-full bg-blue-100/40 blur-3xl" />
          <div className="relative flex flex-col gap-4 sm:flex-row sm:items-start">
            <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-[#1769e0] text-white shadow-[0_10px_28px_rgba(23,105,224,0.24)]">
              <Building2 className="size-6" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-xl font-bold tracking-[-0.02em] text-slate-950 sm:text-2xl">
                  {institution.name}
                </h2>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700">
                  <span className="size-1.5 rounded-full bg-emerald-500" /> Active
                </span>
              </div>
              <div className="mt-2 flex min-w-0 items-center gap-2 text-sm text-slate-500">
                <span className="truncate font-mono text-xs sm:text-sm">{institution.domain}</span>
                <button
                  type="button"
                  onClick={() => void copyDomain()}
                  className="grid size-7 shrink-0 place-items-center rounded-lg text-slate-400 transition hover:bg-white hover:text-slate-700 hover:shadow-sm"
                  aria-label="Copy institution domain"
                >
                  <Copy className="size-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>

        <div className="grid gap-3 p-5 sm:p-6 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.1em] text-slate-500">
              <Clock3 className="size-4 text-[#1769e0]" /> Last seen
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-800">{formatDate(institution.last_seen_at)}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.1em] text-slate-500">
              <Database className="size-4 text-[#1769e0]" /> Institution sync
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-800">{formatDate(institution.last_synced_at)}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.1em] text-slate-500">
              <CalendarClock className="size-4 text-[#1769e0]" /> Department cache
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-800">
              {formatDate(departmentMeta?.synchronized_at ?? institution.departments_synced_at)}
            </p>
          </div>
        </div>
      </section>

      <section className="mt-6 rounded-2xl border border-slate-200 bg-white">
        <div className="flex flex-col gap-4 border-b border-slate-100 p-5 sm:flex-row sm:items-start sm:justify-between sm:p-6">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="grid size-9 place-items-center rounded-xl bg-blue-50 text-[#1769e0]">
                <Layers3 className="size-[18px]" />
              </span>
              <div>
                <h2 className="font-bold text-slate-900">Departments</h2>
                <p className="mt-0.5 text-xs text-slate-500">Read-only directory cached for 24 hours</p>
              </div>
            </div>
            {departmentMeta?.expires_at && (
              <p className="mt-3 text-xs text-slate-400">
                Cache valid until {formatDate(departmentMeta.expires_at)}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={() => void refreshDepartments()}
            disabled={refreshing || departmentsLoading}
            className="flex h-10 shrink-0 items-center justify-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 text-sm font-semibold text-[#1769e0] transition hover:bg-blue-100 disabled:opacity-55"
          >
            <RefreshCw className={`size-4 ${refreshing ? "animate-spin" : ""}`} />
            {refreshing ? "Refreshing…" : "Refresh departments"}
          </button>
        </div>

        <div className="p-5 sm:p-6">
          {!departmentsLoading && !departmentError && departments.length > 0 && (
            <label className="relative mb-5 block max-w-md">
              <span className="sr-only">Search departments</span>
              <Search className="pointer-events-none absolute left-3.5 top-1/2 size-[17px] -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search departments"
                className="h-10 w-full rounded-xl border border-slate-300 pl-10 pr-10 text-sm text-slate-900 shadow-sm transition placeholder:text-slate-400 focus:border-[#1769e0] focus:outline-none focus:ring-4 focus:ring-blue-100"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  className="absolute right-2 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  aria-label="Clear department search"
                >
                  <X className="size-4" />
                </button>
              )}
            </label>
          )}

          {departmentsLoading ? (
            <div className="space-y-3" aria-label="Loading departments">
              {[0, 1, 2].map((item) => (
                <div key={item} className="flex items-center gap-3 rounded-xl border border-slate-200 p-4">
                  <span className="size-9 animate-pulse rounded-lg bg-slate-100" />
                  <span className="h-4 w-64 max-w-full animate-pulse rounded bg-slate-100" />
                </div>
              ))}
            </div>
          ) : departmentError ? (
            <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-5 text-center">
              <AlertCircle className="mx-auto size-6 text-red-600" />
              <p className="mt-2 text-sm font-medium text-red-800">{departmentError}</p>
              <button
                type="button"
                onClick={() => void loadDepartments()}
                className="mt-3 h-9 rounded-xl border border-red-300 bg-white px-4 text-sm font-semibold text-red-700 hover:bg-red-100"
              >
                Try again
              </button>
            </div>
          ) : filteredDepartments.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center">
              <Layers3 className="mx-auto size-7 text-slate-400" />
              <h3 className="mt-3 text-sm font-bold text-slate-800">
                {query ? "No matching departments" : "No departments available"}
              </h3>
              <p className="mt-1 text-sm text-slate-500">
                {query
                  ? "Try another department name or external ID."
                  : "TVET Prime did not return any active departments for this institution."}
              </p>
            </div>
          ) : (
            <div className="overflow-hidden rounded-xl border border-slate-200">
              <table className="w-full border-collapse text-left">
                <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                  <tr>
                    <th className="px-4 py-3.5">Department</th>
                    <th className="hidden w-40 px-4 py-3.5 sm:table-cell">External ID</th>
                    <th className="hidden w-56 px-4 py-3.5 lg:table-cell">Last synchronized</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredDepartments.map((department) => (
                    <tr key={department.id} className="transition hover:bg-blue-50/30">
                      <td className="px-4 py-4">
                        <div className="flex items-center gap-3">
                          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-slate-100 text-slate-500">
                            <Layers3 className="size-4" />
                          </span>
                          <div>
                            <p className="text-sm font-semibold text-slate-900">{department.name}</p>
                            <p className="mt-1 flex items-center gap-1 font-mono text-[11px] text-slate-400 sm:hidden">
                              <Hash className="size-3" /> {department.external_id}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="hidden px-4 py-4 font-mono text-xs text-slate-500 sm:table-cell">
                        {department.external_id}
                      </td>
                      <td className="hidden px-4 py-4 text-xs text-slate-500 lg:table-cell">
                        {formatDate(department.last_synced_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      <PageNotice notice={notice} onClose={() => setNotice(null)} />
    </>
  );
}
