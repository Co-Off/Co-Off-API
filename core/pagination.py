from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

PAGE_SIZE_PADRAO = 10
PAGE_SIZE_MAXIMO = 100


def _inteiro_positivo(request, parametro, padrao, maximo=None):
    """Lê um parâmetro de consulta inteiro >= 1; devolve 400 se for inválido."""
    valor = request.query_params.get(parametro)
    if valor is None:
        return padrao
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        raise ValidationError({parametro: "Informe um número inteiro."})
    if numero < 1:
        raise ValidationError({parametro: "O valor deve ser maior ou igual a 1."})
    if maximo is not None and numero > maximo:
        raise ValidationError({parametro: f"O valor máximo é {maximo}."})
    return numero


class PaginacaoPadrao(PageNumberPagination):
    """Paginação por página no formato `{page, page_size, total_pages, results}`.

    - `page`: padrão 1. Página além do limite devolve `results` vazio.
    - `page_size`: padrão 10, máximo 100.
    - `page` menor que 1 ou `page_size` fora de 1..100 devolve 400.
    """

    page_size = PAGE_SIZE_PADRAO
    page_size_query_param = "page_size"
    max_page_size = PAGE_SIZE_MAXIMO

    def paginate_queryset(self, queryset, request, view=None):
        tamanho = _inteiro_positivo(request, self.page_size_query_param, self.page_size, self.max_page_size)
        numero = _inteiro_positivo(request, self.page_query_param, 1)

        paginador = self.django_paginator_class(queryset, tamanho)
        self.request = request
        self._numero = numero
        self._tamanho = tamanho
        self._total_paginas = paginador.num_pages

        if numero > paginador.num_pages:
            self.page = None
            return []
        self.page = paginador.page(numero)
        return list(self.page)

    def get_paginated_response(self, data):
        return Response(
            {
                "page": self._numero,
                "page_size": self._tamanho,
                "total_pages": self._total_paginas,
                "results": data,
            }
        )

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "required": ["page", "page_size", "total_pages", "results"],
            "properties": {
                "page": {"type": "integer", "example": 1},
                "page_size": {"type": "integer", "example": 10},
                "total_pages": {"type": "integer", "example": 4},
                "results": schema,
            },
        }
