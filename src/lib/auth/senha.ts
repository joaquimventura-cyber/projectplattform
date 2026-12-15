import { randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";

const scryptAsync = promisify(scrypt) as (s: string, salt: Buffer, len: number, o: object) => Promise<Buffer>;
const PARAMS = { N: 16384, r: 8, p: 1 };
const LEN = 64;

/** Formato guardado: scrypt$N$r$p$salt(base64)$hash(base64). */
export async function gerarHash(senha: string): Promise<string> {
  const salt = randomBytes(16);
  const hash = await scryptAsync(senha.normalize("NFKC"), salt, LEN, PARAMS);
  return ["scrypt", PARAMS.N, PARAMS.r, PARAMS.p, salt.toString("base64"), hash.toString("base64")].join("$");
}

export async function verificarSenha(senha: string, guardado: string | null | undefined): Promise<boolean> {
  if (!guardado) return false;
  const [alg, N, r, p, salt, hash] = guardado.split("$");
  if (alg !== "scrypt" || !salt || !hash) return false;
  const esperado = Buffer.from(hash, "base64");
  const obtido = await scryptAsync(senha.normalize("NFKC"), Buffer.from(salt, "base64"), esperado.length, {
    N: Number(N), r: Number(r), p: Number(p),
  });
  return obtido.length === esperado.length && timingSafeEqual(obtido, esperado);
}
