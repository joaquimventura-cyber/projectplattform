import uuid

from django.db import models


class TipoAtividade(models.TextChoices):
    RESUMO = "RESUMO", "Resumo"
    ATIVIDADE = "ATIVIDADE", "Atividade"
    MARCO = "MARCO", "Marco"


class TipoColuna(models.TextChoices):
    TEXTO = "TEXTO", "Texto"
    NUMERO = "NUMERO", "Número"
    DATA = "DATA", "Data"
    LISTA = "LISTA", "Lista de opções"


class Atividade(models.Model):
    """Linha do cronograma. Os campos calc_* são gravados pelo motor de cálculo ao guardar."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey("projetos.Projeto", on_delete=models.CASCADE, related_name="atividades")
    id_exibicao = models.PositiveIntegerField()
    edt = models.CharField(max_length=50)
    nome = models.CharField(max_length=300)
    pai = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="filhas")
    ordem = models.PositiveIntegerField(default=0)
    duracao_dias = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    inicio_minimo = models.DateField(null=True, blank=True)
    termino_informado = models.DateField(null=True, blank=True)
    marco = models.BooleanField(default=False)
    pct_concluido = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    custo_informado = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    recursos = models.CharField(max_length=300, blank=True)
    extras = models.JSONField(default=dict, blank=True)  # valores das colunas personalizadas, por id da coluna
    calc_inicio = models.DateField(null=True, blank=True)
    calc_termino = models.DateField(null=True, blank=True)
    calc_duracao = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    calc_custo = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    calc_tipo = models.CharField(max_length=10, choices=TipoAtividade.choices, null=True, blank=True)  # noqa: DJ001 - nulo = por calcular
    calc_folga = models.IntegerField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "atividade"
        ordering = ["ordem"]
        constraints = [
            models.UniqueConstraint(fields=["projeto", "id_exibicao"], name="atividade_id_unico"),
            models.UniqueConstraint(fields=["projeto", "edt"], name="atividade_edt_unico"),
        ]


class Dependencia(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    predecessora = models.ForeignKey(Atividade, on_delete=models.CASCADE, related_name="sucessoras")
    sucessora = models.ForeignKey(Atividade, on_delete=models.CASCADE, related_name="predecessoras")
    tipo = models.CharField(
        max_length=2,
        choices=[("TI", "Término-início"), ("II", "Início-início"), ("TT", "Término-término"), ("IT", "Início-término")],
        default="TI",
    )
    defasagem_dias = models.IntegerField(default=0)

    class Meta:
        db_table = "dependencia"
        constraints = [models.UniqueConstraint(fields=["predecessora", "sucessora"], name="dependencia_unica")]


class ColunaCronograma(models.Model):
    """Coluna personalizada do cronograma de um projecto."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey("projetos.Projeto", on_delete=models.CASCADE, related_name="colunas")
    nome = models.CharField(max_length=60)
    tipo = models.CharField(max_length=6, choices=TipoColuna.choices, default=TipoColuna.TEXTO)
    opcoes = models.JSONField(default=list, blank=True)
    ordem = models.PositiveIntegerField(default=0)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "coluna_cronograma"
        ordering = ["ordem"]


class DicionarioEap(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    atividade = models.OneToOneField(Atividade, on_delete=models.CASCADE, related_name="dicionario")
    descricao = models.TextField(blank=True)
    entregavel = models.TextField(blank=True)
    criterio_aceitacao = models.TextField(blank=True)
    responsavel = models.CharField(max_length=200, blank=True)
    dependencias = models.TextField(blank=True)
    premissas_restricoes = models.TextField(blank=True)
    evidencia = models.TextField(blank=True)
    estado = models.CharField(max_length=50, blank=True)

    class Meta:
        db_table = "dicionario_eap"


class LinhaCusto(models.Model):
    """Linha do orçamento (aba 03 Custos), ligada ao cronograma pelo código EDT, como no Excel."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey("projetos.Projeto", on_delete=models.CASCADE, related_name="linhas_custo")
    ordem = models.PositiveIntegerField(default=0)
    edt = models.CharField(max_length=50, blank=True)
    atividade = models.ForeignKey(Atividade, null=True, blank=True, on_delete=models.SET_NULL)
    categoria = models.CharField(max_length=100, blank=True)
    tecnica = models.CharField(max_length=100, blank=True)
    custo_base = models.DecimalField(max_digits=19, decimal_places=4)
    reserva_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    premissa = models.TextField(blank=True)
    risco = models.TextField(blank=True)

    class Meta:
        db_table = "linha_custo"
        ordering = ["ordem"]


class LinhaBase(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    projeto = models.ForeignKey("projetos.Projeto", on_delete=models.CASCADE, related_name="linhas_base")
    versao = models.PositiveIntegerField()
    motivo = models.TextField(blank=True)
    aprovado_por = models.CharField(max_length=200, blank=True)
    aprovado_em = models.DateTimeField(null=True, blank=True)
    ativa = models.BooleanField(default=False)
    criado_por = models.ForeignKey("contas.Utilizador", null=True, blank=True, on_delete=models.SET_NULL)
    data_inicio = models.DateField(null=True, blank=True)
    data_termino = models.DateField(null=True, blank=True)
    custo_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "linha_base"
        ordering = ["-versao"]
        constraints = [models.UniqueConstraint(fields=["projeto", "versao"], name="linha_base_versao_unica")]


class LinhaBaseItem(models.Model):
    """Fotografia de uma tarefa no momento da linha de base. Guarda o EDT e o nome para não depender do cronograma."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    linha_base = models.ForeignKey(LinhaBase, on_delete=models.CASCADE, related_name="itens")
    atividade = models.ForeignKey(Atividade, null=True, blank=True, on_delete=models.SET_NULL)
    edt = models.CharField(max_length=50, default="")
    nome = models.CharField(max_length=300, default="")
    tipo = models.CharField(max_length=10, choices=TipoAtividade.choices, default=TipoAtividade.ATIVIDADE)
    duracao = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    inicio = models.DateField(null=True, blank=True)
    termino = models.DateField(null=True, blank=True)
    custo = models.DecimalField(max_digits=19, decimal_places=4, null=True, blank=True)
    peso_fisico = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        db_table = "linha_base_item"
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["linha_base", "edt"], name="item_linha_base_unico")]


class DistribuicaoMensal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    linha_base = models.ForeignKey(LinhaBase, on_delete=models.CASCADE, related_name="distribuicao")
    atividade = models.ForeignKey(Atividade, null=True, blank=True, on_delete=models.SET_NULL)
    edt = models.CharField(max_length=50, default="")
    mes = models.DateField()
    fisico_pct = models.DecimalField(max_digits=9, decimal_places=6)
    financeiro = models.DecimalField(max_digits=19, decimal_places=4)

    class Meta:
        db_table = "distribuicao_mensal"
        constraints = [
            models.UniqueConstraint(fields=["linha_base", "edt", "mes"], name="distribuicao_unica"),
        ]
