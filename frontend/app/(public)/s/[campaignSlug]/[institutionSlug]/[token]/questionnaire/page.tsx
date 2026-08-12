import { PublicQuestionnaire } from "@/components/surveys/PublicQuestionnaire";

export default async function QuestionnairePage({ params }: { params: Promise<{ campaignSlug: string; institutionSlug: string; token: string }> }) {
  return <PublicQuestionnaire route={await params}/>;
}
