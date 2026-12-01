from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.viewsets import ModelViewSet

from core.models import Ingrediente
from core.serializers import IngredienteSerializer


class IngredienteViewSet(ModelViewSet):
    queryset = Ingrediente.objects.all()
    serializer_class = IngredienteSerializer
    filter_backends = (DjangoFilterBackend, SearchFilter, OrderingFilter)
    filterset_fields = ("status",)
    search_fields = ("descricao",)
    ordering_fields = ("id", "descricao", "status")
    ordering = ("descricao",)

    def perform_destroy(self, instance):
        em_uso = instance.produtos.count()
        if em_uso:
            raise ValidationError(
                {"detail": f'Não é possível excluir o ingrediente "{instance.descricao}": ele está em uso por {em_uso} produto(s).'}
            )
        super().perform_destroy(instance)
