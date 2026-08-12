import { apiRequest } from "@/lib/api/client";
import type { SurveyRole, SurveyTemplate, SurveyTemplateSummary, SurveyVersion, ValidationResult } from "@/lib/types/survey";

type Envelope<T> = { data: T; request_id: string };
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export const listTemplates = (search = "") => apiRequest<Envelope<SurveyTemplateSummary[]>>(`/admin/survey-templates${search ? `?search=${encodeURIComponent(search)}` : ""}`);
export const createTemplate = (body: { name: string; description?: string }) => apiRequest<Envelope<SurveyTemplate>>("/admin/survey-templates", json("POST", body));
export const getTemplate = (id: number) => apiRequest<Envelope<SurveyTemplate>>(`/admin/survey-templates/${id}`);
export const updateTemplate = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/survey-templates/${id}`, json("PATCH", body));
export const duplicateTemplate = (id: number, body: { name: string; expected_revision: number }) => apiRequest<Envelope<SurveyTemplate>>(`/admin/survey-templates/${id}/duplicate`, json("POST", body));
export const deleteTemplate = (id: number, revision: number) => apiRequest<void>(`/admin/survey-templates/${id}?expected_revision=${revision}`, { method: "DELETE" });

export const createSection = (templateId: number, body: { title: string; description?: string; roles: SurveyRole[]; expected_revision: number }) => apiRequest<Envelope<SurveyTemplate>>(`/admin/survey-templates/${templateId}/sections`, json("POST", body));
export const updateSection = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/sections/${id}`, json("PATCH", body));
export const deleteSection = (id: number, revision: number, confirmed = false) => apiRequest<void>(`/admin/sections/${id}`, json("DELETE", { expected_revision: revision, delete_dependent_rules: confirmed }));
export const moveSection = (id: number, direction: "up" | "down", revision: number) => apiRequest<Envelope<SurveyTemplate>>(`/admin/sections/${id}/move`, json("POST", { direction, expected_revision: revision }));

export const createQuestion = (sectionId: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/sections/${sectionId}/questions`, json("POST", body));
export const updateQuestion = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/questions/${id}`, json("PATCH", body));
export const deleteQuestion = (id: number, revision: number, confirmed = false) => apiRequest<void>(`/admin/questions/${id}`, json("DELETE", { expected_revision: revision, delete_dependent_rules: confirmed }));
export const moveQuestion = (id: number, direction: "up" | "down", revision: number) => apiRequest<Envelope<SurveyTemplate>>(`/admin/questions/${id}/move`, json("POST", { direction, expected_revision: revision }));
export const duplicateQuestion = (id: number, revision: number) => apiRequest<Envelope<SurveyTemplate>>(`/admin/questions/${id}/duplicate`, json("POST", { expected_revision: revision }));

export const createOption = (questionId: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/questions/${questionId}/options`, json("POST", body));
export const updateOption = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/options/${id}`, json("PATCH", body));
export const deleteOption = (id: number, revision: number, confirmed = false) => apiRequest<void>(`/admin/options/${id}`, json("DELETE", { expected_revision: revision, delete_dependent_rules: confirmed }));
export const moveOption = (id: number, direction: "up" | "down", revision: number) => apiRequest<Envelope<SurveyTemplate>>(`/admin/options/${id}/move`, json("POST", { direction, expected_revision: revision }));

export const createMatrixRow = (questionId: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/questions/${questionId}/matrix-rows`, json("POST", body));
export const updateMatrixRow = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/matrix-rows/${id}`, json("PATCH", body));
export const deleteMatrixRow = (id: number, revision: number) => apiRequest<void>(`/admin/matrix-rows/${id}`, json("DELETE", { expected_revision: revision }));
export const moveMatrixRow = (id: number, direction: "up" | "down", revision: number) => apiRequest<Envelope<SurveyTemplate>>(`/admin/matrix-rows/${id}/move`, json("POST", { direction, expected_revision: revision }));

export const createRule = (questionId: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/questions/${questionId}/rules`, json("POST", body));
export const updateRule = (id: number, body: Record<string, unknown>) => apiRequest<Envelope<SurveyTemplate>>(`/admin/rules/${id}`, json("PATCH", body));
export const deleteRule = (id: number, revision: number) => apiRequest<void>(`/admin/rules/${id}`, json("DELETE", { expected_revision: revision }));
export const validateTemplate = (id: number) => apiRequest<Envelope<ValidationResult>>(`/admin/survey-templates/${id}/validate`, json("POST"));
export const previewTemplate = (id: number, role: SurveyRole, answers: unknown[]) => apiRequest<Envelope<{ visible_section_ids: number[]; visible_question_ids: number[]; available_option_ids: Record<string, number[]> }>>(`/admin/survey-templates/${id}/preview`, json("POST", { role, answers }));

export const listTemplateVersions = (id: number) => apiRequest<Envelope<SurveyVersion[]>>(`/admin/survey-templates/${id}/versions`);
export const listVersions = (selectableOnly = false) => apiRequest<Envelope<SurveyVersion[]>>(`/admin/survey-versions${selectableOnly ? "?selectable_only=true" : ""}`);
export const createVersion = (id: number, label: string, revision: number) => apiRequest<Envelope<SurveyVersion & { definition: SurveyTemplate }>>(`/admin/survey-templates/${id}/versions`, json("POST", { version_label: label, expected_revision: revision }));
export const getVersion = (id: number) => apiRequest<Envelope<SurveyVersion & { definition: SurveyTemplate }>>(`/admin/survey-versions/${id}`);
export const approveVersion = (id: number) => apiRequest<Envelope<SurveyVersion & { definition: SurveyTemplate }>>(`/admin/survey-versions/${id}/approve-and-lock`, json("POST"));
export const deleteVersion = (id: number) => apiRequest<void>(`/admin/survey-versions/${id}`, json("DELETE"));
