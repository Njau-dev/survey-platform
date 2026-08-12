import type {
  DraftAnswer,
  PublicDefinition,
  PublicQuestion,
  PublicRule,
  Visibility,
} from "@/lib/types/public-survey";

function optionIds(answer: DraftAnswer | undefined): number[] {
  if (!answer?.value) return [];
  if ("option_id" in answer.value) return [answer.value.option_id];
  if ("option_ids" in answer.value) return answer.value.option_ids;
  return [];
}

function text(answer: DraftAnswer | undefined): string {
  return answer?.value && "text" in answer.value ? answer.value.text.trim() : "";
}

function matches(rule: PublicRule, answer: DraftAnswer | undefined): boolean {
  const selected = optionIds(answer);
  const candidate = text(answer);
  const answered = selected.length > 0 || candidate.length > 0;
  if (rule.operator === "is_answered") return answered;
  if (rule.operator === "is_not_answered") return !answered;
  if (!answered) return false;
  if (rule.comparison_option_id !== null) {
    const contains = selected.includes(rule.comparison_option_id);
    return ["equals", "contains"].includes(rule.operator) ? contains : !contains;
  }
  const comparison = (rule.comparison_value ?? "").trim().toLocaleLowerCase();
  const value = candidate.toLocaleLowerCase();
  if (rule.operator === "equals") return value === comparison;
  if (rule.operator === "does_not_equal") return value !== comparison;
  if (rule.operator === "contains") return value.includes(comparison);
  return !value.includes(comparison);
}

export function evaluatePublicVisibility(
  definition: PublicDefinition,
  answers: Record<number, DraftAnswer>,
): Visibility {
  const sectionIds = new Set(definition.sections.map((section) => section.id));
  const questions = definition.sections.flatMap((section) => section.questions);
  const questionSections = new Map(questions.map((question) => [question.id, question.section_id]));
  const questionIds = new Set(questions.map((question) => question.id));
  const showSections = new Set(definition.rules.filter((rule) => rule.action === "show_section").map((rule) => rule.target_section_id).filter((id): id is number => id !== null));
  const showQuestions = new Set(definition.rules.filter((rule) => rule.action === "show_question").map((rule) => rule.target_question_id).filter((id): id is number => id !== null));
  const baseSections = new Set([...sectionIds].filter((id) => !showSections.has(id)));
  const baseQuestions = new Set([...questionIds].filter((id) => !showQuestions.has(id)));
  let visibleSections = new Set(baseSections);
  let visibleQuestions = new Set([...baseQuestions].filter((id) => visibleSections.has(questionSections.get(id) ?? -1)));
  for (let attempt = 0; attempt <= sectionsAndQuestions(definition); attempt += 1) {
    const before = `${[...visibleSections].sort().join(",")}|${[...visibleQuestions].sort().join(",")}`;
    const nextSections = new Set(baseSections);
    const nextQuestions = new Set(baseQuestions);
    for (const rule of definition.rules) {
      if (!visibleQuestions.has(rule.source_question_id) || !matches(rule, answers[rule.source_question_id])) continue;
      if (rule.action === "show_section" && rule.target_section_id !== null) nextSections.add(rule.target_section_id);
      if (rule.action === "hide_section" && rule.target_section_id !== null) nextSections.delete(rule.target_section_id);
      if (rule.action === "show_question" && rule.target_question_id !== null) nextQuestions.add(rule.target_question_id);
      if (rule.action === "hide_question" && rule.target_question_id !== null) nextQuestions.delete(rule.target_question_id);
    }
    visibleSections = nextSections;
    visibleQuestions = new Set([...nextQuestions].filter((id) => visibleSections.has(questionSections.get(id) ?? -1)));
    const after = `${[...visibleSections].sort().join(",")}|${[...visibleQuestions].sort().join(",")}`;
    if (before === after) break;
  }
  const availableOptions: Record<number, Set<number>> = {};
  for (const question of questions) {
    const selected = question.option_filter_source_question_id
      ? new Set(
          visibleQuestions.has(question.option_filter_source_question_id)
            ? optionIds(answers[question.option_filter_source_question_id])
            : [],
        )
      : null;
    availableOptions[question.id] = new Set(
      question.options
        .filter((option) => !selected || (option.source_option_id !== null && selected.has(option.source_option_id)))
        .map((option) => option.id),
    );
  }
  return { sectionIds: visibleSections, questionIds: visibleQuestions, availableOptions };
}

function sectionsAndQuestions(definition: PublicDefinition) {
  return definition.sections.length + definition.sections.reduce((total, section) => total + section.questions.length, 0) + 1;
}

export function questionComplete(question: PublicQuestion, answer: DraftAnswer | undefined): boolean {
  if (!answer?.value) return false;
  if ("option_id" in answer.value) return true;
  if ("option_ids" in answer.value) return answer.value.option_ids.length >= (question.min_choices ?? 1);
  if ("text" in answer.value) return answer.value.text.trim().length > 0;
  if ("matrix" in answer.value) return answer.value.matrix.length === question.matrix_rows.length;
  return false;
}
