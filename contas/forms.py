from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import PapelOrg, Utilizador


class FormEntrar(forms.Form):
    email = forms.EmailField(label="E-mail", error_messages={"required": "Indique o e-mail", "invalid": "E-mail inválido"})
    senha = forms.CharField(label="Palavra-passe", widget=forms.PasswordInput,
                            error_messages={"required": "Indique a palavra-passe"})

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class FormSenhaNova(forms.Form):
    nome = forms.CharField(label="O seu nome", max_length=200, error_messages={"required": "Indique o seu nome"})
    senha = forms.CharField(label="Palavra-passe", widget=forms.PasswordInput, max_length=200,
                            help_text="Pelo menos 10 caracteres.", error_messages={"required": "Indique a palavra-passe"})

    def clean_senha(self):
        senha = self.cleaned_data["senha"]
        if len(senha) < 10:
            raise forms.ValidationError("Use pelo menos 10 caracteres")
        validate_password(senha)
        return senha


class FormRegistar(FormSenhaNova):
    organizacao = forms.CharField(label="Organização", max_length=200,
                                  error_messages={"required": "Indique o nome da organização"})
    email = forms.EmailField(label="E-mail", error_messages={"required": "Indique o e-mail", "invalid": "E-mail inválido"})

    field_order = ["organizacao", "nome", "email", "senha"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Utilizador.objects.filter(email=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail.")
        return email


class FormConvite(forms.Form):
    email = forms.EmailField(label="E-mail", error_messages={"required": "Indique o e-mail", "invalid": "E-mail inválido"})
    papel_org = forms.ChoiceField(label="Papel", choices=PapelOrg.choices, initial=PapelOrg.MEMBRO)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()
