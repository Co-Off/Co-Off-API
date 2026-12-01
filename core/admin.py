"""
Django admin customization.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from core import models
from core.models import Compra, ItensCompra


class UserAdmin(BaseUserAdmin):
    """Define the admin pages for users."""

    ordering = ["id"]
    list_display = ["email", "name"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Personal Info"), {"fields": ("name",)}),
        (_("Additional Info"), {"fields": ("cep", "endereco", "cpf", "idade", "telefone")}),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                )
            },
        ),
        (_("Important dates"), {"fields": ("last_login",)}),
        (_("Groups"), {"fields": ("groups",)}),
        (_("User Permissions"), {"fields": ("user_permissions",)}),
    )
    readonly_fields = ["last_login"]
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "name",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                ),
            },
        ),
    )


admin.site.register(models.User, UserAdmin)


@admin.register(models.Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("descricao",)
    search_fields = ("descricao",)
    ordering = ("descricao",)


@admin.register(models.Ingrediente)
class IngredienteAdmin(admin.ModelAdmin):
    list_display = ("descricao", "status")
    list_filter = ("status",)
    search_fields = ("descricao",)
    ordering = ("descricao",)


@admin.register(models.Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ("nome", "preco", "quantidade")
    list_filter = ("categorias",)
    search_fields = ("nome", "descricao")
    filter_horizontal = ("categorias", "ingredientes")
    ordering = ("nome",)


class ItensCompraInline(admin.TabularInline):
    model = ItensCompra
    extra = 1


@admin.register(Compra)
class CompraAdmin(admin.ModelAdmin):
    list_display = ("id", "usuario", "status", "data")
    search_fields = ("usuario__email",)
    list_filter = ("status",)
    ordering = ("-data",)
    list_per_page = 25
    inlines = [ItensCompraInline]