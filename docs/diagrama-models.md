# Diagrama dos models

Diagrama entidade-relacionamento da Co-Off API (Mermaid; o GitHub renderiza direto).

```mermaid
erDiagram
    USER ||--o{ COMPRA : "faz"
    COMPRA ||--|{ ITENS_COMPRA : "contém"
    PRODUTO ||--o{ ITENS_COMPRA : "é vendido em"
    PRODUTO }o--o{ CATEGORIA : "categorias"
    PRODUTO }o--o{ INGREDIENTE : "ingredientes"
    PRODUTO }o--o| IMAGE : "imagem"

    USER {
        int id PK
        string email UK
        string name
        string cep
        string endereco
        string cpf
        int idade
        string telefone
        bool is_active
        bool is_staff
    }
    CATEGORIA {
        int id PK
        string descricao
    }
    INGREDIENTE {
        int id PK
        string descricao
        int status "1 Em Estoque, 2 Poucas Unidades, 3 Em Falta"
    }
    PRODUTO {
        int id PK
        string nome
        string descricao
        decimal preco
        int quantidade "estoque"
        int imagem FK
    }
    COMPRA {
        int id PK
        int usuario FK
        int status "1 Carrinho, 2 Realizado, 3 Pago, 4 Entregue"
        datetime data "auto_now_add"
    }
    ITENS_COMPRA {
        int id PK
        int compra FK
        int produto FK
        int quantidade
        decimal preco "preço no momento da compra"
        string observacoes
    }
    IMAGE {
        int id PK
        string attachment_key
        string public_id
        string file
        string description
        datetime uploaded_on
    }
```

Propriedades calculadas (não são colunas): `Compra.total` (soma dos itens) e `ItensCompra.total` (`preco × quantidade`).

O PNG do `django-extensions` (`core.png`) só é gerado com o Graphviz instalado: `pdm run migrate` roda o `graph_models` no final.
