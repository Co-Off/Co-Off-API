from rest_framework.serializers import ValidationError


class TextoUnicoMixin:
    """Valida um campo de texto: obrigatório, sem espaços nas pontas e único sem diferenciar maiúsculas.

    Quem usa define `campo_unico` (nome do campo) e `rotulo_unico` (como ele aparece na mensagem).
    """

    campo_unico = "descricao"
    rotulo_unico = "descrição"
    artigo_unico = "A"  # "A descrição", "O nome"
    tamanho_minimo = 1

    def _validar_texto_unico(self, valor):
        valor = valor.strip()
        # Texto vazio ou só com espaços já é recusado pelo próprio campo ("Este campo não pode ser em branco").
        if len(valor) < self.tamanho_minimo:
            raise ValidationError(f"{self.artigo_unico} {self.rotulo_unico} deve ter pelo menos {self.tamanho_minimo} caracteres.")

        # A comparação é feita em Python (casefold) porque o `iexact` do SQLite só ignora
        # maiúsculas ASCII ("CAFÉ" não bateria com "Café"), o que daria resultados diferentes
        # entre desenvolvimento e produção.
        existentes = self.Meta.model.objects.values_list(self.campo_unico, flat=True)
        if self.instance is not None:
            existentes = existentes.exclude(pk=self.instance.pk)
        if any(existente.strip().casefold() == valor.casefold() for existente in existentes):
            raise ValidationError(f'Já existe um registro com {self.rotulo_unico} "{valor}".')
        return valor
