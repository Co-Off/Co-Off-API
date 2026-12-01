from rest_framework.serializers import ModelSerializer

from core.models import Categoria

from .validacoes import TextoUnicoMixin


class CategoriaSerializer(TextoUnicoMixin, ModelSerializer):
    class Meta:
        model = Categoria
        fields = "__all__"

    def validate_descricao(self, valor):
        return self._validar_texto_unico(valor)
