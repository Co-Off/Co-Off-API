# Co-Off API

API REST da **Co-Off**, uma cafeteria: catálogo de produtos (com categorias, ingredientes e imagens), cadastro de usuários com login por JWT e compras com controle de estoque.

Projeto final de Desenvolvimento Web 2 (IFC Araquari), feito com Django, Django REST Framework e SimpleJWT, seguindo a Parte 8 do material [marrcandre/desweb2](https://github.com/marrcandre/desweb2) e o tutorial [marrcandre/django-drf-tutorial](https://github.com/marrcandre/django-drf-tutorial).

- **Documentação interativa:** `/api/swagger/` (Swagger UI) e `/api/redoc/` (Redoc). O esquema OpenAPI fica em `/api/schema/`.
- **O que mudou na refatoração:** [docs/ANTES-DEPOIS.md](docs/ANTES-DEPOIS.md).
- **URLs publicadas:** API em [https://api-cooff.class.fabricadesoftware.ifc.edu.br](https://api-cooff.class.fabricadesoftware.ifc.edu.br/api/swagger/) (Swagger em `/api/swagger/`) e front em [https://co-off.class.fabricadesoftware.ifc.edu.br](https://co-off.class.fabricadesoftware.ifc.edu.br/).

## Sumário

1. [Domínio e entidades](#1-domínio-e-entidades)
2. [Regras de negócio](#2-regras-de-negócio)
3. [Instalação](#3-instalação)
4. [Autenticação](#4-autenticação)
5. [Endpoints](#5-endpoints)
6. [Consultas: filtro, busca, ordenação e paginação](#6-consultas-filtro-busca-ordenação-e-paginação)
7. [Erros](#7-erros)
8. [Testes](#8-testes)
9. [Deploy no Fabroku](#9-deploy-no-fabroku)
10. [O que mudou](#10-o-que-mudou)
11. [Checklist da Parte 8](#11-checklist-da-parte-8)

## 1. Domínio e entidades

O cliente se cadastra, consulta o cardápio, monta uma compra (carrinho) com os produtos que quer e a finaliza, o que dá baixa no estoque. A equipe da loja mantém o catálogo.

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
    }
    COMPRA {
        int id PK
        int status "1 Carrinho, 2 Realizado, 3 Pago, 4 Entregue"
        datetime data
    }
    ITENS_COMPRA {
        int id PK
        int quantidade
        decimal preco "preço no momento da compra"
        string observacoes
    }
    IMAGE {
        int id PK
        string attachment_key
        string file
    }
```

O diagrama completo, com todos os campos, está em [docs/diagrama-models.md](docs/diagrama-models.md).

| Entidade | Descrição |
|---|---|
| `User` | Usuário. Login por e-mail e senha. Campos opcionais de perfil: CEP, endereço, CPF, idade e telefone. |
| `Categoria` | Agrupa produtos (Café, Chá, Gelada...). |
| `Ingrediente` | Item usado nos produtos, com `status`: em estoque, poucas unidades ou em falta. |
| `Produto` | Item do cardápio, com preço, quantidade em estoque, categorias, ingredientes e imagem. |
| `Compra` | Compra de um usuário, com `status` e `data`. A propriedade `total` soma os itens. |
| `ItensCompra` | Produto e quantidade dentro de uma compra. Guarda o `preco` do produto no momento da compra. |
| `Image` | Imagem enviada pelo app `uploader` (arquivo local em desenvolvimento, Cloudinary em produção). |

## 2. Regras de negócio

**Finalizar compra.** Uma compra só pode ser finalizada se houver estoque de **todos** os produtos. Ao finalizar, o estoque é baixado de uma vez; se algum item faltar, **nada é alterado**. Tudo roda dentro de uma transação, com os produtos travados (`select_for_update`) para duas compras simultâneas não venderem o mesmo estoque.

Outras regras:

- **Compra do usuário autenticado.** O usuário da compra vem do token, nunca do corpo da requisição. Cada usuário só vê e altera as próprias compras; superusuário, equipe ou membro do grupo `administradores` veem todas.
- **Só o carrinho muda.** Compra que já saiu do carrinho (finalizada) não pode ser editada nem apagada, e não pode ser finalizada de novo.
- **Preço congelado.** O preço de cada item é copiado do produto na hora da compra; mudar o preço do produto depois não altera compras antigas.
- **`PUT` substitui os itens.** A atualização da compra troca a lista de itens inteira.
- **Itens válidos.** Quantidade de pelo menos 1, sem repetir o mesmo produto na compra, e **produto com algum ingrediente em falta não entra em compra**.
- **Cadastros.** Produto: nome com 3 ou mais caracteres e único (sem diferenciar maiúsculas), `preco > 0`, `quantidade >= 0`. Categoria e ingrediente: `descricao` obrigatória e única.
- **Exclusões protegidas.** Categoria ou ingrediente em uso por algum produto, e produto que faz parte de uma compra, não podem ser excluídos (400 com mensagem).
- **Relatório de vendas do mês.** Soma as compras que já saíram do carrinho no mês atual. Usuário comum vê só as próprias vendas.

## 3. Instalação

Requisitos: **Python 3.10 ou superior** e o [PDM](https://pdm-project.org/).

```bash
git clone https://github.com/Co-Off/Co-Off-API.git
cd Co-Off-API
pdm install
```

> **Windows:** o pacote `netifaces` (usado só pelo script `pre_dev`, que descobre o IP da máquina) precisa de um compilador C. Se o `pdm install` falhar nele, instale as [Build Tools do Visual Studio](https://visualstudio.microsoft.com/visual-cpp-build-tools/) ou rode o servidor direto com `pdm run python manage.py runserver 19003`.

**1. Variáveis de ambiente.** Copie o modelo e ajuste:

```bash
cp .env.exemplo .env
```

| Variável | Para que serve |
|---|---|
| `MODE` | `DEVELOPMENT` (mídia local) ou `PRODUCTION` (mídia no Cloudinary). |
| `DEBUG` | `True` só em desenvolvimento. |
| `SECRET_KEY` | Chave secreta do Django. Gere uma nova para produção. |
| `DATABASE_URL` | Opcional. Sem ela, usa `sqlite:///db.sqlite3`. Em produção, a URL do PostgreSQL. |
| `CLOUDINARY_URL` | Usada com `MODE=PRODUCTION`. |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por vírgula. |
| `CSRF_TRUSTED_ORIGINS` | Origens confiáveis, separadas por vírgula. |
| `MY_IP` | IP usado nas URLs de mídia em desenvolvimento. |

**2. Banco de dados, dados iniciais e usuário administrador:**

```bash
pdm run python manage.py migrate   # cria as tabelas e o grupo "administradores"
pdm run loaddata                   # carrega o catálogo (dump.json)
pdm run createsuperuser            # cria o seu usuário administrador
```

> Use `python manage.py migrate` em vez de `pdm run migrate`: o script do PDM também gera o diagrama com o Graphviz, que precisa estar instalado.

**3. Servidor:**

```bash
pdm run dev
```

A API sobe em `http://localhost:19003`; o Swagger fica em `http://localhost:19003/api/swagger/` e o Admin do Django em `http://localhost:19003/admin/`.

## 4. Autenticação

A API usa **JWT (SimpleJWT)**. O fluxo é: cadastrar, obter o token e mandar `Authorization: Bearer <access>` nas requisições protegidas. A senha só trafega no cadastro e no login.

```bash
# 1. Cadastro (público)
curl -X POST http://localhost:19003/api/registro/ \
  -H "Content-Type: application/json" \
  -d '{"email": "ana@exemplo.com", "name": "Ana", "password": "senha12345"}'

# 2. Login: devolve {"access": "...", "refresh": "..."}
curl -X POST http://localhost:19003/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"email": "ana@exemplo.com", "password": "senha12345"}'

# 3. Requisição protegida
curl http://localhost:19003/api/usuarios/me/ \
  -H "Authorization: Bearer <access>"

# 4. Renovar o access token (o access dura 8 horas; o refresh, 30 dias)
curl -X POST http://localhost:19003/api/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "<refresh>"}'
```

No **Swagger**, faça o login em `POST /api/token/`, copie o valor de `access`, clique em **Authorize** e cole o token. Ele fica salvo entre recargas da página.

**Permissões.** A leitura do catálogo (produtos, categorias, ingredientes) é **pública**. Para escrever, é preciso estar autenticado **e** ter a permissão do modelo (`DjangoModelPermissions`): na prática, usar um **superusuário** ou conceder permissões no Admin. Compras e usuários exigem login. O grupo `administradores` (criado na migration) só amplia a visibilidade de compras e usuários; ele nasce sem permissões de escrita, que se concedem pelo Admin.

## 5. Endpoints

Legenda de acesso: **pública** = sem token; **login** = qualquer usuário autenticado; **permissão** = autenticado e com permissão do modelo (superusuário ou concedida no Admin).

### Autenticação e usuários

| Método | Rota | Acesso | Corpo | Respostas |
|---|---|---|---|---|
| `POST` | `/api/registro/` | pública | `email`, `name`, `password` (8+ caracteres); opcionais: `cep`, `endereco`, `cpf`, `idade`, `telefone` | 201, 400 |
| `POST` | `/api/token/` | pública | `email`, `password` | 200 (`access`, `refresh`), 401 |
| `POST` | `/api/token/refresh/` | pública | `refresh` | 200, 401 |
| `POST` | `/api/token/verify/` | pública | `token` | 200, 401 |
| `GET` | `/api/usuarios/me/` | login | | 200, 401 |
| `GET` | `/api/usuarios/` | login | | 200, 401 (usuário comum só vê a si mesmo) |
| `GET` | `/api/usuarios/{id}/` | login | | 200, 401, 404 |
| `PUT` `PATCH` | `/api/usuarios/{id}/` | login | campos do perfil e, opcional, `password` | 200, 400, 401, 404 |

### Catálogo: produtos, categorias e ingredientes

As três rotas seguem o mesmo padrão. Troque `{recurso}` por `produtos`, `categorias` ou `ingredientes`.

| Método | Rota | Acesso | Respostas |
|---|---|---|---|
| `GET` | `/api/{recurso}/` | pública | 200 (lista paginada) |
| `GET` | `/api/{recurso}/{id}/` | pública | 200, 404 |
| `POST` | `/api/{recurso}/` | permissão | 201, 400, 401, 403 |
| `PUT` `PATCH` | `/api/{recurso}/{id}/` | permissão | 200, 400, 401, 403, 404 |
| `DELETE` | `/api/{recurso}/{id}/` | permissão | 204, 400 (em uso), 401, 403, 404 |

Corpos:

- **Produto:** `nome`, `descricao`, `preco`, `quantidade`, `categorias` (lista de ids), `ingredientes` (lista de ids) e, opcional, `imagem_attachment_key`.
- **Categoria:** `descricao`.
- **Ingrediente:** `descricao` e `status` (1 em estoque, 2 poucas unidades, 3 em falta).

`PUT` é atualização completa (campos obrigatórios ausentes dão 400); `PATCH` aceita corpo parcial.

### Imagem do produto

O envio é em dois passos:

```bash
# 1. Enviar a imagem (multipart); a resposta traz o attachment_key
curl -X POST http://localhost:19003/api/media/images/ \
  -H "Authorization: Bearer <access>" \
  -F "file=@cafe.png" -F "description=Cappuccino"

# 2. Usar o attachment_key no produto
curl -X POST http://localhost:19003/api/produtos/ \
  -H "Authorization: Bearer <access>" -H "Content-Type: application/json" \
  -d '{"nome": "Cappuccino", "descricao": "Café com leite", "preco": "10.50", "quantidade": 8, "imagem_attachment_key": "<attachment_key>"}'
```

Enviar `"imagem_attachment_key": null` num `PATCH` remove a imagem.

### Compras (todas exigem login)

| Método | Rota | Corpo | Respostas |
|---|---|---|---|
| `GET` | `/api/compras/` | | 200 (lista paginada das próprias compras) |
| `POST` | `/api/compras/` | `{"itens": [{"produto": 1, "quantidade": 2, "observacoes": "sem açúcar"}]}` | 201, 400, 401 |
| `GET` | `/api/compras/{id}/` | | 200, 401, 404 |
| `PUT` `PATCH` | `/api/compras/{id}/` | `{"itens": [...]}` (substitui todos os itens) | 200, 400, 401, 404 |
| `DELETE` | `/api/compras/{id}/` | | 204, 400 (já finalizada), 401, 404 |
| `POST` | `/api/compras/{id}/finalizar/` | sem corpo | 200, 400 (sem estoque ou já finalizada), 401, 404 |
| `GET` | `/api/compras/relatorio_vendas_mes/` | | 200, 401 |

O corpo de uma compra **não leva** `usuario` nem `preco`: o usuário vem do token e o preço, do produto.

Exemplo: finalizar com estoque insuficiente (400, nada é alterado):

```json
{"detail": "Estoque insuficiente", "produto": "Hot Drip", "disponivel": 2, "solicitado": 3}
```

Exemplo: relatório de vendas do mês:

```json
{"status": "Relatório de vendas deste mês", "mes": "11/2026", "total_vendas": "22.98", "quantidade_vendas": 1}
```

### Documentação

| Rota | Descrição |
|---|---|
| `/api/swagger/` | Swagger UI |
| `/api/redoc/` | Redoc |
| `/api/schema/` | Esquema OpenAPI |

## 6. Consultas: filtro, busca, ordenação e paginação

Toda listagem é paginada e devolve:

```json
{"page": 1, "page_size": 10, "total_pages": 4, "results": [ ... ]}
```

| Parâmetro | Vale para | Descrição |
|---|---|---|
| `page` | todas as listas | Página (padrão 1). Página além do fim devolve `results: []`. `page` menor que 1 ou inválido dá 400. |
| `page_size` | todas as listas | Itens por página (padrão 10, máximo 100). Fora de 1 a 100 dá 400. |
| `search` | produtos | Texto no `nome` ou na `descricao`. |
| `search` | categorias, ingredientes | Texto na `descricao`. |
| `ordering` | produtos | `nome`, `preco`, `quantidade`. Prefixe com `-` para decrescente. |
| `ordering` | compras | `data`, `status`, `id`. |
| `ordering` | categorias, ingredientes | `id`, `descricao` (e `status` em ingredientes). |
| `categorias` | produtos | Id da categoria (repita o parâmetro para mais de uma). |
| `ingredientes` | produtos | Id do ingrediente (repita para mais de um). |
| `preco_min`, `preco_max` | produtos | Faixa de preço. |
| `status` | ingredientes | 1, 2 ou 3. |
| `status` | compras | 1 Carrinho, 2 Realizado, 3 Pago, 4 Entregue. |
| `data_inicio`, `data_fim` | compras | Intervalo de datas (`AAAA-MM-DD`, inclusive). |

Exemplos:

```bash
# busca + ordenação por preço decrescente + paginação
curl "http://localhost:19003/api/produtos/?search=cold&ordering=-preco&page=1&page_size=5"

# produtos de uma categoria entre R$ 5 e R$ 8
curl "http://localhost:19003/api/produtos/?categorias=1&preco_min=5&preco_max=8"

# ingredientes em falta
curl "http://localhost:19003/api/ingredientes/?status=3"

# minhas compras finalizadas, mais recentes primeiro
curl "http://localhost:19003/api/compras/?status=2&ordering=-data" -H "Authorization: Bearer <access>"
```

> A busca ignora maiúsculas, mas **não ignora acentos**: `search=cafe` não encontra "Café".

## 7. Erros

Erros de validação vêm no padrão do DRF, por campo e em português:

```json
{"preco": ["O preço deve ser maior que zero."], "nome": ["O nome deve ter pelo menos 3 caracteres."]}
```

Erros que não são de um campo trazem `detail`:

```json
{"detail": "Só é possível alterar ou excluir uma compra que ainda está no carrinho."}
```

| Código | Quando |
|---|---|
| 400 | Dados inválidos, regra de negócio violada, exclusão de item em uso, paginação inválida. |
| 401 | Sem token, token inválido ou vencido. |
| 403 | Autenticado, mas sem permissão para a operação. |
| 404 | Registro inexistente (ou de outro usuário, no caso de compras). |

## 8. Testes

```bash
pdm run test
```

São 50 testes automatizados: `core/tests/test_compra.py` (regra de negócio, estoque com rollback, isolamento entre usuários, relatório) e `core/tests/test_cadastros.py` (validações, 404, `PUT` incompleto e exclusões protegidas).

## 9. Deploy no Fabroku

O deploy segue os apêndices A4, A5 e A6 do tutorial: PostgreSQL, Django e Cloudinary. O repositório já traz o que o Fabroku precisa:

| Arquivo | Para que serve |
|---|---|
| `.python-version` | Versão do Python usada no build (3.12). |
| `Procfile` | `web`: servidor `gunicorn`. `release`: roda `migrate --noinput` a cada deploy. |
| `requirements.txt` | Dependências instaladas no build (inclui `gunicorn`, `whitenoise`, `psycopg2-binary` e `cloudinary`). |
| `dump.json` | Catálogo inicial (categorias, ingredientes, produtos e imagens). |

Passo a passo:

```bash
npm i -g fabroku
fabroku login
fabroku whoami
fabroku verify --fix      # confere Procfile, requirements e demais arquivos
fabroku deploy            # o release roda as migrations
fabroku run loaddata --django ./dump.json
```

Depois, crie o superusuário do Admin (veja o apêndice A4 do tutorial para o comando exato do `fabroku run`).

**Variáveis do app backend** (painel do Fabroku):

| Variável | Valor em produção |
|---|---|
| `MODE` | `PRODUCTION` (usa o Cloudinary para as imagens e ativa cookies seguros) |
| `DEBUG` | `False` |
| `SECRET_KEY` | Chave nova e longa. Com `MODE=PRODUCTION`, a API **não sobe** sem ela. |
| `DATABASE_URL` | Gerada pelo Fabroku ao vincular o app PostgreSQL. |
| `CLOUDINARY_URL` | `cloudinary://<api_key>:<api_secret>@<cloud_name>` |
| `ALLOWED_HOSTS` | Domínio da API, sem `https://` (ex.: `minha-api.exemplo.com`). |
| `CSRF_TRUSTED_ORIGINS` | Domínio da API **com** `https://`. |
| `CORS_ALLOWED_ORIGINS` | Domínio do front **com** `https://`. Só essas origens podem chamar a API pelo navegador. |

No app do front (Vue), a variável `VITE_API_URL` aponta para a URL da API.

Para gerar uma `SECRET_KEY`: `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`.

- API publicada: <https://api-cooff.class.fabricadesoftware.ifc.edu.br> (documentação em `/api/swagger/`)
- Front publicado: <https://co-off.class.fabricadesoftware.ifc.edu.br>
- Usuário de teste (conta comum, sem permissão de escrita no catálogo): `teste@teste` / `teste123`

## 10. O que mudou

Esta API foi refatorada para a entrega final: autenticação JWT no lugar do login antigo, rotas no plural, migrations limpas, compra do usuário autenticado, regra de estoque com transação, consultas com filtro, busca, ordenação e paginação, e validações de cadastro. O comparativo completo, linha a linha, com exemplos de requisição e resposta, está em **[docs/ANTES-DEPOIS.md](docs/ANTES-DEPOIS.md)**, e as evidências em `docs/evidencias/`.

## 11. Checklist da Parte 8

| Requisito | Situação | Onde ver |
|---|---|---|
| API REST com CRUD completo | Feito | Seção 5. Produtos, categorias, ingredientes e compras. |
| Persistência em banco de dados | Feito | SQLite no desenvolvimento e PostgreSQL em produção (`DATABASE_URL`). Migrations em `core/migrations/`. |
| Validação e regra de negócio | Feito | Seção 2. Finalizar compra com controle de estoque e transação, e validações de cadastro. `core/tests/` (50 testes). |
| Filtro, busca, ordenação e paginação | Feito | Seção 6. |
| Apresentação | A fazer | Roteiro e comparativo em [docs/ANTES-DEPOIS.md](docs/ANTES-DEPOIS.md). |
| Front-end (opcional) | Feito | Repositório `Co-Off-Vue`: loja e administração. |
| 3 ou mais models (opcional) | Feito | `User`, `Categoria`, `Ingrediente`, `Produto`, `Compra` e `ItensCompra`. Diagrama em [docs/diagrama-models.md](docs/diagrama-models.md). |
| Publicação (opcional) | Em andamento | URLs no topo deste README. Conferir que a API responde antes da apresentação. |
| Autenticação (opcional) | Feito | Seção 4. JWT com SimpleJWT. |
| README e documentação | Feito | Este arquivo, o Swagger em `/api/swagger/` e o `docs/`. |

