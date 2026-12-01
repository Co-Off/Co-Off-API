from rest_framework.serializers import ModelSerializer

from core.models import Ingrediente

from .validacoes import TextoUnicoMixin


class IngredienteSerializer(TextoUnicoMixin, ModelSerializer):
    class Meta:
        model = Ingrediente
        fields = "__all__"

    def validate_descricao(self, valor):
        return self._validar_texto_unico(valor)
