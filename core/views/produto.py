from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.viewsets import ModelViewSet

from core.filters import ProdutoFilter
from core.models import Produto
from core.serializers import ProdutoSerializer


@extend_schema_view(
    list=extend_schema(
        description=(
            "Lista os produtos com filtro, busca, ordenação e paginação.\n\n"
            "- `categorias` e `ingredientes`: id (repita o parâmetro para mais de um).\n"
            "- `preco_min` e `preco_max`: faixa de preço.\n"
            "- `search`: texto no nome ou na descrição.\n"
            "- `ordering`: `nome`, `preco` ou `quantidade`; prefixe com `-` para ordem decrescente.\n"
            "- `page` (padrão 1) e `page_size` (padrão 10, máximo 100).\n\n"
            "Exemplo: `?search=cold&ordering=-preco&preco_max=20&page=1&page_size=5`"
        )
    )
)
class ProdutoViewSet(ModelViewSet):
    queryset = Produto.objects.select_related("imagem").prefetch_related("categorias", "ingredientes")
    serializer_class = ProdutoSerializer
    filter_backends = (DjangoFilterBackend, SearchFilter, OrderingFilter)
    filterset_class = ProdutoFilter
    search_fields = ("nome", "descricao")
    ordering_fields = ("nome", "preco", "quantidade")
    ordering = ("nome", "id")
