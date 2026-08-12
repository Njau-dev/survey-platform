export type SafeCount = {
  count: number | null;
  suppressed: boolean;
  suppression_threshold?: number;
  display: string;
};

export type AnalyticsFilters = {
  campaign_institution_id?: number;
  role?: string;
  department_external_id?: number;
  department_unknown?: boolean;
  date_from?: string;
  date_to?: string;
};

export type CampaignAnalyticsBase = {
  campaign: { id: number; name: string; status: string; version: string };
  filters: AnalyticsFilters;
  reporting_timezone: string;
  total_responses: number | null;
  response_count: number | null;
  suppressed: boolean;
  suppression_threshold: number;
  display: string;
};

export type OptionMetric = {
  option_id: number;
  label: string;
  score: number | null;
  is_exclusion: boolean;
  count: number | null;
  suppressed: boolean;
  display: string;
  percentage: number | null;
};

export type MatrixRowMetric = {
  row_id: number;
  code: string;
  label: string;
  answered: SafeCount;
  average: number | null;
  valid_scored: SafeCount;
  options: OptionMetric[] | null;
};

export type QuestionResult = {
  eligible: SafeCount;
  answered: SafeCount;
  metrics: {
    options?: OptionMetric[];
    average?: number | null;
    valid_scored?: SafeCount;
    matrix_rows?: MatrixRowMetric[];
    text_available?: boolean;
  } | null;
};

export type QuestionSummary = {
  code: string;
  prompt: string;
  question_type: string;
  section_id: number;
  section_title: string;
  result: QuestionResult | null;
};

export type OverviewData = CampaignAnalyticsBase & {
  total_responses: number;
  kpis: { code: string; label: string; available?: boolean; average: number | null; valid_scored: SafeCount }[] | null;
  submissions_by_day: { date: string; count: number; suppressed: false; display: string }[] | null;
  hidden_days_present?: boolean;
};

export type BreakdownBucket = {
  key: string;
  label: string;
  count: number | null;
  suppressed: boolean;
  display: string;
  campaign_institution_id?: number;
  role?: string;
  department_external_id?: number | null;
  department_unknown?: boolean;
};

export type BreakdownData = CampaignAnalyticsBase & {
  dimension: "institution" | "role" | "department";
  buckets: BreakdownBucket[] | null;
  hidden_groups_present: boolean;
};

export type QuestionsData = CampaignAnalyticsBase & {
  group: "technical" | "support" | "training" | null;
  group_available: boolean;
  questions: QuestionSummary[];
};

export type CommentItem = {
  question_code: string;
  prompt: string;
  kind: "answer" | "comment";
  text: string;
  submitted_date: string;
};

export type CommentsData = CampaignAnalyticsBase & {
  privacy_notice: string;
  items: CommentItem[] | null;
  has_more: boolean;
  page: number;
};

export type AnalyticsEnvelope<T> = { data: T; request_id: string };
