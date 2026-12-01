from rest_framework.serializers import ValidationError


class TextoUnicoMixin:
    """Valida um campo de texto: obrigatório, sem espaços nas pontas e único sem diferenciar maiúsculas.

    Quem usa define `campo_unico` (nome do campo) e `rotulo_unico` (como ele aparece na mensagem).
    """

    campo_unico = "descricao"
    rotulo_unico = "descrição"
    tamanho_minimo = 1

    def _validar_texto_unico(self, valor):
        valor = valor.strip()
        if len(valor) < self.tamanho_minimo:
            if self.tamanho_minimo == 1:
                raise ValidationError(f"A {self.rotulo_unico} é obrigatória.")
            raise ValidationError(f"A {self.rotulo_unico} deve ter pelo menos {self.tamanho_minimo} caracteres.")

        # A comparação é feita em Python (casefold) porque o `iexact` do SQLite só ignora
        # maiúsculas ASCII ("CAFÉ" não bateria com "Café"), o que daria resultados diferentes
        # entre desenvolvimento e produção.
        existentes = self.Meta.model.objects.values_list(self.campo_unico, flat=True)
        if self.instance is not None:
            existentes = existentes.exclude(pk=self.instance.pk)
        if any(existente.strip().casefold() == valor.casefold() for existente in existentes):
            raise ValidationError(f'Já existe um registro com {self.rotulo_unico} "{valor}".')
        return valor
