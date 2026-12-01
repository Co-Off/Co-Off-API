#!/usr/bin/env bash
# Roteiro de testes da Co-Off API.
#
# Uso:
#   VERSAO=antes  EMAIL=... SENHA=... ./roteiro-testes.sh   # API antiga (v1-antes)
#   VERSAO=depois EMAIL=... SENHA=... BASE_URL=https://... ./roteiro-testes.sh
#
# Variáveis:
#   BASE_URL  endereço da API (padrão: http://localhost:19003)
#   VERSAO    antes | depois (muda rotas e forma de autenticação)
#   EMAIL     e-mail de um usuário existente
#   SENHA     senha desse usuário
#
# Cada requisição imprime o comando, o status HTTP e o corpo da resposta.
# Para guardar a saída: ./roteiro-testes.sh | tee ../evidencias/antes/saida.txt

BASE_URL="${BASE_URL:-http://localhost:19003}"
VERSAO="${VERSAO:-depois}"
EMAIL="${EMAIL:?defina EMAIL}"
SENHA="${SENHA:?defina SENHA}"

if [ "$VERSAO" = "antes" ]; then
  P_PRODUTOS="produto"
  P_INGREDIENTES="ingrediente"
  AUTH_HEADER="Authorization: Token ${EMAIL}:${SENHA}"
else
  P_PRODUTOS="produtos"
  P_INGREDIENTES="ingredientes"
  AUTH_HEADER=""
fi
P_CATEGORIAS="categorias"
P_COMPRAS="compras"

# Faz uma requisição, mostra status e corpo; deixa o corpo em $CORPO.
req() {
  local metodo="$1" caminho="$2" corpo="${3:-}"
  local url="${BASE_URL}${caminho}"
  local args=(-s -o /tmp/coff_corpo.txt -w '%{http_code}' -X "$metodo" "$url" -H 'Content-Type: application/json')
  [ -n "$AUTH_HEADER" ] && args+=(-H "$AUTH_HEADER")
  [ -n "$corpo" ] && args+=(-d "$corpo")
  echo
  echo "### $metodo $caminho ${corpo:+ $corpo}"
  STATUS=$(curl "${args[@]}")
  CORPO=$(cat /tmp/coff_corpo.txt)
  echo "HTTP $STATUS"
  echo "$CORPO" | head -c 1500
  echo
}

# Extrai o primeiro "id" numérico de um JSON.
pega_id() { echo "$1" | sed -n 's/.*"id": *\([0-9]\+\).*/\1/p' | head -1; }

# --- Autenticação (só na versão nova) ---
if [ "$VERSAO" != "antes" ]; then
  req POST /api/token/ "{\"email\":\"$EMAIL\",\"password\":\"$SENHA\"}"
  TOKEN=$(echo "$CORPO" | sed -n 's/.*"access": *"\([^"]*\)".*/\1/p')
  AUTH_HEADER="Authorization: Bearer ${TOKEN}"
  req GET /api/usuarios/me/
fi

# --- Categorias ---
req POST "/api/${P_CATEGORIAS}/" '{"descricao":"Cafes Teste"}'
CAT_ID=$(pega_id "$CORPO")
req GET  "/api/${P_CATEGORIAS}/"
req GET  "/api/${P_CATEGORIAS}/${CAT_ID}/"
req PUT  "/api/${P_CATEGORIAS}/${CAT_ID}/" '{"descricao":"Cafes Teste (editado)"}'

# --- Ingredientes ---
req POST "/api/${P_INGREDIENTES}/" '{"descricao":"Grao Teste","status":1}'
ING_ID=$(pega_id "$CORPO")
req GET  "/api/${P_INGREDIENTES}/"
req GET  "/api/${P_INGREDIENTES}/${ING_ID}/"
req PUT  "/api/${P_INGREDIENTES}/${ING_ID}/" '{"descricao":"Grao Teste (editado)","status":2}'

# --- Produtos ---
if [ "$VERSAO" = "antes" ]; then CAMPO_CAT="categoria"; else CAMPO_CAT="categorias"; fi
req POST "/api/${P_PRODUTOS}/" "{\"nome\":\"Cafe Teste\",\"descricao\":\"Cafe para teste\",\"preco\":\"12.50\",\"quantidade\":10,\"${CAMPO_CAT}\":[${CAT_ID}],\"ingredientes\":[${ING_ID}]}"
PROD_ID=$(pega_id "$CORPO")
req GET  "/api/${P_PRODUTOS}/"
req GET  "/api/${P_PRODUTOS}/${PROD_ID}/"
req PUT  "/api/${P_PRODUTOS}/${PROD_ID}/" "{\"nome\":\"Cafe Teste\",\"descricao\":\"Editado\",\"preco\":\"13.00\",\"quantidade\":10,\"${CAMPO_CAT}\":[${CAT_ID}],\"ingredientes\":[${ING_ID}]}"

# --- Consultas: busca, ordenação e paginação ---
req GET "/api/${P_PRODUTOS}/?search=cafe"
req GET "/api/${P_PRODUTOS}/?ordering=-preco"
req GET "/api/${P_PRODUTOS}/?page=1&page_size=5"
req GET "/api/${P_PRODUTOS}/?search=cafe&ordering=-preco&page=1&page_size=5"
req GET "/api/${P_PRODUTOS}/?page=0"
req GET "/api/${P_PRODUTOS}/?page_size=400"

# --- Compras ---
# 1) Compra com estoque suficiente (o corpo não envia "usuario": ele vem do token)
req POST "/api/${P_COMPRAS}/" "{\"itens\":[{\"produto\":${PROD_ID},\"quantidade\":2}]}"
COMPRA_ID=$(pega_id "$CORPO")
req GET  "/api/${P_COMPRAS}/"
req GET  "/api/${P_COMPRAS}/${COMPRA_ID}/"
req PUT  "/api/${P_COMPRAS}/${COMPRA_ID}/" "{\"itens\":[{\"produto\":${PROD_ID},\"quantidade\":3}]}"
req GET  "/api/${P_COMPRAS}/${COMPRA_ID}/"

# 2) Finalizar
req POST "/api/${P_COMPRAS}/${COMPRA_ID}/finalizar/"
req GET  "/api/${P_PRODUTOS}/${PROD_ID}/"
# Finalizar de novo (deve recusar)
req POST "/api/${P_COMPRAS}/${COMPRA_ID}/finalizar/"

# 3) Compra com estoque insuficiente
req POST "/api/${P_COMPRAS}/" "{\"itens\":[{\"produto\":${PROD_ID},\"quantidade\":9999}]}"
COMPRA2_ID=$(pega_id "$CORPO")
req POST "/api/${P_COMPRAS}/${COMPRA2_ID}/finalizar/"
req GET  "/api/${P_PRODUTOS}/${PROD_ID}/"

# 4) Relatório de vendas do mês
req GET "/api/${P_COMPRAS}/relatorio_vendas_mes/"

# --- Limpeza dos dados criados pelo roteiro ---
[ -n "$COMPRA2_ID" ] && req DELETE "/api/${P_COMPRAS}/${COMPRA2_ID}/"
req DELETE "/api/${P_PRODUTOS}/${PROD_ID}/"
req DELETE "/api/${P_INGREDIENTES}/${ING_ID}/"
req DELETE "/api/${P_CATEGORIAS}/${CAT_ID}/"
req GET    "/api/${P_PRODUTOS}/${PROD_ID}/"   # 404 esperado
