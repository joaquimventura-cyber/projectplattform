from django import forms

from .models import Metodologia, PapelProjeto, TermoAbertura

MOEDA = {"max_length": 3, "min_length": 3}


class CampoData(forms.DateField):
    widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")

    def __init__(self, **kw):
        kw.setdefault("required", False)
        kw.setdefault("error_messages", {"invalid": "Data inválida"})
        super().__init__(input_formats=["%Y-%m-%d", "%d/%m/%Y"], **kw)


class FormNovoProjeto(forms.Form):
    nome = forms.CharField(label="Nome do projecto", max_length=200,
                           error_messages={"required": "Indique o nome do projecto"})
    metodologia = forms.ChoiceField(label="Metodologia", choices=Metodologia.choices, initial=Metodologia.PREDITIVA)
    moeda_projeto = forms.CharField(label="Moeda do projecto", initial="EUR", **MOEDA)
    moeda_reporte = forms.CharField(label="Moeda de reporte", initial="USD", **MOEDA)
    inicio_referencia = CampoData(label="Início de referência")

    def _moeda(self, campo):
        v = self.cleaned_data[campo].strip().upper()
        if not v.isalpha():
            raise forms.ValidationError("Use o código ISO de 3 letras")
        return v

    def clean_moeda_projeto(self):
        return self._moeda("moeda_projeto")

    def clean_moeda_reporte(self):
        return self._moeda("moeda_reporte")


class FormTap(forms.ModelForm):
    nome = forms.CharField(label="Nome do projecto", max_length=200,
                           error_messages={"required": "Indique o nome do projecto"})
    inicio_referencia = CampoData(label="Início de referência")
    data_entrega_comprometida = CampoData(label="Data de entrega comprometida")
    horizonte_meses = forms.IntegerField(label="Horizonte (meses)", required=False, min_value=1, max_value=240)

    class Meta:
        model = TermoAbertura
        fields = [
            "elaborado_por", "organizacao_contexto", "problema", "objetivo", "beneficio", "escopo_incluido",
            "exclusoes", "stakeholders", "patrocinador", "gerente", "premissas", "restricoes", "criterios_sucesso",
            "horizonte_meses", "inicio_referencia", "data_entrega_comprometida",
        ]
        labels = {
            "elaborado_por": "Elaborado por", "organizacao_contexto": "Organização / contexto",
            "problema": "Problema ou oportunidade", "objetivo": "Objetivo", "beneficio": "Benefício esperado",
            "escopo_incluido": "Escopo incluído", "exclusoes": "Exclusões", "stakeholders": "Stakeholders",
            "patrocinador": "Patrocinador", "gerente": "Gerente do projecto", "premissas": "Premissas",
            "restricoes": "Restrições", "criterios_sucesso": "Critérios de sucesso",
        }
        widgets = {f: forms.Textarea(attrs={"rows": 3}) for f in [
            "organizacao_contexto", "problema", "objetivo", "beneficio", "escopo_incluido", "exclusoes",
            "stakeholders", "premissas", "restricoes", "criterios_sucesso"]}

    field_order = ["nome"]


class FormMembro(forms.Form):
    utilizador = forms.ChoiceField(label="Pessoa", error_messages={"required": "Escolha uma pessoa"})
    papel = forms.ChoiceField(label="Papel", choices=PapelProjeto.choices, initial=PapelProjeto.EQUIPA)
    recebe_alertas = forms.BooleanField(label="Recebe alertas por e-mail", required=False)

    def __init__(self, *a, pessoas=(), **kw):
        super().__init__(*a, **kw)
        self.fields["utilizador"].choices = [("", "—")] + [(str(p.id), p.nome) for p in pessoas]
