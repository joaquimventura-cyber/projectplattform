"""Envio diário dos alertas críticos do Painel de Controle.

Agendar uma vez por dia (cron, systemd timer ou o agendador do alojamento):
    python manage.py enviar_alertas
"""

from django.core.management.base import BaseCommand

from cronograma.painel import enviar_alertas
from projetos.models import Projeto


class Command(BaseCommand):
    help = "Envia por e-mail os alertas críticos de todos os projectos activos (uma vez por indicador e por dia)."

    def add_arguments(self, parser):
        parser.add_argument("--projeto", help="Só este projecto (id).")

    def handle(self, *args, **opcoes):
        projetos = Projeto.objects.exclude(estado__in=["ENCERRADO", "ARQUIVADO"])
        if opcoes.get("projeto"):
            projetos = projetos.filter(id=opcoes["projeto"])
        total = 0
        for p in projetos:
            r = enviar_alertas(p)
            total += r.alertas if r.enviado else 0
            if r.alertas:
                self.stdout.write(f"{p.nome}: {r.texto}")
        self.stdout.write(self.style.SUCCESS(f"Concluído: {total} alerta(s) enviados."))
