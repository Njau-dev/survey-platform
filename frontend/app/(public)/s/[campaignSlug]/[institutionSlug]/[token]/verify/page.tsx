import { PublicVerification } from "@/components/surveys/PublicVerification";

export default async function VerifyRespondentPage({ params }: { params: Promise<{ campaignSlug: string; institutionSlug: string; token: string }> }) {
  return <PublicVerification route={await params}/>;
}
