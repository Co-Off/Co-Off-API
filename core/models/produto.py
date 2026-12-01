from django.db import models
from uploader.models import Image

from .categoria import Categoria
from .ingrediente import Ingrediente


class Produto(models.Model):
    nome = models.CharField(max_length=100)
    descricao = models.CharField(max_length=200)
    preco = models.DecimalField(max_digits=7, decimal_places=2)
    quantidade = models.IntegerField(default=0)
    categorias = models.ManyToManyField(Categoria, related_name="produtos", blank=True)
    ingredientes = models.ManyToManyField(Ingrediente, related_name="produtos", blank=True)

    imagem = models.ForeignKey(
        Image,
        related_name="+",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        default=None,
    )

    def __str__(self):
        return self.nome
