import { apiRequest } from "@/lib/api/client";
import type { Campaign, CampaignStatus, CampaignSummary, CampaignValidation, IssuedLink } from "@/types/campaign";

type Envelope<T> = { data: T; request_id: string };
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export function listCampaigns(search = "", status?: CampaignStatus | "") {
  const params = new URLSearchParams();
  if (search) params.set("search", search);
  if (status) params.set("status", status);
  const query = params.size ? `?${params.toString()}` : "";
  return apiRequest<Envelope<CampaignSummary[]>>(`/admin/campaigns${query}`);
}

export const createCampaign = (body: { name: string; description?: string; survey_version_id: number; opens_at?: string; closes_at?: string }) =>
  apiRequest<Envelope<Campaign>>("/admin/campaigns", json("POST", body));
export const getCampaign = (id: number) => apiRequest<Envelope<Campaign>>(`/admin/campaigns/${id}`);
export const updateCampaign = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<Campaign>>(`/admin/campaigns/${id}`, json("PATCH", body));
export const deleteCampaign = (id: number, revision: number) => apiRequest<void>(`/admin/campaigns/${id}?expected_revision=${revision}`, { method: "DELETE" });
export const validateCampaign = (id: number) => apiRequest<Envelope<CampaignValidation>>(`/admin/campaigns/${id}/validate`, json("POST"));

export const transitionCampaign = (id: number, action: "publish" | "pause" | "resume" | "close" | "archive", revision: number) =>
  apiRequest<Envelope<Campaign>>(`/admin/campaigns/${id}/${action}`, json("POST", { expected_revision: revision }));

export const getCampaignInstitutions = (id: number) => apiRequest<Envelope<Campaign>>(`/admin/campaigns/${id}/institutions`);
export const replaceCampaignInstitutions = (id: number, institutionIds: number[], revision: number) =>
  apiRequest<Envelope<{ campaign: Campaign; issued_links: IssuedLink[] }>>(`/admin/campaigns/${id}/institutions`, json("PUT", { institution_ids: institutionIds, expected_revision: revision }));
export const setCampaignInstitutionEnabled = (campaignId: number, distributionId: number, enabled: boolean, revision: number) =>
  apiRequest<Envelope<Campaign>>(`/admin/campaigns/${campaignId}/institutions/${distributionId}`, json("PATCH", { enabled, expected_revision: revision }));
export const regenerateCampaignLink = (campaignId: number, distributionId: number, revision: number) =>
  apiRequest<Envelope<{ campaign_revision: number; distribution: Campaign["institutions"][number]; issued_link: IssuedLink }>>(`/admin/campaigns/${campaignId}/institutions/${distributionId}/regenerate-link`, json("POST", { expected_revision: revision }));
