"use client";

import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Cloud,
  CloudOff,
  Copy,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError } from "@/lib/api/client";
import {
  getActiveInstitutions,
  getTvetPrimeHealth,
  type Institution,
  synchronizeInstitutions,
} from "@/lib/institutions";

type HealthState = "checking" | "available" | "unavailable";
type Notice = { tone: "success" | "error"; message: string } | null;

function formatDate(value: string | null) {
  if (!value) return "Not synchronized yet";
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

function Toast({ notice, onClose }: { notice: Notice; onClose: () => void }) {
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(onClose, 4500);
    return () => window.clearTimeout(timer);
  }, [notice, onClose]);

  if (!notice) return null;
  const success = notice.tone === "success";
  return (
    <div
      role="status"
      aria-live="polite"
      className={`fixed bottom-5 right-5 z-[70] flex max-w-sm items-start gap-3 rounded-2xl border bg-white p-4 shadow-[0_18px_55px_rgba(16,24,40,0.18)] ${success ? "border-emerald-200" : "border-red-200"}`}
    >
      {success ? (
        <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-600" />
      ) : (
        <AlertCircle className="mt-0.5 size-5 shrink-0 text-red-600" />
      )}
      <p className="text-sm font-medium leading-5 text-slate-700">{notice.message}</p>
      <button
        type="button"
        onClick={onClose}
        className="ml-2 grid size-6 shrink-0 place-items-center rounded-md text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
        aria-label="Dismiss notification"
      >
        <X className="size-4" />
      </button>
    </div>
  );
}

function SyncDialog({
  open,
  syncing,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  syncing: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape" && !syncing) onCancel();
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [open, onCancel, syncing]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[65] grid place-items-center p-4" role="presentation">
      <button
        type="button"
        aria-label="Close synchronization dialog"
        className="absolute inset-0 bg-slate-950/40 backdrop-blur-[2px]"
        onClick={onCancel}
        disabled={syncing}
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="sync-dialog-title"
        className="animate-fade-in relative w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-[0_24px_80px_rgba(16,24,40,0.24)]"
      >
        <span className="grid size-11 place-items-center rounded-xl bg-blue-50 text-[#1769e0]">
          <RefreshCw className="size-5" />
        </span>
        <h2 id="sync-dialog-title" className="mt-4 text-lg font-bold text-slate-900">
          Synchronize institutions?
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-500">
          The platform will retrieve the current active institution directory from TVET Prime.
          Departments are not fetched during this operation.
        </p>
        <div className="mt-6 flex justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            disabled={syncing}
            className="h-10 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={syncing}
            className="flex h-10 items-center gap-2 rounded-xl bg-[#1769e0] px-4 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(23,105,224,0.2)] transition hover:bg-[#1053b6] disabled:opacity-60"
          >
            <RefreshCw className={`size-4 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Synchronizing…" : "Synchronize now"}
          </button>
        </div>
      </div>
    </div>
  );
}

function DirectorySkeleton() {
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200" aria-label="Loading institutions">
      {[0, 1, 2, 3].map((item) => (
        <div key={item} className="flex items-center gap-4 border-b border-slate-100 p-4 last:border-0">
          <span className="size-11 animate-pulse rounded-xl bg-slate-100" />
          <span className="flex-1">
            <span className="block h-4 w-48 animate-pulse rounded bg-slate-100" />
            <span className="mt-2 block h-3 w-64 max-w-full animate-pulse rounded bg-slate-100" />
          </span>
          <span className="hidden h-9 w-28 animate-pulse rounded-xl bg-slate-100 sm:block" />
        </div>
      ))}
    </div>
  );
}

export default function InstitutionsPage() {
  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [query, setQuery] = useState("");
  const [health, setHealth] = useState<HealthState>("checking");
  const [healthError, setHealthError] = useState("");
  const [syncDialogOpen, setSyncDialogOpen] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);

  const loadInstitutions = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const response = await getActiveInstitutions();
      setInstitutions(response.data.filter((institution) => institution.is_active));
    } catch (reason) {
      setLoadError(errorMessage(reason, "Unable to load institutions. Please try again."));
    } finally {
      setLoading(false);
    }
  }, []);

  const checkHealth = useCallback(async () => {
    setHealth("checking");
    setHealthError("");
    try {
      await getTvetPrimeHealth();
      setHealth("available");
    } catch (reason) {
      setHealth("unavailable");
      setHealthError(errorMessage(reason, "TVET Prime is unavailable."));
    }
  }, []);

  useEffect(() => {
    const task = window.setTimeout(() => {
      void loadInstitutions();
      void checkHealth();
    }, 0);
    return () => window.clearTimeout(task);
  }, [checkHealth, loadInstitutions]);

  const filteredInstitutions = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase();
    if (!normalizedQuery) return institutions;
    return institutions.filter(
      (institution) =>
        institution.name.toLocaleLowerCase().includes(normalizedQuery) ||
        institution.domain.toLocaleLowerCase().includes(normalizedQuery),
    );
  }, [institutions, query]);

  const lastSynchronizedAt = useMemo(() => {
    if (!institutions.length) return null;
    return institutions.reduce<string | null>((latest, institution) => {
      if (!latest) return institution.last_synced_at;
      return new Date(institution.last_synced_at) > new Date(latest)
        ? institution.last_synced_at
        : latest;
    }, null);
  }, [institutions]);

  async function handleSync() {
    setSyncing(true);
    try {
      await synchronizeInstitutions();
      await Promise.all([loadInstitutions(), checkHealth()]);
      setSyncDialogOpen(false);
      setNotice({ tone: "success", message: "Institutions synchronized successfully." });
    } catch (reason) {
      setNotice({
        tone: "error",
        message: errorMessage(reason, "Institution synchronization failed."),
      });
    } finally {
      setSyncing(false);
    }
  }

  async function copyDomain(domain: string) {
    try {
      await navigator.clipboard.writeText(domain);
      setNotice({ tone: "success", message: "Institution domain copied." });
    } catch {
      setNotice({ tone: "error", message: "Unable to copy the institution domain." });
    }
  }

  return (
    <>
      <div className="flex flex-col gap-5 xl:flex-row xl:items-start xl:justify-between">
        <div className="max-w-2xl">
          <p className="text-sm leading-6 text-slate-500">
            Browse the active institutions available from TVET Prime and inspect their cached
            department directory.
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-slate-500">
            <span
              title={healthError || undefined}
              className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1.5 font-semibold ${
                health === "available"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : health === "unavailable"
                    ? "border-red-200 bg-red-50 text-red-700"
                    : "border-slate-200 bg-slate-50 text-slate-600"
              }`}
            >
              {health === "available" ? (
                <Cloud className="size-3.5" />
              ) : health === "unavailable" ? (
                <CloudOff className="size-3.5" />
              ) : (
                <RefreshCw className="size-3.5 animate-spin" />
              )}
              {health === "available"
                ? "TVET Prime available"
                : health === "unavailable"
                  ? "TVET Prime unavailable"
                  : "Checking integration"}
            </span>
            <span>Last synchronized: {formatDate(lastSynchronizedAt)}</span>
          </div>
        </div>

        <div className="flex shrink-0 gap-2">
          <button
            type="button"
            onClick={() => void Promise.all([loadInstitutions(), checkHealth()])}
            disabled={loading}
            className="grid size-10 place-items-center rounded-xl border border-slate-300 bg-white text-slate-600 transition hover:border-slate-400 hover:bg-slate-50 disabled:opacity-50"
            aria-label="Refresh institution directory"
            title="Refresh page data"
          >
            <RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button
            type="button"
            onClick={() => setSyncDialogOpen(true)}
            className="flex h-10 items-center gap-2 rounded-xl bg-[#1769e0] px-4 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(23,105,224,0.2)] transition hover:bg-[#1053b6]"
          >
            <RefreshCw className="size-4" />
            Sync institutions
          </button>
        </div>
      </div>

      <div className="mt-7 border-t border-slate-100 pt-6">
        <label className="relative block max-w-xl">
          <span className="sr-only">Search institutions</span>
          <Search className="pointer-events-none absolute left-3.5 top-1/2 size-[18px] -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by institution name or domain"
            className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-10 text-sm text-slate-900 shadow-sm transition placeholder:text-slate-400 hover:border-slate-400 focus:border-[#1769e0] focus:outline-none focus:ring-4 focus:ring-blue-100"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              className="absolute right-2 top-1/2 grid size-7 -translate-y-1/2 place-items-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
              aria-label="Clear search"
            >
              <X className="size-4" />
            </button>
          )}
        </label>
      </div>

      <div className="mt-5">
        {loading ? (
          <DirectorySkeleton />
        ) : loadError ? (
          <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center">
            <AlertCircle className="mx-auto size-7 text-red-600" />
            <h2 className="mt-3 text-sm font-bold text-red-900">Institution directory unavailable</h2>
            <p className="mx-auto mt-1 max-w-lg text-sm leading-6 text-red-700">{loadError}</p>
            <button
              type="button"
              onClick={() => void loadInstitutions()}
              className="mt-4 h-9 rounded-xl border border-red-300 bg-white px-4 text-sm font-semibold text-red-700 transition hover:bg-red-100"
            >
              Try again
            </button>
          </div>
        ) : filteredInstitutions.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-14 text-center">
            <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-white text-slate-400 shadow-sm">
              <Building2 className="size-6" />
            </span>
            <h2 className="mt-4 text-base font-bold text-slate-800">
              {query ? "No matching institutions" : "No active institutions yet"}
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
              {query
                ? "Try another name or tenant domain."
                : "Synchronize with TVET Prime to load the active institution directory."}
            </p>
          </div>
        ) : (
          <>
            <div className="hidden overflow-hidden rounded-2xl border border-slate-200 md:block">
              <table className="w-full border-collapse text-left">
                <thead className="bg-slate-50/90 text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Institution</th>
                    <th className="px-5 py-3.5">Tenant domain</th>
                    <th className="px-5 py-3.5">Last synchronized</th>
                    <th className="w-36 px-5 py-3.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredInstitutions.map((institution) => (
                    <tr key={institution.id} className="group transition hover:bg-blue-50/35">
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-3">
                          <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-blue-100 bg-blue-50 text-[#1769e0]">
                            <Building2 className="size-[18px]" />
                          </span>
                          <div className="min-w-0">
                            <p className="font-semibold text-slate-900">{institution.name}</p>
                            <span className="mt-1 inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700">
                              <span className="size-1.5 rounded-full bg-emerald-500" /> Active
                            </span>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-2">
                          <span className="max-w-xs truncate font-mono text-xs text-slate-600">
                            {institution.domain}
                          </span>
                          <button
                            type="button"
                            onClick={() => void copyDomain(institution.domain)}
                            className="grid size-7 place-items-center rounded-lg text-slate-400 opacity-0 transition hover:bg-slate-100 hover:text-slate-700 group-hover:opacity-100 focus:opacity-100"
                            aria-label={`Copy ${institution.domain}`}
                          >
                            <Copy className="size-3.5" />
                          </button>
                        </div>
                      </td>
                      <td className="px-5 py-4 text-xs text-slate-500">
                        {formatDate(institution.last_synced_at)}
                      </td>
                      <td className="px-5 py-4 text-right">
                        <Link
                          href={`/institutions/${institution.id}`}
                          className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-[#1769e0]"
                        >
                          View details <ArrowRight className="size-3.5" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="grid gap-3 md:hidden">
              {filteredInstitutions.map((institution) => (
                <article key={institution.id} className="rounded-2xl border border-slate-200 p-4 shadow-sm">
                  <div className="flex items-start gap-3">
                    <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-[#1769e0]">
                      <Building2 className="size-[18px]" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <h2 className="font-semibold leading-5 text-slate-900">{institution.name}</h2>
                      <p className="mt-1 truncate font-mono text-xs text-slate-500">{institution.domain}</p>
                    </div>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
                      <span className="size-1.5 rounded-full bg-emerald-500" /> Active
                    </span>
                    <Link
                      href={`/institutions/${institution.id}`}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#1769e0]"
                    >
                      View details <ArrowRight className="size-3.5" />
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </div>

      <SyncDialog
        open={syncDialogOpen}
        syncing={syncing}
        onCancel={() => setSyncDialogOpen(false)}
        onConfirm={() => void handleSync()}
      />
      <Toast notice={notice} onClose={() => setNotice(null)} />
    </>
  );
}
