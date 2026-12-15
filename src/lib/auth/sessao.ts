import "server-only";
import { getIronSession, type SessionOptions } from "iron-session";
import { io } from "next/cache";
import { cookies } from "next/headers";
import { NOME_COOKIE } from "./constantes";

export type DadosSessao = { utilizadorId?: string };

function opcoes(): SessionOptions {
  const password = process.env.SESSION_SECRET;
  if (!password || password.length < 32)
    throw new Error("SESSION_SECRET tem de estar definida com pelo menos 32 caracteres");
  return {
    cookieName: NOME_COOKIE,
    password,
    ttl: 60 * 60 * 24 * 7,
    cookieOptions: { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", path: "/" },
  };
}

export async function obterSessao() {
  const jar = await cookies();
  // A validação do selo usa a hora actual; não pode entrar no prerender.
  await io();
  return getIronSession<DadosSessao>(jar, opcoes());
}
