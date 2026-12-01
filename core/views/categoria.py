from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.viewsets import ModelViewSet

from core.models import Categoria
from core.serializers import CategoriaSerializer


class CategoriaViewSet(ModelViewSet):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    filter_backends = (DjangoFilterBackend, SearchFilter, OrderingFilter)
    search_fields = ("descricao",)
    ordering_fields = ("id", "descricao")
    ordering = ("descricao",)

    def perform_destroy(self, instance):
        em_uso = instance.produtos.count()
        if em_uso:
            raise ValidationError(
                {"detail": f'Não é possível excluir a categoria "{instance.descricao}": ela está em uso por {em_uso} produto(s).'}
            )
        super().perform_destroy(instance)
