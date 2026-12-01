from django.db import transaction
from rest_framework.serializers import (
    CharField,
    CurrentUserDefault,
    DecimalField,
    HiddenField,
    IntegerField,
    ModelSerializer,
)

from core.models import Compra, ItensCompra


class ItensCompraSerializer(ModelSerializer):
    """Item de compra para leitura (detalhe)."""

    produto_nome = CharField(source="produto.nome", read_only=True)
    total = DecimalField(max_digits=9, decimal_places=2, read_only=True)

    class Meta:
        model = ItensCompra
        fields = ("id", "produto", "produto_nome", "quantidade", "preco", "total", "observacoes")
        read_only_fields = fields


class CriarEditarItensCompraSerializer(ModelSerializer):
    """Item de compra para escrita: o preço vem do produto, não do cliente."""

    class Meta:
        model = ItensCompra
        fields = ("produto", "quantidade", "observacoes")


class CompraSerializer(ModelSerializer):
    """Compra completa, com itens e total (retrieve)."""

    usuario = CharField(source="usuario.email", read_only=True)
    status = CharField(source="get_status_display", read_only=True)
    total = DecimalField(max_digits=9, decimal_places=2, read_only=True)
    itens = ItensCompraSerializer(many=True, read_only=True)

    class Meta:
        model = Compra
        fields = ("id", "usuario", "status", "data", "total", "itens")
        read_only_fields = fields


class ListarCompraSerializer(ModelSerializer):
    """Compra resumida (list)."""

    usuario = CharField(source="usuario.email", read_only=True)
    status = CharField(source="get_status_display", read_only=True)
    total = DecimalField(max_digits=9, decimal_places=2, read_only=True)
    quantidade_itens = IntegerField(source="itens.count", read_only=True)

    class Meta:
        model = Compra
        fields = ("id", "usuario", "status", "data", "total", "quantidade_itens")
        read_only_fields = fields


class CriarEditarCompraSerializer(ModelSerializer):
    """Criação e atualização (POST, PUT, PATCH).

    O usuário é sempre o autenticado e não vem no corpo da requisição.
    Na atualização, a lista de itens enviada substitui a lista inteira.
    """

    usuario = HiddenField(default=CurrentUserDefault())
    itens = CriarEditarItensCompraSerializer(many=True, allow_empty=False)

    class Meta:
        model = Compra
        fields = ("usuario", "itens")

    def create(self, validated_data):
        itens_data = validated_data.pop("itens")
        with transaction.atomic():
            compra = Compra.objects.create(**validated_data)
            for item_data in itens_data:
                ItensCompra.objects.create(compra=compra, **item_data)
        return compra

    def update(self, instance, validated_data):
        # O dono da compra não muda numa atualização.
        validated_data.pop("usuario", None)
        itens_data = validated_data.pop("itens", None)
        with transaction.atomic():
            if itens_data is not None:
                instance.itens.all().delete()
                for item_data in itens_data:
                    ItensCompra.objects.create(compra=instance, **item_data)
        return instance

    def to_representation(self, instance):
        return CompraSerializer(instance, context=self.context).data
