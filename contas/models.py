import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models


class PapelOrg(models.TextChoices):
    ADMIN = "ADMIN", "Administrador"
    PMO = "PMO", "PMO"
    MEMBRO = "MEMBRO", "Membro"


class Organizacao(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome = models.CharField(max_length=200)
    moeda_padrao = models.CharField(max_length=3, default="USD")
    calendario_padrao = models.ForeignKey(
        "Calendario", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "organizacao"

    def __str__(self) -> str:
        return self.nome


class Calendario(models.Model):
    """Dias úteis (0 = domingo … 6 = sábado) e feriados usados no cálculo do cronograma."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizacao = models.ForeignKey(Organizacao, on_delete=models.CASCADE, related_name="calendarios")
    nome = models.CharField(max_length=100)
    dias_uteis = models.JSONField(default=list)

    class Meta:
        db_table = "calendario"

    def save(self, *args, **kwargs):
        if not self.dias_uteis:
            self.dias_uteis = [1, 2, 3, 4, 5]
        super().save(*args, **kwargs)


class Feriado(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    calendario = models.ForeignKey(Calendario, on_delete=models.CASCADE, related_name="feriados")
    data = models.DateField()
    descricao = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "feriado"
        constraints = [models.UniqueConstraint(fields=["calendario", "data"], name="feriado_unico")]


class GestorUtilizadores(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **campos):
        if not email:
            raise ValueError("O e-mail é obrigatório")
        u = self.model(email=self.normalize_email(email).lower(), **campos)
        u.set_password(password)
        u.save(using=self._db)
        return u


class Utilizador(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizacao = models.ForeignKey(Organizacao, on_delete=models.PROTECT, related_name="utilizadores")
    nome = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    papel_org = models.CharField(max_length=10, choices=PapelOrg.choices, default=PapelOrg.MEMBRO)
    is_active = models.BooleanField("activo", default=True, db_column="ativo")
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    objects = GestorUtilizadores()

    class Meta:
        db_table = "utilizador"

    def __str__(self) -> str:
        return self.nome


class Convite(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizacao = models.ForeignKey(Organizacao, on_delete=models.CASCADE, related_name="convites")
    email = models.EmailField()
    papel_org = models.CharField(max_length=10, choices=PapelOrg.choices, default=PapelOrg.MEMBRO)
    token_hash = models.CharField(max_length=64, unique=True)
    expira_em = models.DateTimeField()
    aceite_em = models.DateTimeField(null=True, blank=True)
    revogado_em = models.DateTimeField(null=True, blank=True)
    criado_por = models.ForeignKey(Utilizador, on_delete=models.PROTECT, related_name="convites_feitos")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "convite"
        ordering = ["-criado_em"]

    def estado(self, agora) -> str:
        if self.aceite_em:
            return "aceite"
        if self.revogado_em:
            return "revogado"
        if self.expira_em <= agora:
            return "expirado"
        return "pendente"
