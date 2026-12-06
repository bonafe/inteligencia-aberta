from allauth.account.forms import RequestLoginCodeForm
from allauth.account.models import EmailAddress
from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User

_INPUT_ATTRS = {"style": "width:100%;padding:.6rem .75rem;border:1px solid #d1d5db;border-radius:6px;font-size:.95rem;"}


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True, label="E-mail")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update(_INPUT_ATTRS)


class PedidoDeCodigoForm(RequestLoginCodeForm):
    """Código de entrada só para e-mail **verificado** (ADR 028).

    O allauth também manda o código a endereço não verificado. Com cadastro aberto isso permite
    "sequestrar antes": alguém cadastra o e-mail de outra pessoa, e quando ela pede um código entra na
    conta de quem cadastrou. Aqui um endereço não verificado é tratado como desconhecido (a resposta
    é a mesma, sem revelar se o e-mail existe).
    """

    def clean_email(self):
        email = super().clean_email()
        usuario = getattr(self, "_user", None)
        if usuario is not None and not EmailAddress.objects.filter(
            user=usuario, email__iexact=email, verified=True
        ).exists():
            self._user = None
        return email
