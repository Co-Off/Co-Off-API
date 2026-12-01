from decimal import Decimal

from django.db import transaction
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from core.filters import CompraFilter
from core.models import Compra, ItensCompra, Produto
from core.serializers import (
    CompraSerializer,
    CriarEditarCompraSerializer,
    ListarCompraSerializer,
)


class EstoqueInsuficiente(Exception):
    """Interrompe a finalização: ao sair do atomic, a transação sofre rollback."""

    def __init__(self, produto, disponivel, solicitado):
        super().__init__(produto.nome)
        self.dados = {
            "detail": "Estoque insuficiente",
            "produto": produto.nome,
            "disponivel": disponivel,
            "solicitado": solicitado,
        }


@extend_schema_view(
    list=extend_schema(
        description=(
            "Lista as compras do usuário autenticado (o administrador vê todas).\n\n"
            "- `status`: 1 Carrinho, 2 Realizado, 3 Pago, 4 Entregue.\n"
            "- `data_inicio` e `data_fim`: intervalo de datas (AAAA-MM-DD, inclusive).\n"
            "- `ordering`: `data`, `status` ou `id`; prefixe com `-` para ordem decrescente.\n"
            "- `page` (padrão 1) e `page_size` (padrão 10, máximo 100).\n\n"
            "Exemplo: `?status=2&data_inicio=2026-11-01&ordering=-data`"
        )
    )
)
class CompraViewSet(ModelViewSet):
    queryset = Compra.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = (DjangoFilterBackend, OrderingFilter)
    filterset_class = CompraFilter
    ordering_fields = ("data", "status", "id")
    ordering = ("-data", "-id")

    def get_queryset(self):
        # Usuário comum só enxerga as próprias compras; administrador enxerga todas.
        queryset = (
            Compra.objects.select_related("usuario")
            .prefetch_related("itens__produto")
            .order_by("-data", "-id")
        )
        if getattr(self, "swagger_fake_view", False):
            return queryset.none()
        if self.request.user.is_administrador:
            return queryset
        return queryset.filter(usuario=self.request.user)

    def get_serializer_class(self):
        if self.action == "list":
            return ListarCompraSerializer
        if self.action in ("create", "update", "partial_update"):
            return CriarEditarCompraSerializer
        return CompraSerializer

    @staticmethod
    def _exige_carrinho(compra):
        if compra.status != Compra.StatusCompra.CARRINHO:
            raise ValidationError({"detail": "Só é possível alterar ou excluir uma compra que ainda está no carrinho."})

    def perform_update(self, serializer):
        self._exige_carrinho(serializer.instance)
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        self._exige_carrinho(instance)
        super().perform_destroy(instance)

    @extend_schema(
        request=None,
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
        examples=[
            OpenApiExample(
                "Compra finalizada",
                value={
                    "detail": "Compra finalizada",
                    "compra": {
                        "id": 1,
                        "usuario": "ana@exemplo.com",
                        "status": "Realizado",
                        "data": "2026-11-30T23:45:06-03:00",
                        "total": "29.00",
                        "itens": [
                            {
                                "id": 1,
                                "produto": 2,
                                "produto_nome": "Hot Drip",
                                "quantidade": 2,
                                "preco": "3.50",
                                "total": "7.00",
                                "observacoes": None,
                            }
                        ],
                    },
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                "Estoque insuficiente (nada é alterado)",
                value={"detail": "Estoque insuficiente", "produto": "Hot Drip", "disponivel": 2, "solicitado": 3},
                response_only=True,
                status_codes=["400"],
            ),
            OpenApiExample(
                "Compra já finalizada",
                value={"detail": "Compra já finalizada."},
                response_only=True,
                status_codes=["400"],
            ),
        ],
    )
    @action(detail=True, methods=["post"])
    def finalizar(self, request, pk=None):
        """Finaliza a compra: confere o estoque de todos os itens e baixa tudo de uma vez.

        Se algum item não tiver estoque suficiente, nada é alterado.
        """
        compra = self.get_object()
        try:
            with transaction.atomic():
                compra = Compra.objects.select_for_update().get(pk=compra.pk)
                if compra.status != Compra.StatusCompra.CARRINHO:
                    raise ValidationError({"detail": "Compra já finalizada."})

                itens = list(compra.itens.all())
                if not itens:
                    raise ValidationError({"detail": "A compra não tem itens."})

                # Trava os produtos sempre na mesma ordem para evitar deadlock entre compras concorrentes.
                ids_produtos = [item.produto_id for item in itens]
                produtos = {
                    produto.pk: produto
                    for produto in Produto.objects.select_for_update().filter(pk__in=ids_produtos).order_by("pk")
                }
                for item in itens:
                    produto = produtos[item.produto_id]
                    if item.quantidade > produto.quantidade:
                        raise EstoqueInsuficiente(produto, produto.quantidade, item.quantidade)
                    produto.quantidade -= item.quantidade
                for produto in produtos.values():
                    produto.save(update_fields=["quantidade"])

                compra.status = Compra.StatusCompra.REALIZADO
                compra.save(update_fields=["status"])
        except EstoqueInsuficiente as erro:
            return Response(erro.dados, status=status.HTTP_400_BAD_REQUEST)

        compra = self.get_queryset().get(pk=compra.pk)
        return Response(
            {"detail": "Compra finalizada", "compra": CompraSerializer(compra, context=self.get_serializer_context()).data},
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        responses={200: OpenApiTypes.OBJECT},
        filters=False,
        examples=[
            OpenApiExample(
                "Vendas do mês",
                value={
                    "status": "Relatório de vendas deste mês",
                    "mes": "11/2026",
                    "total_vendas": "22.98",
                    "quantidade_vendas": 1,
                },
                response_only=True,
            )
        ],
    )
    @action(detail=False, methods=["get"], pagination_class=None, filter_backends=[])
    def relatorio_vendas_mes(self, request):
        """Vendas do mês atual (compras já finalizadas). Usuário comum vê só as próprias; administrador, todas."""
        inicio_mes = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        compras = self.get_queryset().exclude(status=Compra.StatusCompra.CARRINHO).filter(data__gte=inicio_mes)
        total_item = ExpressionWrapper(
            F("preco") * F("quantidade"), output_field=DecimalField(max_digits=12, decimal_places=2)
        )
        total = ItensCompra.objects.filter(compra__in=compras).aggregate(total=Sum(total_item))["total"] or Decimal("0")

        return Response(
            {
                "status": "Relatório de vendas deste mês",
                "mes": inicio_mes.strftime("%m/%Y"),
                "total_vendas": f"{total:.2f}",
                "quantidade_vendas": compras.count(),
            },
            status=status.HTTP_200_OK,
        )
