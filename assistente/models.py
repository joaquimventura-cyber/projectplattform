import uuid

from django.db import models


class Conversa(models.Model):
    """Conversa de uma pessoa com o assistente. Só o próprio a vê."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    utilizador = models.ForeignKey("contas.Utilizador", on_delete=models.CASCADE, related_name="conversas")
    titulo = models.CharField(max_length=80)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "conversa"
        ordering = ["-atualizado_em"]


class PapelMensagem(models.TextChoices):
    PESSOA = "user", "Pessoa"
    ASSISTENTE = "assistant", "Assistente"


class Mensagem(models.Model):
    id = models.BigAutoField(primary_key=True)
    conversa = models.ForeignKey(Conversa, on_delete=models.CASCADE, related_name="mensagens")
    papel = models.CharField(max_length=10, choices=PapelMensagem.choices)
    texto = models.TextField()
    fontes = models.JSONField(default=list)  # [{"titulo": ..., "url": ...}], pela ordem dos números no texto
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "conversa_mensagem"
        ordering = ["id"]
