import HomeHero from "./components/HomeHero";
import Insights from "./components/Insights";
import { contracts, label, options, sheetFor, TYPE_PLAIN } from "@/lib/data";

export const dynamic = "force-static";

export default function Home() {
  const o = options();
  const types = o.types.filter(([t]) => t !== "none_fit").map(([t, k]) => [t, TYPE_PLAIN[t] || label(t), k] as [string, string, number]);
  const industries = o.industries.filter(([i]) => i !== "Not stated").map(([i, k]) => [i, i, k] as [string, string, number]);
  return (
    <>
      <HomeHero n={contracts().length} initial={sheetFor("supply_and_manufacturing")} types={types} industries={industries} />

      <Insights />

    </>
  );
}
