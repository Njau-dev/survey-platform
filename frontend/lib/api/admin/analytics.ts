import { apiRequest } from "@/lib/api/client";
import type {
  AnalyticsEnvelope,
  AnalyticsFilters,
  BreakdownData,
  CommentsData,
  OverviewData,
  QuestionsData,
} from "@/types/analytics";

function query(filters: AnalyticsFilters, extra: Record<string, string | number | undefined> = {}) {
  const params = new URLSearchParams();
  Object.entries({ ...filters, ...extra }).forEach(([key, value]) => {
    if (value !== undefined && value !== false && value !== "") params.set(key, String(value));
  });
  return params.size ? `?${params.toString()}` : "";
}

export const getAnalyticsOverview = (campaignId: number, filters: AnalyticsFilters = {}) =>
  apiRequest<AnalyticsEnvelope<OverviewData>>(`/admin/campaigns/${campaignId}/analytics/overview${query(filters)}`);

export const getAnalyticsBreakdown = (
  campaignId: number,
  dimension: "institution" | "role" | "department",
  filters: AnalyticsFilters = {},
) => apiRequest<AnalyticsEnvelope<BreakdownData>>(`/admin/campaigns/${campaignId}/analytics/breakdowns/${dimension}${query(filters)}`);

export const getQuestionAnalytics = (
  campaignId: number,
  filters: AnalyticsFilters = {},
  group?: "technical" | "support" | "training",
) => apiRequest<AnalyticsEnvelope<QuestionsData>>(`/admin/campaigns/${campaignId}/analytics/questions${query(filters, { group })}`);

export const getComments = (
  campaignId: number,
  filters: AnalyticsFilters = {},
  options: { page?: number; questionCode?: string; order?: "newest" | "oldest" } = {},
) => apiRequest<AnalyticsEnvelope<CommentsData>>(
  `/admin/campaigns/${campaignId}/analytics/comments${query(filters, {
    page: options.page,
    question_code: options.questionCode,
    order: options.order,
  })}`,
);
