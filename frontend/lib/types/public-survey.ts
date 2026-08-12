export type PublicRoute = {
  campaignSlug: string;
  institutionSlug: string;
  token: string;
};

export type PublicContext = {
  state: string;
  campaign_name: string;
  campaign_description: string | null;
  institution_name: string;
  questionnaire_name: string;
  questionnaire_description: string | null;
  version_label: string;
  opens_at: string | null;
  closes_at: string | null;
};

export type Participation = {
  status: "pending_role_selection" | "not_started" | "in_progress" | "submitted";
  campaign_name: string;
  institution_name: string;
  department_name: string | null;
  selected_role: string | null;
  allowed_roles: string[];
  role_selection_expires_at: string | null;
  resume_available: boolean;
};

export type PublicOption = {
  id: number;
  label: string;
  is_exclusion_option: boolean;
  source_option_id: number | null;
  position: number;
};

export type PublicMatrixRow = { id: number; code: string; label: string; position: number };

export type PublicQuestion = {
  id: number;
  section_id: number;
  code: string | null;
  question_type: string;
  prompt: string;
  is_required: boolean;
  comments_enabled: boolean;
  comments_prompt: string | null;
  min_choices: number | null;
  max_choices: number | null;
  max_length: number | null;
  scale_kind: string | null;
  option_filter_source_question_id: number | null;
  position: number;
  options: PublicOption[];
  matrix_rows: PublicMatrixRow[];
};

export type PublicSection = {
  id: number;
  title: string;
  description: string | null;
  position: number;
  questions: PublicQuestion[];
};

export type PublicRule = {
  id: number;
  source_question_id: number;
  operator: string;
  comparison_option_id: number | null;
  comparison_value: string | null;
  action: string;
  target_question_id: number | null;
  target_section_id: number | null;
  position: number;
};

export type PublicDefinition = {
  campaign_name: string;
  institution_name: string;
  questionnaire_name: string;
  questionnaire_description: string | null;
  version_label: string;
  selected_role: string;
  sections: PublicSection[];
  rules: PublicRule[];
  initial_visible_section_ids: number[];
  initial_visible_question_ids: number[];
  available_option_ids: Record<string, number[]>;
};

export type AnswerValue =
  | { option_id: number }
  | { option_ids: number[] }
  | { text: string }
  | { matrix: { row_id: number; option_id: number }[] };

export type DraftAnswer = {
  question_id: number;
  value: AnswerValue | null;
  comment_text: string | null;
};

export type Draft = {
  revision: number;
  last_section_id: number | null;
  last_saved_at: string;
  answers: DraftAnswer[];
  visible_section_ids: number[];
  visible_question_ids: number[];
  available_option_ids: Record<string, number[]>;
  progress: { completed_units: number; total_units: number; percent: number };
};

export type Visibility = {
  sectionIds: Set<number>;
  questionIds: Set<number>;
  availableOptions: Record<number, Set<number>>;
};
