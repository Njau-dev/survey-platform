export const CAMPAIGN_STATUSES = ["draft", "scheduled", "published", "paused", "closed", "archived"] as const;
export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];

export type CampaignVersionSummary = {
  id: number;
  template_id: number;
  template_name: string;
  version_label: string;
  status: "draft" | "locked" | "superseded";
  locked_at: string | null;
};

export type CampaignInstitution = {
  id: number;
  campaign_id: number;
  institution_id: number;
  institution_name_snapshot: string;
  institution_domain_snapshot: string;
  institution_slug: string;
  token_prefix: string;
  public_url: string | null;
  enabled: boolean;
  current_institution_active: boolean;
  token_issued_at: string;
  created_at: string;
  updated_at: string;
};

export type CampaignSummary = {
  id: number;
  name: string;
  description: string | null;
  slug: string;
  survey_version_id: number;
  status: CampaignStatus;
  effective_status: CampaignStatus;
  revision: number;
  opens_at: string | null;
  closes_at: string | null;
  published_at: string | null;
  closed_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  institution_count: number;
  enabled_institution_count: number;
  version: CampaignVersionSummary;
};

export type Campaign = CampaignSummary & { institutions: CampaignInstitution[] };

export type IssuedLink = {
  campaign_institution_id: number;
  institution_name: string;
  token_prefix: string;
  public_url: string;
};

export type CampaignValidationIssue = { code: string; path: string; message: string };
export type CampaignValidation = {
  valid: boolean;
  errors: CampaignValidationIssue[];
  warnings: CampaignValidationIssue[];
};

export function campaignStatusLabel(value: CampaignStatus) {
  return value[0].toUpperCase() + value.slice(1);
}

export function formatCampaignDate(value: string | null) {
  if (!value) return "Not set";
  const aware = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  const date = new Date(aware);
  if (Number.isNaN(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat("en-KE", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function toDateTimeLocal(value: string | null) {
  if (!value) return "";
  const aware = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  const date = new Date(aware);
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60_000).toISOString().slice(0, 16);
}
