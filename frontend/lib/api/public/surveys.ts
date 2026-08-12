import { apiRequest } from "@/lib/api/client";
import type {
  Draft,
  DraftAnswer,
  Participation,
  PublicContext,
  PublicDefinition,
  PublicRoute,
} from "@/lib/types/public-survey";

type Envelope<T> = { data: T; request_id: string };

function base(route: PublicRoute) {
  return `/public/surveys/${encodeURIComponent(route.campaignSlug)}/${encodeURIComponent(route.institutionSlug)}/${encodeURIComponent(route.token)}`;
}

export const getPublicContext = (route: PublicRoute) =>
  apiRequest<Envelope<PublicContext>>(base(route));

export const getParticipation = (route: PublicRoute) =>
  apiRequest<Envelope<Participation>>(`${base(route)}/session`);

export const verifyParticipant = (route: PublicRoute, identifier: string) =>
  apiRequest<Envelope<Participation>>(`${base(route)}/verify`, {
    method: "POST",
    body: JSON.stringify({ identifier }),
  });

export const selectParticipantRole = (route: PublicRoute, role: string) =>
  apiRequest<Envelope<Participation>>(`${base(route)}/role`, {
    method: "POST",
    body: JSON.stringify({ role }),
  });

export const startQuestionnaire = (route: PublicRoute) =>
  apiRequest<Envelope<Draft>>(`${base(route)}/start`, { method: "POST" });

export const getPublicDefinition = (route: PublicRoute) =>
  apiRequest<Envelope<PublicDefinition>>(`${base(route)}/definition`);

export const getDraft = (route: PublicRoute) =>
  apiRequest<Envelope<Draft>>(`${base(route)}/draft`);

export const saveDraft = (
  route: PublicRoute,
  payload: { expected_revision: number; last_section_id: number | null; answers: DraftAnswer[] },
) => apiRequest<Envelope<Draft>>(`${base(route)}/draft`, {
  method: "PUT",
  body: JSON.stringify(payload),
});

export const submitQuestionnaire = (route: PublicRoute, idempotencyKey: string) =>
  apiRequest<Envelope<{ status: "submitted" }>>(`${base(route)}/submit`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
  });
