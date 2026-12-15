import { type NextRequest, NextResponse } from "next/server";
import { NOME_COOKIE } from "@/lib/auth/constantes";

const PUBLICAS = ["/entrar", "/registar"];

/**
 * Verificação optimista: só olha para a existência do cookie.
 * A verificação real (sessão válida, papel no projecto) é feita no servidor, em lib/auth/dal.
 */
export function proxy(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const temSessao = req.cookies.has(NOME_COOKIE);
  const publica = PUBLICAS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  if (!temSessao && !publica) return NextResponse.redirect(new URL("/entrar", req.nextUrl));
  if (temSessao && publica) return NextResponse.redirect(new URL("/projetos", req.nextUrl));
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|ico)$).*)"],
};
