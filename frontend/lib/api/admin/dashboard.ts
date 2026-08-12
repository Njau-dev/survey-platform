import { apiRequest } from "@/lib/api/client";

type Envelope<T> = { data: T; request_id: string };

export type DashboardCampaign = {
  id: number;
  name: string;
  status: string;
  effective_status: string;
  version_label: string | null;
  institution_count: number;
  response_count: number;
  opens_at: string | null;
  closes_at: string | null;
};

export type DashboardData = {
  generated_at: string;
  reporting_timezone: string;
  analytics_min_group_size: number;
  summary: {
    institutions: { total: number; active: number; inactive: number };
    templates: number;
    versions: { locked: number; superseded: number };
    campaigns: number;
    submitted_responses: number;
    administrators: { total: number; active: number };
  };
  campaign_lifecycle: Record<string, number>;
  response_activity: { date: string; count: number | null; suppressed: boolean; display: string }[];
  hidden_days_present: boolean;
  campaigns: DashboardCampaign[];
  selected_campaign: DashboardCampaign | null;
  selected_campaign_analytics: {
    kpis: { code: string; label: string; available: boolean; average: number | null }[] | null;
    response_count: number | null;
    suppressed: boolean;
  } | null;
  institution_activity: { key: string; label: string; count: number | null; suppressed: boolean }[] | null;
  role_distribution: { key: string; label: string; count: number | null; suppressed: boolean }[] | null;
  recent_campaigns: DashboardCampaign[];
  recent_audit_activity: { id: number; action: string; actor_name: string | null; entity_label: string | null; created_at: string }[];
  institution_sync: { last_synced_at: string | null };
};

export function getDashboard(campaignId?: number) {
  const query = campaignId ? `?campaign_id=${campaignId}` : "";
  return apiRequest<Envelope<DashboardData>>(`/admin/dashboard${query}`);
}
