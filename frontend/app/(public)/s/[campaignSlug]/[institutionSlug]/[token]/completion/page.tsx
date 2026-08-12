import { PublicCompletion } from "@/components/surveys/PublicCompletion";

export default async function SurveyCompletionPage({ params }: { params: Promise<{ campaignSlug: string; institutionSlug: string; token: string }> }) {
  return <PublicCompletion route={await params}/>;
}
