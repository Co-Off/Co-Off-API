from rest_framework.serializers import (
    BooleanField,
    CharField,
    ModelSerializer,
)

from core.models import User

CAMPOS_PERFIL = ("cep", "endereco", "cpf", "idade", "telefone")


class UserSerializer(ModelSerializer):
    """Dados do usuário. Nunca expõe hash de senha, permissões nem grupos."""

    password = CharField(write_only=True, required=False, min_length=8)
    administrador = BooleanField(source="is_administrador", read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "name", *CAMPOS_PERFIL, "administrador", "password")
        read_only_fields = ("id", "administrador")

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password"])
        return instance


class RegistroSerializer(ModelSerializer):
    """Cadastro público: cria um usuário comum com senha de pelo menos 8 caracteres."""

    password = CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "email", "name", "password", *CAMPOS_PERFIL)
        read_only_fields = ("id",)

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)
