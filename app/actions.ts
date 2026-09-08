"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { PASSWORD, userByHandle } from "./lib/data";

export async function signIn(_: string | null, form: FormData) {
  const user = userByHandle(String(form.get("email") ?? ""));
  if (!user || form.get("password") !== PASSWORD) {
    return "That e-mail and password do not match a reviewer in the corpus.";
  }
  (await cookies()).set("ace_user", user.id, { httpOnly: true, sameSite: "lax", path: "/" });
  redirect("/");
}

export async function signOut() {
  (await cookies()).delete("ace_user");
  redirect("/login");
}
