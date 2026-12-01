from rest_framework import status
from rest_framework.decorators import action
from rest_framework.generics import CreateAPIView
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin, UpdateModelMixin
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from core.models import User
from core.serializers import RegistroSerializer, UserSerializer


class RegistroView(CreateAPIView):
    """Cadastro público de usuário."""

    queryset = User.objects.all()
    serializer_class = RegistroSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


class UserViewSet(ListModelMixin, RetrieveModelMixin, UpdateModelMixin, GenericViewSet):
    """Consulta e edição de usuários. Usuário comum só enxerga o próprio cadastro."""

    queryset = User.objects.all().order_by("id")
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        if self.request.user.is_administrador:
            return super().get_queryset()
        return super().get_queryset().filter(pk=self.request.user.pk)

    @action(detail=False, methods=["get"])
    def me(self, request):
        """Retorna o usuário autenticado."""
        return Response(self.get_serializer(request.user).data, status=status.HTTP_200_OK)
