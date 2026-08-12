import { PublicLanding } from "@/components/surveys/PublicLanding";

export default async function SurveyLandingPage({ params }: { params: Promise<{ campaignSlug: string; institutionSlug: string; token: string }> }) {
  return <PublicLanding route={await params}/>;
}
