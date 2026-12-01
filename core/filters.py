from django_filters import rest_framework as filters

from core.models import Categoria, Compra, Ingrediente, Produto


class ProdutoFilter(filters.FilterSet):
    """Filtros de produtos: `?categorias=1&ingredientes=2&preco_min=5&preco_max=20`."""

    categorias = filters.ModelMultipleChoiceFilter(queryset=Categoria.objects.all())
    ingredientes = filters.ModelMultipleChoiceFilter(queryset=Ingrediente.objects.all())
    preco_min = filters.NumberFilter(field_name="preco", lookup_expr="gte", label="Preço mínimo")
    preco_max = filters.NumberFilter(field_name="preco", lookup_expr="lte", label="Preço máximo")

    class Meta:
        model = Produto
        fields = ["categorias", "ingredientes", "preco_min", "preco_max"]


class CompraFilter(filters.FilterSet):
    """Filtros de compras: `?status=2&data_inicio=2026-11-01&data_fim=2026-11-30`."""

    status = filters.ChoiceFilter(choices=Compra.StatusCompra.choices)
    data_inicio = filters.DateFilter(field_name="data", lookup_expr="date__gte", label="A partir de (AAAA-MM-DD)")
    data_fim = filters.DateFilter(field_name="data", lookup_expr="date__lte", label="Até (AAAA-MM-DD)")

    class Meta:
        model = Compra
        fields = ["status", "data_inicio", "data_fim"]
