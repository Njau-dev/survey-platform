export const SURVEY_ROLES = [
  "system_administrator",
  "deputy_principal_academics",
  "hod",
  "trainer",
  "quality_assurance_officer",
  "assessment_officer",
  "trainee",
] as const;

export type SurveyRole = (typeof SURVEY_ROLES)[number];
export type QuestionType =
  | "information_block" | "single_choice" | "multiple_choice" | "short_text" | "long_text"
  | "rating_scale" | "agreement_scale" | "satisfaction_scale" | "ease_scale"
  | "frequency_scale" | "likelihood_scale" | "matrix";

export type SurveyOption = { id: number; question_id: number; label: string; score: number | null; is_exclusion_option: boolean; source_option_id: number | null; position: number };
export type MatrixRow = { id: number; question_id: number; code: string; label: string; position: number };
export type SurveyQuestion = {
  id: number; section_id: number; code: string | null; question_type: QuestionType; prompt: string;
  is_required: boolean; comments_enabled: boolean; comments_prompt: string | null;
  min_choices: number | null; max_choices: number | null; max_length: number | null;
  scale_kind: string | null; option_filter_source_question_id: number | null; position: number;
  roles: SurveyRole[]; options: SurveyOption[]; matrix_rows: MatrixRow[];
};
export type SurveySection = { id: number; title: string; description: string | null; position: number; roles: SurveyRole[]; questions: SurveyQuestion[] };
export type SurveyRule = { id: number; source_question_id: number; operator: string; comparison_option_id: number | null; comparison_value: string | null; action: string; target_question_id: number | null; target_section_id: number | null; position: number };
export type SurveyTemplateSummary = { id: number; name: string; description: string | null; status: "draft" | "active" | "retired"; revision: number; current_locked_version_id: number | null; created_at: string; updated_at: string };
export type SurveyTemplate = SurveyTemplateSummary & { sections: SurveySection[]; rules: SurveyRule[] };
export type SurveyVersion = { id: number; template_id: number; version_label: string; version_major: number; version_minor: number; snapshot_name: string; snapshot_description: string | null; status: "draft" | "locked" | "superseded"; source_template_revision: number; content_hash: string; locked_at: string | null; created_at: string; updated_at: string };
export type ValidationIssue = { code: string; message: string; entity_type: string | null; entity_id: number | null };
export type ValidationResult = { valid: boolean; errors: ValidationIssue[]; warnings: ValidationIssue[] };

export const QUESTION_TYPES: { value: QuestionType; label: string }[] = [
  { value: "information_block", label: "Information block" },
  { value: "single_choice", label: "Single choice" },
  { value: "multiple_choice", label: "Multiple choice" },
  { value: "short_text", label: "Short text" },
  { value: "long_text", label: "Long text" },
  { value: "rating_scale", label: "Custom five-point scale" },
  { value: "agreement_scale", label: "Agreement scale" },
  { value: "satisfaction_scale", label: "Satisfaction scale" },
  { value: "ease_scale", label: "Ease scale" },
  { value: "frequency_scale", label: "Frequency scale" },
  { value: "likelihood_scale", label: "Likelihood scale" },
  { value: "matrix", label: "Matrix" },
];

export function roleLabel(role: string) {
  return role.split("_").map((part) => part === "hod" ? "HOD" : part[0].toUpperCase() + part.slice(1)).join(" ");
}
