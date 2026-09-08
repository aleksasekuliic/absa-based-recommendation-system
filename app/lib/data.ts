import fs from "node:fs";
import path from "node:path";
import { cookies } from "next/headers";

/**
 * 813 users, 695 items, 11,809 reviews - all precomputed by the pipeline and never
 * written at runtime, so it is read off disk once at boot instead of out of a
 * database. Regenerate with `python pipeline/08_export.py`.
 */
const read = <T>(name: string): T =>
  JSON.parse(fs.readFileSync(path.join(process.cwd(), "app", "data", `${name}.json`), "utf-8"));

export type UserAspect = { aspect: string; mentions: number; sentiment: number; weight: number };
export type ItemAspect = { aspect: string; mentions: number; sentiment: number };
export type User = { id: string; handle: string; reviews: number; aspects: UserAspect[] };
export type Item = {
  asin: string;
  title: string | null;
  store: string | null;
  price: string | null;
  rating: number | null;
  ratingCount: number | null;
  image: string | null;
  specs: Record<string, string>;
  aspects: ItemAspect[];
};
export type Review = {
  parent_asin: string;
  rating: number;
  title: string;
  text: string;
  timestamp: number;
};
export type Hit = Item & { rank: number; score: number; explanation: string };

const users: Record<string, User> = read("users");
const catalog: Item[] = read("catalog");
const scores: Record<string, (number | null)[]> = read("scores"); // aligned to catalog order
const reviews: Record<string, Review[]> = read("reviews");

export const PASSWORD = "ace-demo"; // one shared demo password; there are no real accounts

export const userByHandle = (handle: string) => users[handle.trim().toLowerCase()];

/** price_value -> price value. Aspect names are snake_case everywhere upstream. */
export const label = (aspect: string) => aspect.replace(/_/g, " ");

/**
 * The explanation template from 06_explain.py, applied to any item rather than only
 * the precomputed top ten: the two aspects the user cares about most that this item
 * is also praised for.
 */
const REASONS = 2;

function explain(user: User, item: Item): string {
  const clauses = user.aspects
    .flatMap((mine) => {
      const theirs = item.aspects.find((a) => a.aspect === mine.aspect);
      if (!theirs || theirs.sentiment <= 0) return [];
      return [{ mine, theirs, strength: mine.weight * theirs.sentiment }];
    })
    .sort((a, b) => b.strength - a.strength)
    .slice(0, REASONS)
    .map(
      ({ mine, theirs }) =>
        `you value ${label(mine.aspect)} (mentioned in ${mine.mentions} of your reviews) ` +
        `and this scores ${theirs.sentiment >= 0 ? "+" : ""}${theirs.sentiment.toFixed(2)} on it ` +
        `across ${theirs.mentions} review${theirs.mentions > 1 ? "s" : ""}`,
    );

  return clauses.length ? `Recommended because ${clauses.join(" and ")}.` : "";
}

/**
 * Rank the catalog for one user. A query filters by title first; the ordering is
 * always the user's own aspect score, which is the point - two reviewers searching
 * the same word get different orderings.
 */
export function rank(user: User, query: string, limit = 10): Hit[] {
  const needle = query.trim().toLowerCase();
  const row = scores[user.id] ?? [];

  return catalog
    .map((item, i) => ({ item, score: row[i] }))
    .filter(({ item, score }) => score !== null && score !== undefined)
    .filter(({ item }) => !needle || (item.title ?? "").toLowerCase().includes(needle))
    .sort((a, b) => b.score! - a.score!)
    .slice(0, limit)
    .map(({ item, score }, i) => ({ ...item, rank: i + 1, score: score!, explanation: explain(user, item) }));
}

/**
 * What the k-core catalog actually contains, so the hint under the search box is
 * derived from the data rather than asserted. Counted once at boot.
 */
export const searchable = [
  "SSD", "laptop", "headphones", "camera", "monitor", "router", "keyboard", "TV",
  "mouse", "printer", "speaker", "cable",
]
  .map((term) => ({
    term,
    count: catalog.filter((item) => (item.title ?? "").toLowerCase().includes(term.toLowerCase())).length,
  }))
  .filter(({ count }) => count > 0)
  .sort((a, b) => b.count - a.count)
  .slice(0, 6);

export const catalogSize = catalog.length;

/** The reviewer named by the session cookie, or null when nobody is signed in. */
export async function currentUser() {
  const id = (await cookies()).get("ace_user")?.value;
  if (!id) return null;
  const user = Object.values(users).find((candidate) => candidate.id === id);
  if (!user) return null;
  return { user, reviews: reviews[id] ?? [] };
}
