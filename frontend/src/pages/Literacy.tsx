import { FinalCta, HowItWorks, LuxHero, NetworkSection } from "@/features/home/Showcase";
import { Story } from "@/features/home/Story";
import { useFeedHome } from "@/services/queries";

export default function Literacy() {
  const { data: feed } = useFeedHome();
  return (
    <>
      <LuxHero d={feed} />
      <Story />
      <HowItWorks />
      <NetworkSection />
      <FinalCta />
    </>
  );
}
