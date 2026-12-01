# Co-Off API — Comparativo ANTES × DEPOIS

Linha de base: tag `v1-antes`. Qualquer comparação pode ser feita com `git diff v1-antes..main`.

A coluna **Depois** é preenchida ao final de cada task, com o hash do commit e um exemplo de requisição/resposta.

| Requisito (Parte 8) | Antes (v1-antes) | Depois | Commit | Como demonstrar |
|---|---|---|---|---|
| Autenticação | `core/authentication.py` com `TokenAuthentication` próprio: `Authorization: Token email:senha` em toda requisição (a senha trafega a cada chamada) | `JWTAuthentication` (SimpleJWT) com `Authorization: Bearer <access>`; `core/authentication.py` removido. A senha só trafega no login | `f218228` | Swagger: `POST /api/token/` → **Authorize** → `GET /api/usuarios/me/` (200); sem token, 401 |
| Login antigo | `User.passage_id` obrigatório e único; os fronts usam `@passageidentity/*` (serviço descontinuado) | Campo `passage_id` removido do model `User` (migration `0024`); login por e-mail e senha em `/api/token/` | `f218228` | `POST /api/registro/` e depois `POST /api/token/` com o mesmo e-mail e senha |
| SimpleJWT | Instalado, mas `/token/` está fora do prefixo `/api/`, não está em `DEFAULT_AUTHENTICATION_CLASSES` e não há `verify` nem `registro` | `/api/token/`, `/api/token/refresh/` e `/api/token/verify/` em `/api/`; cadastro público em `/api/registro/`; esquema Bearer no Swagger com o token lembrado entre recargas | `f218228`, `2d87f19` | Swagger: botão **Authorize**; `/token/` antigo responde 404 |
| Segredos | `settings.py` usa como padrão uma URL do Postgres com senha, que fica exposta no Git | `DATABASES` usa `dj_database_url.config(default="sqlite:///db.sqlite3")`; sem credencial no código, e a `DATABASE_URL` vem do `.env` (modelo em `.env.exemplo`) | `39b32c0`, `8d00a1d` | `git grep postgres:// app/settings.py` não encontra nada |
| Repositório | `db.sqlite3` e `dump.json` (com usuário e sessão) versionados | `db.sqlite3` fora do Git e no `.gitignore`; `dump.json` regerado só com catálogo (19 categorias, 15 ingredientes, 40 produtos e 38 imagens), sem usuário nem sessão | `53de69d`, `dee1dd3` | `git ls-files db.sqlite3` vazio; `loaddata dump.json` em banco limpo instala 112 objetos |
| Configuração | `DEBUG = os.getenv("DEBUG", "False")` é string e sempre conta como verdadeiro; `print(DATABASES)` no settings | `DEBUG` booleano (`"True"`/`"1"` ligam, o resto desliga); `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` lidos do `.env`, separados por vírgula; `print` removido | `703e382` | `DEBUG=false` resulta em `settings.DEBUG == False`; sem `.env`, `ALLOWED_HOSTS` fica `['localhost', '127.0.0.1']` |
| Metadados | `pyproject.toml` fala em "livraria" e traz o nome do professor; Swagger com título `<PROJETO> API` | Projeto `co-off-api` com descrição da cafeteria e autor correto; Swagger com título "Co-Off API" e descrição real; `passage-identity` e suas dependências fora do `requirements.txt`; `build.sh` do Render removido | `cb76952`, `fe19947` | Abrir `/api/swagger/` e ver o título "Co-Off API" |
| Rotas | `produto` e `ingrediente` no singular, `categorias` e `compras` no plural, `users` em inglês | Todas no plural e em português: `/api/categorias/`, `/api/ingredientes/`, `/api/produtos/`, `/api/compras/`, `/api/usuarios/`. Campos em snake_case (`imagem`, `categorias`); `Compra.data`, `Compra.total` e `ItensCompra.preco` no model | `d7e0483` | Swagger: `/api/swagger/` lista só rotas no plural; `GET /api/produto/` antigo responde 404 |
| Migrations | 23 migrations com idas e voltas (`bebida`, `comida`, `isbn`...) | Uma `0001_initial` limpa mais a `0002_grupo_administradores` (dados): **23 → 2**. `makemigrations --check` sem pendências; `migrate` e `loaddata` funcionam em banco novo. Diagrama dos models em `docs/diagrama-models.md` | `6994cce`, `730a514` | `ls core/migrations`; `migrate` em banco vazio e `loaddata dump.json` (112 objetos) |
| `POST /api/compras/` | Responde **500** (`NOT NULL constraint failed: usuario_id`): usuário e itens são somente leitura no serializer | | | |
| `PUT /api/compras/{id}/` | Não atualiza os itens (falta `update()` aninhado) | | | |
| `POST /api/compras/{id}/finalizar/` | Usa `produto.titulo` (campo inexistente) e faz `return` dentro do `atomic()`: 500 quando falta estoque e sem rollback | | | |
| `GET /api/compras/relatorio_vendas_mes/` | Responde **500**: `timezone` não importado; usa `compra.total` e `compra.data`, que não existem | | | |
| Produto | `capa_attachment_key` com `source="imagem_do_produto"`, mas o campo é `imagemDoProduto`; `ProdutoDetailSerializer` com o `Meta` fora da classe (upload de imagem quebra) | | | |
| Usuário | `UserSerializer` com `fields="__all__"` devolve o hash da senha | `UserSerializer` com campos explícitos: senha só de escrita e sem hash, `is_superuser`, grupos ou permissões. Rota `/api/usuarios/` com `me`; usuário comum só vê o próprio cadastro | `2d87f19` | `GET /api/usuarios/me/` não traz `password`; `GET /api/usuarios/2/` de outro usuário dá 404 |
| Consultas | Só `DjangoFilterBackend`, sem campos; `?search` e `?ordering` são ignorados; paginação padrão com `PAGE_SIZE=100` | | | |
| Permissões | Tudo `IsAuthenticated`, inclusive listar produtos (não há endpoint público) | `DjangoModelPermissionsOrAnonReadOnly`: leitura pública e escrita só com token e permissão. Compras ainda ficam restritas na T04 | `f218228` | `GET /api/categorias/` sem token (200); `POST` sem token (401) e sem permissão (403) |
| Validação | Sem validações de cadastro (nome, preço, quantidade); categoria/ingrediente em uso podem ser apagados | | | |
| Documentação | `README.md` vazio | | | |
| Front | Dois repositórios (`Co-Off-Vue` e `Co-Off-ADM-Vue`), URL da API fixa, login pelo Passage | | | |
| Deploy | `build.sh` para o Render e restos do Dokku antigo | | | |
