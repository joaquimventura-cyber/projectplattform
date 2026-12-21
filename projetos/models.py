import uuid

from django.conf import settings
from django.db import models


class Metodologia(models.TextChoices):
    PREDITIVA = "PREDITIVA", "Preditiva (cascata)"
    SCRUM = "SCRUM", "Scrum"
    KANBAN = "KANBAN", "Kanban"
    HIBRIDA = "HIBRIDA", "Híbrida"


class EstadoProjeto(models.TextChoices):
    RASCUNHO = "RASCUNHO", "Rascunho"
    ATIVO = "ATIVO", "Activo"
    ENCERRADO = "ENCERRADO", "Encerrado"
    ARQUIVADO = "ARQUIVADO", "Arquivado"


class PapelProjeto(models.TextChoices):
    GERENTE = "GERENTE", "Gerente"
    PATROCINADOR = "PATROCINADOR", "Patrocinador"
    PMO = "PMO", "PMO"
    EQUIPA = "EQUIPA", "Equipa"
    PRODUCT_OWNER = "PRODUCT_OWNER", "Product owner"
    COMITE = "COMITE", "Comité diretivo"


class Moeda(models.Model):
    codigo_iso = models.CharField(max_length=3, primary_key=True)
    nome = models.CharField(max_length=100)

    class Meta:
        db_table = "moeda"
        ordering = ["codigo_iso"]


class TaxaCambio(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    moeda = models.ForeignKey(Moeda, on_delete=models.CASCADE, related_name="taxas", db_column="moeda")
    unidades_por_usd = models.DecimalField(max_digits=19, decimal_places=6)
    data_ref = models.DateField()
    fonte = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "taxa_cambio"
        constraints = [models.UniqueConstraint(fields=["moeda", "data_ref"], name="taxa_unica_por_dia")]


class Projeto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizacao = models.ForeignKey("contas.Organizacao", on_delete=models.PROTECT, related_name="projetos")
    nome = models.CharField(max_length=200)
    metodologia = models.CharField(max_length=10, choices=Metodologia.choices, default=Metodologia.PREDITIVA)
    moeda_projeto = models.CharField(max_length=3, default="BRL")
    moeda_reporte = models.CharField(max_length=3, default="USD")
    calendario = models.ForeignKey("contas.Calendario", null=True, blank=True, on_delete=models.SET_NULL)
    estado = models.CharField(max_length=10, choices=EstadoProjeto.choices, default=EstadoProjeto.RASCUNHO)
    data_referencia = models.DateField(null=True, blank=True)
    metodo_ev = models.CharField(
        max_length=12, choices=[("AVANCO", "Por avanço validado (%)"), ("EV_INFORMADO", "EV informado")],
        default="AVANCO",
    )
    alertas_emails_extra = models.TextField(blank=True)  # destinatários de fora da plataforma, separados por ;
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "projeto"
        indexes = [models.Index(fields=["organizacao"])]

    def __str__(self) -> str:
        return self.nome


class TermoAbertura(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.OneToOneField(Projeto, on_delete=models.CASCADE, related_name="termo_abertura")
    elaborado_por = models.CharField(max_length=200, blank=True)
    organizacao_contexto = models.TextField(blank=True)
    problema = models.TextField(blank=True)
    objetivo = models.TextField(blank=True)
    beneficio = models.TextField(blank=True)
    escopo_incluido = models.TextField(blank=True)
    exclusoes = models.TextField(blank=True)
    stakeholders = models.TextField(blank=True)
    patrocinador = models.CharField(max_length=200, blank=True)
    gerente = models.CharField(max_length=200, blank=True)
    premissas = models.TextField(blank=True)
    restricoes = models.TextField(blank=True)
    criterios_sucesso = models.TextField(blank=True)
    horizonte_meses = models.PositiveIntegerField(null=True, blank=True)
    inicio_referencia = models.DateField(null=True, blank=True)
    data_entrega_comprometida = models.DateField(null=True, blank=True)
    aprovado_por = models.CharField(max_length=200, blank=True)
    aprovado_em = models.DateTimeField(null=True, blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "termo_abertura"


class MembroProjeto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="membros")
    utilizador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membros")
    papel = models.CharField(max_length=15, choices=PapelProjeto.choices)
    recebe_alertas = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "membro_projeto"
        constraints = [
            models.UniqueConstraint(fields=["projeto", "utilizador", "papel"], name="membro_papel_unico"),
        ]


class Indicador(models.Model):
    """Catálogo de indicadores do Painel de Controle do template."""

    codigo = models.CharField(max_length=30, primary_key=True)
    nome = models.CharField(max_length=200)
    metodologias = models.CharField(max_length=4)  # letras P, S, K, H
    sentido = models.CharField(
        max_length=12, choices=[("MAIOR_MELHOR", "Maior é melhor"), ("MENOR_MELHOR", "Menor é melhor")]
    )
    meta_padrao = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    limite_padrao = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    alerta_padrao = models.BooleanField(default=False)
    descricao = models.TextField(blank=True)

    class Meta:
        db_table = "indicador"


class MetaIndicador(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="metas")
    indicador = models.ForeignKey(Indicador, on_delete=models.PROTECT, db_column="indicador_codigo")
    meta = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    limite_critico = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    alerta_email = models.BooleanField(default=False)

    class Meta:
        db_table = "meta_indicador"
        constraints = [models.UniqueConstraint(fields=["projeto", "indicador"], name="meta_unica")]


class MedicaoEvm(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="medicoes_evm")
    periodo = models.PositiveIntegerField()
    metodo = models.CharField(
        max_length=12, choices=[("AVANCO", "Avanço validado"), ("EV_INFORMADO", "EV informado")], default="AVANCO"
    )
    ac_acumulado = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    ev_informado = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    avanco_validado_pct = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    acao_manual = models.TextField(blank=True)
    data_medicao = models.DateField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "medicao_evm"
        constraints = [models.UniqueConstraint(fields=["projeto", "periodo"], name="medicao_unica")]


class AlertaEnviado(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="alertas")
    indicador = models.ForeignKey(Indicador, on_delete=models.PROTECT, db_column="indicador_codigo")
    data = models.DateField()
    valor = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    situacao = models.CharField(max_length=20)
    destinatarios = models.TextField()

    class Meta:
        db_table = "alerta_enviado"
        constraints = [models.UniqueConstraint(fields=["projeto", "indicador", "data"], name="alerta_unico")]


class Importacao(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey(Projeto, null=True, on_delete=models.SET_NULL, related_name="importacoes")
    ficheiro = models.CharField(max_length=255)
    estado = models.CharField(max_length=20)
    erros = models.JSONField(null=True, blank=True)
    importado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "importacao"
