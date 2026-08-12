// Public questionnaire validation is intentionally dependency-free. These checks provide
// immediate respondent feedback; the FastAPI validator remains authoritative.
export {
  evaluatePublicVisibility,
  questionComplete,
} from "@/lib/validation/publicSurvey";
