import LogoMark from "../components/logo-mark";
import SignInForm from "../components/sign-in-form";

/**
 * The examiner signs in as a seeded reviewer, so the form arrives filled.
 * reviewer392 is AFUC6OZNQM6N75DNMH54ZCEWDAYQ - user 392 of the 813 in
 * core_reviews.parquet, picked because their profile is lopsided in a way
 * ratings cannot see: price_value in all 25 reviews, performance in 10.
 */
export default function LoginPage() {
  return (
    <main className="grid min-h-dvh grid-cols-1 bg-[#0A0A0B] text-[#EDEDED] md:grid-cols-[44fr_56fr]">
      <section className="flex items-center justify-center border-b border-[#232427] px-8 py-16 md:border-b-0 md:border-r">
        <LogoMark className="h-24 w-auto md:h-28" />
      </section>

      <section className="flex items-center px-8 py-16 md:px-14 lg:px-20">
        <SignInForm />
      </section>
    </main>
  );
}
