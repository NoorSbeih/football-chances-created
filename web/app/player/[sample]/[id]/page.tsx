import type { Metadata } from "next";
import Link from "next/link";

import { PercentBars } from "@/components/charts";
import { count, pct } from "@/lib/format";
import { loadProfile, loadStudy, playerParams } from "@/lib/load";

type Props = { params: Promise<{ sample: string; id: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return playerParams();
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { sample, id } = await params;
  const profile = loadProfile(sample, id);
  return { title: `${profile.name} · Chances created` };
}

export default async function PlayerPage({ params }: Props) {
  const { sample, id } = await params;
  const study = loadStudy();
  const profile = loadProfile(sample, id);

  return (
    <main className="page">
      <p className="kicker">
        {profile.sample_name} · {profile.group_label}
      </p>
      <h1>{profile.name}</h1>
      <p className="measure verdict">
        {profile.team}. {count(profile.minutes)} minutes, {count(profile.primary_minutes)} of them
        in this group. The bars are percentiles among the {count(profile.peers)}{" "}
        {profile.group_label.toLowerCase()} with at least {count(study.thresholds.minutes_floor)}{" "}
        minutes and {pct(study.thresholds.primary_share)} of them here. 100 is the highest in that
        group.
      </p>
      <PercentBars bars={profile.bars} />
      <p className="measure">
        An illustration of where these numbers sit on the chain. Not a scouting card, and not a
        claim that one player is more creative than another.
      </p>
      <p className="measure">
        <Link href={`/position/${profile.sample}/${profile.group}`}>
          Back to {profile.group_label}
        </Link>
      </p>
    </main>
  );
}
