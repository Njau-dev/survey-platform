import { useMemo } from "react";

import type { DraftAnswer, PublicDefinition, Visibility } from "@/lib/types/public-survey";
import { questionComplete } from "@/lib/validation/publicSurvey";

export function useSurveyProgress(
  definition: PublicDefinition | null,
  answers: Record<number, DraftAnswer>,
  visibility: Visibility | null,
) {
  return useMemo(() => {
    if (!definition || !visibility) return { completed: 0, total: 0, percent: 0 };
    let completed = 0;
    let total = 0;
    for (const question of definition.sections.flatMap((section) => section.questions)) {
      if (!visibility.questionIds.has(question.id) || !question.is_required || question.question_type === "information_block") continue;
      if (question.question_type === "matrix") {
        total += question.matrix_rows.length;
        const answer = answers[question.id];
        completed += answer?.value && "matrix" in answer.value ? answer.value.matrix.length : 0;
      } else {
        total += 1;
        if (questionComplete(question, answers[question.id])) completed += 1;
      }
    }
    return { completed, total, percent: total === 0 ? 100 : Math.round((completed * 100) / total) };
  }, [answers, definition, visibility]);
}
