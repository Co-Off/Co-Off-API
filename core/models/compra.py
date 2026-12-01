from decimal import Decimal

from django.db import models

from .produto import Produto
from .user import User


class Compra(models.Model):
    class StatusCompra(models.IntegerChoices):
        CARRINHO = 1, "Carrinho"
        REALIZADO = 2, "Realizado"
        PAGO = 3, "Pago"
        ENTREGUE = 4, "Entregue"

    usuario = models.ForeignKey(User, on_delete=models.PROTECT, related_name="compras")
    status = models.IntegerField(choices=StatusCompra.choices, default=StatusCompra.CARRINHO)
    data = models.DateTimeField(auto_now_add=True)

    @property
    def total(self):
        return sum((item.total for item in self.itens.all()), Decimal("0"))

    def __str__(self):
        return f"Compra {self.pk} - {self.usuario}"


class ItensCompra(models.Model):
    compra = models.ForeignKey(Compra, on_delete=models.CASCADE, related_name="itens")
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT, related_name="+")
    quantidade = models.IntegerField(default=1)
    # Preço do produto no momento da compra; preenchido automaticamente quando não informado.
    preco = models.DecimalField(max_digits=7, decimal_places=2, blank=True)
    observacoes = models.CharField(max_length=100, null=True, blank=True)

    @property
    def total(self):
        return self.preco * self.quantidade

    def save(self, *args, **kwargs):
        if self.preco is None:
            self.preco = self.produto.preco
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantidade}x {self.produto}"
