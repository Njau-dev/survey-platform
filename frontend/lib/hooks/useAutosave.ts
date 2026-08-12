"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Draft, DraftAnswer } from "@/lib/types/public-survey";

type SaveState = "idle" | "saving" | "saved" | "offline" | "error";

export function useAutosave({
  enabled,
  revision,
  lastSectionId,
  answers,
  save,
  onSaved,
  onError,
}: {
  enabled: boolean;
  revision: number;
  lastSectionId: number | null;
  answers: DraftAnswer[];
  save: (revision: number, sectionId: number | null, answers: DraftAnswer[]) => Promise<Draft>;
  onSaved: (draft: Draft) => void;
  onError: (message: string) => void;
}) {
  const [state, setState] = useState<SaveState>("idle");
  const revisionRef = useRef(revision);
  const snapshotRef = useRef({ lastSectionId, answers });
  const key = JSON.stringify({ lastSectionId, answers });
  const keyRef = useRef(key);
  const lastSavedRef = useRef<string | null>(null);
  const inFlightRef = useRef<Promise<void> | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const persistRef = useRef<() => Promise<void>>(async () => undefined);

  useEffect(() => { revisionRef.current = revision; }, [revision]);
  useEffect(() => {
    snapshotRef.current = { lastSectionId, answers };
    keyRef.current = key;
  }, [answers, key, lastSectionId]);

  const persist = useCallback(async (): Promise<void> => {
    if (!enabled || keyRef.current === lastSavedRef.current) return;
    if (inFlightRef.current) return inFlightRef.current;
    const savingKey = keyRef.current;
    const snapshot = snapshotRef.current;
    let failed = false;
    const operation = (async () => {
      if (typeof navigator !== "undefined" && !navigator.onLine) {
        setState("offline");
        return;
      }
      setState("saving");
      try {
        const draft = await save(revisionRef.current, snapshot.lastSectionId, snapshot.answers);
        revisionRef.current = draft.revision;
        lastSavedRef.current = savingKey;
        setState("saved");
        onSaved(draft);
      } catch (error) {
        failed = true;
        setState(typeof navigator !== "undefined" && !navigator.onLine ? "offline" : "error");
        onError(error instanceof Error ? error.message : "Your progress could not be saved.");
      }
    })().finally(() => { inFlightRef.current = null; });
    inFlightRef.current = operation;
    await operation;
    if (enabled && keyRef.current !== lastSavedRef.current && !failed) {
      timerRef.current = setTimeout(() => { void persistRef.current(); }, 1000);
    }
  }, [enabled, onError, onSaved, save]);

  useEffect(() => { persistRef.current = persist; }, [persist]);

  useEffect(() => {
    if (!enabled) return;
    if (lastSavedRef.current === null) {
      lastSavedRef.current = key;
      setState("saved");
      return;
    }
    if (key === lastSavedRef.current) return;
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => { void persist(); }, 800);
    return () => { if (timerRef.current) clearTimeout(timerRef.current); };
  }, [enabled, key, persist]);

  useEffect(() => {
    const retry = () => { if (enabled && keyRef.current !== lastSavedRef.current) void persist(); };
    window.addEventListener("online", retry);
    return () => window.removeEventListener("online", retry);
  }, [enabled, persist]);

  const flush = useCallback(async () => {
    if (timerRef.current) clearTimeout(timerRef.current);
    await persist();
    if (inFlightRef.current) await inFlightRef.current;
  }, [persist]);

  return { state, flush };
}
