import { NextResponse } from "next/server";
import { NOME_COOKIE } from "@/lib/auth/constantes";

/** Apaga um cookie de sessão inválido (expirado, conta desactivada) e volta a /entrar. */
export function GET(req: Request) {
  const res = NextResponse.redirect(new URL("/entrar", req.url));
  res.cookies.delete(NOME_COOKIE);
  return res;
}
