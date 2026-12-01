from django.db import models


class Ingrediente(models.Model):
    class StatusIngrediente(models.IntegerChoices):
        EM_ESTOQUE = 1, "Em Estoque"
        POUCAS_UNIDADES = 2, "Poucas Unidades (Próximo à 100 unidades)"
        EM_FALTA = 3, "Em Falta"

    descricao = models.CharField(max_length=100)
    status = models.IntegerField(choices=StatusIngrediente.choices, default=StatusIngrediente.EM_ESTOQUE)

    def __str__(self):
        return self.descricao
