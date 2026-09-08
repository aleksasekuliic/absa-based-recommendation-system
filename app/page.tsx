import Link from "next/link";
import { redirect } from "next/navigation";

import { signOut } from "./actions";
import LogoMark from "./components/logo-mark";
import { catalogSize, currentUser, label, rank, searchable, type UserAspect } from "./lib/data";

const signed = (value: number) => `${value >= 0 ? "+" : ""}${value.toFixed(2)}`;
const tone = (value: number) => (value >= 0 ? "text-[#8FBF9F]" : "text-[#D98B7A]");

const Heading = ({ children, note }: { children: string; note?: string }) => (
  <div className="mb-6 flex items-baseline justify-between gap-4 border-b border-[#232427] pb-3">
    <h2 className="font-mono text-xs tracking-[0.3em] text-[#8A8F94] uppercase">{children}</h2>
    {note && <span className="shrink-0 font-mono text-xs text-[#4A4D50]">{note}</span>}
  </div>
);

/** One row of the aspect profile: how often they raise it, and how they judge it. */
const AspectBar = ({ aspect, widest }: { aspect: UserAspect; widest: number }) => (
  <div className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1">
    <span className="text-sm capitalize">{label(aspect.aspect)}</span>
    <span className={`font-mono text-xs ${tone(aspect.sentiment)}`}>{signed(aspect.sentiment)}</span>
    <div className="h-[3px] bg-[#1B1C1F]">
      <div className="h-full bg-[#8A8F94]" style={{ width: `${(aspect.weight / widest) * 100}%` }} />
    </div>
    <span className="font-mono text-xs text-[#4A4D50]">{aspect.mentions}&times;</span>
  </div>
);

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const session = await currentUser();
  if (!session) redirect("/login");

  const { user, reviews } = session;
  const query = (await searchParams).q?.trim() ?? "";
  const hits = rank(user, query);
  const widest = Math.max(...user.aspects.map((a) => a.weight), 1);

  return (
    <div className="min-h-dvh bg-[#0A0A0B] text-[#EDEDED]">
      <header className="flex items-center justify-between border-b border-[#232427] px-6 py-4 md:px-10">
        <Link href="/">
          <LogoMark className="h-7 w-auto" />
        </Link>
        <div className="flex items-center gap-5">
          <span className="font-mono text-xs text-[#6B6F72]">{user.handle}</span>
          <form action={signOut}>
            <button
              type="submit"
              className="h-9 border border-[#232427] px-4 font-mono text-xs text-[#8A8F94]
                         transition-colors hover:border-[#8A8F94] hover:text-[#EDEDED]"
            >
              Sign out
            </button>
          </form>
        </div>
      </header>

      <section className="border-b border-[#232427] px-6 py-16 md:px-10 md:py-24">
        <form className="mx-auto max-w-3xl" role="search">
          <label htmlFor="q" className="sr-only">
            Search the catalog
          </label>
          <input
            id="q"
            name="q"
            defaultValue={query}
            placeholder="Search whatever you need"
            autoComplete="off"
            className="h-16 w-full border border-[#34373B] bg-[#131417] px-5 text-lg text-[#EDEDED]
                       outline-none transition-colors placeholder:text-[#4A4D50]
                       focus-visible:border-[#8A8F94] focus-visible:bg-[#17181C] md:h-20 md:text-2xl"
          />
          <p className="mt-4 flex flex-wrap items-baseline gap-x-4 gap-y-2 font-mono text-xs text-[#4A4D50]">
            <span>{catalogSize} items in the catalog &mdash; try</span>
            {searchable.map(({ term, count }) => (
              <Link
                key={term}
                href={`/?q=${encodeURIComponent(term)}`}
                className="text-[#8A8F94] underline-offset-4 hover:underline"
              >
                {term} <span className="text-[#4A4D50]">({count})</span>
              </Link>
            ))}
          </p>
        </form>
      </section>

      <main className="mx-auto grid max-w-6xl gap-14 px-6 py-12 md:px-10 lg:grid-cols-[320px_1fr] lg:items-start">
        <section className="lg:sticky lg:top-12">
          <Heading note={`${user.reviews} reviews`}>What you look for</Heading>
          <div className="space-y-4">
            {user.aspects.map((aspect) => (
              <AspectBar key={aspect.aspect} aspect={aspect} widest={widest} />
            ))}
          </div>
          <p className="mt-6 text-xs leading-relaxed text-[#6B6F72]">
            Built from the aspects you raise in your own reviews, not from the stars you gave.
            Two reviewers who both rate a product four stars sit far apart here if they praise
            different things &mdash; which is why the same search returns a different order for
            each of them.
          </p>
        </section>

        <section>
          <Heading note={query ? `${hits.length} shown` : `top ${hits.length}`}>
            {query ? `Ranked for you: ${query}` : "Recommended for you"}
          </Heading>

          {hits.length === 0 ? (
            <p className="text-sm leading-relaxed text-[#8A8F94]">
              Nothing in the catalog matches &ldquo;{query}&rdquo;. The corpus is the dense core of
              Amazon Electronics &mdash; {catalogSize} products that enough of the same reviewers
              wrote about &mdash; so it covers computer parts, audio and cameras, and little else.
            </p>
          ) : (
            <ul className="space-y-5">
              {hits.map((hit) => (
                <li key={hit.asin} className="border border-[#232427] bg-[#0E0F11]">
                  <div className="flex gap-5 p-5">
                    <span className="font-mono text-xs text-[#4A4D50]">
                      {String(hit.rank).padStart(2, "0")}
                    </span>
                    {hit.image && (
                      /* eslint-disable-next-line @next/next/no-img-element */
                      <img
                        src={hit.image}
                        alt=""
                        className="h-20 w-20 shrink-0 border border-[#232427] bg-white object-contain p-1"
                      />
                    )}
                    <div className="min-w-0 space-y-3">
                      <h3 className="text-[15px] leading-snug">{hit.title}</h3>
                      <p className="font-mono text-xs text-[#6B6F72]">
                        {[
                          hit.store,
                          hit.price && hit.price !== "None" ? `$${hit.price}` : null,
                          hit.rating ? `${hit.rating.toFixed(1)}★ (${hit.ratingCount})` : null,
                        ]
                          .filter(Boolean)
                          .join("  ·  ")}
                      </p>

                      {hit.explanation && (
                        <p className="border-l border-[#34373B] pl-4 text-sm leading-relaxed text-[#C9CBCD]">
                          {hit.explanation}
                        </p>
                      )}

                      <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs">
                        {hit.aspects.slice(0, 6).map((aspect) => (
                          <span key={aspect.aspect} className="text-[#6B6F72] capitalize">
                            {label(aspect.aspect)}{" "}
                            <span className={tone(aspect.sentiment)}>{signed(aspect.sentiment)}</span>
                          </span>
                        ))}
                      </div>

                      {Object.keys(hit.specs).length > 0 && (
                        <details>
                          <summary className="cursor-pointer list-none font-mono text-xs text-[#4A4D50] hover:text-[#8A8F94]">
                            Specifications
                          </summary>
                          <dl className="mt-3 grid gap-x-6 text-xs sm:grid-cols-2">
                            {Object.entries(hit.specs).map(([key, value]) => (
                              <div
                                key={key}
                                className="flex justify-between gap-4 border-b border-[#1B1C1F] py-1"
                              >
                                <dt className="text-[#6B6F72]">{key}</dt>
                                <dd className="text-right text-[#C9CBCD]">{value}</dd>
                              </div>
                            ))}
                          </dl>
                        </details>
                      )}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-14">
            <Heading note={`${reviews.length} total`}>Your reviews</Heading>
            <ul className="space-y-6">
              {reviews.map((review, i) => (
                <li key={`${review.parent_asin}-${i}`} className="space-y-2">
                  <div className="flex items-baseline justify-between gap-4">
                    <h3 className="text-sm">{review.title}</h3>
                    <span className="font-mono text-xs text-[#6B6F72]">{review.rating}&#9733;</span>
                  </div>
                  <p className="text-sm leading-relaxed text-[#8A8F94]">{review.text}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>
    </div>
  );
}
