"use client";

import { useActionState } from "react";

import { signIn } from "../actions";

const DEMO_EMAIL = "reviewer392@ace.demo";
const DEMO_PASSWORD = "ace-demo";

const Field = ({
  id,
  label,
  type,
  defaultValue,
}: {
  id: string;
  label: string;
  type: string;
  defaultValue: string;
}) => (
  <div className="space-y-2">
    <label htmlFor={id} className="block font-mono text-xs tracking-widest text-[#6B6F72]">
      {label}
    </label>
    <input
      id={id}
      name={id}
      type={type}
      defaultValue={defaultValue}
      autoComplete={type === "password" ? "current-password" : "email"}
      className="h-12 w-full border border-[#34373B] bg-[#131417] px-4 text-[15px]
                 text-[#EDEDED] outline-none transition-colors
                 focus-visible:border-[#8A8F94] focus-visible:bg-[#17181C]"
    />
  </div>
);

export default function SignInForm() {
  const [error, submit, pending] = useActionState(signIn, null);

  return (
    <form action={submit} className="w-full max-w-sm space-y-7">
      <Field id="email" label="E-Mail" type="email" defaultValue={DEMO_EMAIL} />
      <Field id="password" label="Password" type="password" defaultValue={DEMO_PASSWORD} />

      {error && <p className="font-mono text-xs leading-relaxed text-[#D98B7A]">{error}</p>}

      <div className="flex justify-end pt-2">
        <button
          type="submit"
          disabled={pending}
          className="h-11 border border-[#34373B] px-9 text-sm transition-colors
                     hover:border-[#8A8F94] hover:bg-[#17181C] focus-visible:outline-2
                     focus-visible:outline-offset-2 focus-visible:outline-[#8A8F94]
                     disabled:text-[#6B6F72]"
        >
          {pending ? "Signing in" : "Sign in"}
        </button>
      </div>
    </form>
  );
}
