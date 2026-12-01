from decimal import Decimal

from rest_framework.serializers import (
    DecimalField,
    IntegerField,
    ModelSerializer,
    PrimaryKeyRelatedField,
    SlugRelatedField,
)

from core.models import Categoria, Ingrediente, Produto
from uploader.models import Image
from uploader.serializers import ImageSerializer

from .validacoes import TextoUnicoMixin


class ProdutoSerializer(TextoUnicoMixin, ModelSerializer):
    campo_unico = "nome"
    rotulo_unico = "nome"
    artigo_unico = "O"
    tamanho_minimo = 3

    preco = DecimalField(
        max_digits=7,
        decimal_places=2,
        min_value=Decimal("0.01"),
        error_messages={"min_value": "O preço deve ser maior que zero."},
    )
    quantidade = IntegerField(
        required=False,
        min_value=0,
        error_messages={"min_value": "A quantidade em estoque não pode ser negativa."},
    )
    categorias = PrimaryKeyRelatedField(
        many=True,
        required=False,
        queryset=Categoria.objects.all(),
        error_messages={"does_not_exist": "A categoria com id {pk_value} não existe."},
    )
    ingredientes = PrimaryKeyRelatedField(
        many=True,
        required=False,
        queryset=Ingrediente.objects.all(),
        error_messages={"does_not_exist": "O ingrediente com id {pk_value} não existe."},
    )
    imagem_attachment_key = SlugRelatedField(
        source="imagem",
        queryset=Image.objects.all(),
        slug_field="attachment_key",
        required=False,
        allow_null=True,
        write_only=True,
    )
    imagem = ImageSerializer(required=False, read_only=True)

    class Meta:
        model = Produto
        fields = "__all__"

    def validate_nome(self, valor):
        return self._validar_texto_unico(valor)
