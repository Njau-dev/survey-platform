import { PublicErrorCard } from "@/components/surveys/PublicSurveyFrame";

export default function ClosedSurveyPage() {
  return <PublicErrorCard title="This survey is closed" message="This questionnaire is no longer accepting responses. Contact your institution if you believe you received this message in error."/>;
}
