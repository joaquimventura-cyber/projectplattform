"""Pede a chave do serviço de IA, confirma que funciona e guarda-a no ficheiro .env deste computador."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


def guardar_no_env(caminho: Path, chave: str, valor: str) -> None:
    linhas = caminho.read_text(encoding="utf-8").splitlines() if caminho.exists() else []
    linhas = [linha for linha in linhas if linha.split("=", 1)[0].strip() != chave]
    caminho.write_text("\n".join([*linhas, f"{chave}={valor}"]) + "\n", encoding="utf-8")


class Command(BaseCommand):
    help = "Liga o assistente: pede a chave da API do Claude, testa-a e guarda-a no .env."

    def handle(self, *args, **opcoes):
        import anthropic

        self.stdout.write("Crie uma chave em https://platform.claude.com (Settings > API keys).")
        chave = input("Cole aqui a chave e carregue em Enter: ").strip()
        if not chave.startswith("sk-ant-") or any(c.isspace() for c in chave):
            raise CommandError("Isto não parece uma chave: deve começar por sk-ant-. Nada foi alterado.")
        try:
            # Consulta gratuita: confirma a chave e o acesso ao modelo sem gastar saldo.
            anthropic.Anthropic(api_key=chave).models.retrieve(settings.IA_MODELO)
        except anthropic.AuthenticationError as e:
            raise CommandError("O serviço não aceitou esta chave. Nada foi alterado.") from e
        except anthropic.APIStatusError as e:
            raise CommandError(f"O serviço respondeu com erro {e.status_code}. Nada foi alterado.") from e
        except anthropic.APIConnectionError as e:
            raise CommandError("Sem ligação ao serviço. Verifique a internet. Nada foi alterado.") from e
        guardar_no_env(settings.BASE_DIR / ".env", "ANTHROPIC_API_KEY", chave)
        self.stdout.write("Chave guardada. Feche a plataforma e abra-a outra vez com iniciar.bat.")
