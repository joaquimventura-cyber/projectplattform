import { type NextRequest, NextResponse } from "next/server";
import { NOME_COOKIE } from "@/lib/auth/constantes";

/** Só para quem não tem sessão: com sessão, vai para /projetos. */
const PUBLICAS = ["/entrar", "/registar"];
/** Abertas a todos (o convite pode ser aberto por alguém com outra sessão no browser). */
const ABERTAS = ["/convite", "/sessao-expirada"];

/**
 * Verificação optimista: só olha para a existência do cookie.
 * A verificação real (sessão válida, papel no projecto) é feita no servidor, em lib/auth/dal.
 */
export function proxy(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const temSessao = req.cookies.has(NOME_COOKIE);
  const corresponde = (p: string) => pathname === p || pathname.startsWith(`${p}/`);
  if (ABERTAS.some(corresponde)) return NextResponse.next();
  const publica = PUBLICAS.some(corresponde);
  if (!temSessao && !publica) return NextResponse.redirect(new URL("/entrar", req.nextUrl));
  if (temSessao && publica) return NextResponse.redirect(new URL("/projetos", req.nextUrl));
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|ico)$).*)"],
};
