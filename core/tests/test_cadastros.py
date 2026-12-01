from decimal import Decimal

from rest_framework.test import APITestCase

from core.models import Categoria, Compra, Ingrediente, ItensCompra, Produto, User

PRODUTOS = "/api/produtos/"
CATEGORIAS = "/api/categorias/"
INGREDIENTES = "/api/ingredientes/"
INEXISTENTE = 999999


class CadastroBaseTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("admin@coff.com", "senha12345")
        cls.comum = User.objects.create_user("comum@coff.com", "senha12345", name="Comum")
        cls.cafe_cat = Categoria.objects.create(descricao="Café")
        cls.leite = Ingrediente.objects.create(descricao="Leite")

    def setUp(self):
        self.client.force_authenticate(self.admin)

    def produto_valido(self, **extra):
        dados = {
            "nome": "Cappuccino",
            "descricao": "Café com leite",
            "preco": "10.50",
            "quantidade": 8,
            "categorias": [self.cafe_cat.id],
            "ingredientes": [self.leite.id],
        }
        dados.update(extra)
        return dados

    def criar_produto(self, **extra):
        resposta = self.client.post(PRODUTOS, self.produto_valido(**extra), format="json")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        return Produto.objects.get(pk=resposta.data["id"])


class ProdutoCadastroTest(CadastroBaseTest):
    def test_cadastro_valido(self):
        resposta = self.client.post(PRODUTOS, self.produto_valido(), format="json")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["nome"], "Cappuccino")
        self.assertEqual(resposta.data["categorias"], [self.cafe_cat.id])

    def test_nome_e_cortado_nas_pontas(self):
        produto = self.criar_produto(nome="  Mocha  ")
        self.assertEqual(produto.nome, "Mocha")

    def test_nome_obrigatorio(self):
        dados = self.produto_valido()
        del dados["nome"]
        resposta = self.client.post(PRODUTOS, dados, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("nome", resposta.data)

    def test_nome_com_menos_de_tres_caracteres(self):
        for nome in ("ab", "  a  ", "   "):
            with self.subTest(nome=nome):
                resposta = self.client.post(PRODUTOS, self.produto_valido(nome=nome), format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("nome", resposta.data)

    def test_nome_unico_sem_diferenciar_maiusculas(self):
        self.criar_produto(nome="Espresso")
        for nome in ("espresso", "ESPRESSO", " Espresso "):
            with self.subTest(nome=nome):
                resposta = self.client.post(PRODUTOS, self.produto_valido(nome=nome), format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("Já existe", str(resposta.data["nome"]))

    def test_preco_deve_ser_maior_que_zero(self):
        for preco in ("0", "0.00", "-5"):
            with self.subTest(preco=preco):
                resposta = self.client.post(PRODUTOS, self.produto_valido(preco=preco), format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("preco", resposta.data)

    def test_preco_obrigatorio(self):
        dados = self.produto_valido()
        del dados["preco"]
        resposta = self.client.post(PRODUTOS, dados, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("preco", resposta.data)

    def test_quantidade_nao_pode_ser_negativa(self):
        resposta = self.client.post(PRODUTOS, self.produto_valido(quantidade=-1), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("quantidade", resposta.data)

    def test_quantidade_zero_e_valida_e_e_o_padrao(self):
        self.assertEqual(self.criar_produto(nome="Zerado", quantidade=0).quantidade, 0)
        dados = self.produto_valido(nome="Sem estoque informado")
        del dados["quantidade"]
        self.assertEqual(self.client.post(PRODUTOS, dados, format="json").data["quantidade"], 0)

    def test_categoria_inexistente(self):
        resposta = self.client.post(PRODUTOS, self.produto_valido(categorias=[INEXISTENTE]), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("categoria", str(resposta.data["categorias"]).lower())
        self.assertIn(str(INEXISTENTE), str(resposta.data["categorias"]))

    def test_ingrediente_inexistente(self):
        resposta = self.client.post(PRODUTOS, self.produto_valido(ingredientes=[INEXISTENTE]), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("ingrediente", str(resposta.data["ingredientes"]).lower())

    def test_erros_vem_por_campo(self):
        resposta = self.client.post(PRODUTOS, {"nome": "ab", "preco": "-1", "quantidade": -2}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertTrue({"nome", "descricao", "preco", "quantidade"} <= set(resposta.data))
        for mensagens in resposta.data.values():
            self.assertIsInstance(mensagens, list)

    def test_id_inexistente_da_404(self):
        url = f"{PRODUTOS}{INEXISTENTE}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.put(url, self.produto_valido(), format="json").status_code, 404)
        self.assertEqual(self.client.patch(url, {"nome": "Novo nome"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_put_completo_atualiza_e_aceita_o_proprio_nome(self):
        produto = self.criar_produto()
        resposta = self.client.put(
            f"{PRODUTOS}{produto.id}/", self.produto_valido(preco="12.00", quantidade=3), format="json"
        )
        self.assertEqual(resposta.status_code, 200, resposta.data)
        produto.refresh_from_db()
        self.assertEqual((produto.preco, produto.quantidade), (Decimal("12.00"), 3))

    def test_put_com_corpo_incompleto_da_400(self):
        produto = self.criar_produto()
        resposta = self.client.put(f"{PRODUTOS}{produto.id}/", {"nome": "Só o nome"}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertTrue({"descricao", "preco"} <= set(resposta.data))

    def test_patch_aceita_corpo_parcial_e_valida(self):
        produto = self.criar_produto()
        self.assertEqual(self.client.patch(f"{PRODUTOS}{produto.id}/", {"preco": "9.99"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(f"{PRODUTOS}{produto.id}/", {"preco": "0"}, format="json").status_code, 400)

    def test_nao_exclui_produto_que_esta_em_compra(self):
        produto = self.criar_produto()
        compra = Compra.objects.create(usuario=self.comum)
        ItensCompra.objects.create(compra=compra, produto=produto, quantidade=1)
        resposta = self.client.delete(f"{PRODUTOS}{produto.id}/")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("compras", resposta.data["detail"])
        self.assertTrue(Produto.objects.filter(pk=produto.pk).exists())

    def test_exclui_produto_sem_compras(self):
        produto = self.criar_produto()
        self.assertEqual(self.client.delete(f"{PRODUTOS}{produto.id}/").status_code, 204)

    def test_permissoes(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(PRODUTOS).status_code, 200)
        self.assertEqual(self.client.post(PRODUTOS, self.produto_valido(), format="json").status_code, 401)
        self.client.force_authenticate(self.comum)
        self.assertEqual(self.client.post(PRODUTOS, self.produto_valido(), format="json").status_code, 403)


class DescricaoCadastroTest(CadastroBaseTest):
    """Categoria e ingrediente têm as mesmas regras para `descricao`."""

    RECURSOS = (
        ("categoria", CATEGORIAS, Categoria, "Café"),
        ("ingrediente", INGREDIENTES, Ingrediente, "Leite"),
    )

    def test_cadastro_valido(self):
        for nome, url, _, _ in self.RECURSOS:
            with self.subTest(recurso=nome):
                resposta = self.client.post(url, {"descricao": "  Novo item  "}, format="json")
                self.assertEqual(resposta.status_code, 201)
                self.assertEqual(resposta.data["descricao"], "Novo item")

    def test_descricao_obrigatoria(self):
        for nome, url, _, _ in self.RECURSOS:
            for corpo in ({}, {"descricao": ""}, {"descricao": "   "}, {"descricao": None}):
                with self.subTest(recurso=nome, corpo=corpo):
                    resposta = self.client.post(url, corpo, format="json")
                    self.assertEqual(resposta.status_code, 400)
                    self.assertIn("descricao", resposta.data)

    def test_descricao_unica_sem_diferenciar_maiusculas(self):
        for nome, url, _, existente in self.RECURSOS:
            for variacao in (existente.upper(), existente.lower(), f"  {existente}  "):
                with self.subTest(recurso=nome, descricao=variacao):
                    resposta = self.client.post(url, {"descricao": variacao}, format="json")
                    self.assertEqual(resposta.status_code, 400)
                    self.assertIn("Já existe", str(resposta.data["descricao"]))

    def test_atualizar_mantendo_a_propria_descricao_e_valido(self):
        for nome, url, modelo, existente in self.RECURSOS:
            with self.subTest(recurso=nome):
                objeto = modelo.objects.get(descricao=existente)
                resposta = self.client.put(f"{url}{objeto.id}/", {"descricao": existente}, format="json")
                self.assertEqual(resposta.status_code, 200, resposta.data)

    def test_atualizar_para_descricao_de_outro_da_400(self):
        Categoria.objects.create(descricao="Chá")
        Ingrediente.objects.create(descricao="Açúcar")
        casos = ((CATEGORIAS, Categoria, "Chá"), (INGREDIENTES, Ingrediente, "Açúcar"))
        for url, modelo, outro in casos:
            with self.subTest(url=url):
                objeto = modelo.objects.exclude(descricao=outro).first()
                resposta = self.client.put(f"{url}{objeto.id}/", {"descricao": outro}, format="json")
                self.assertEqual(resposta.status_code, 400)

    def test_id_inexistente_da_404(self):
        for nome, url, _, _ in self.RECURSOS:
            with self.subTest(recurso=nome):
                self.assertEqual(self.client.get(f"{url}{INEXISTENTE}/").status_code, 404)
                self.assertEqual(self.client.put(f"{url}{INEXISTENTE}/", {"descricao": "X"}, format="json").status_code, 404)
                self.assertEqual(self.client.delete(f"{url}{INEXISTENTE}/").status_code, 404)

    def test_put_com_corpo_incompleto_da_400(self):
        for nome, url, modelo, existente in self.RECURSOS:
            with self.subTest(recurso=nome):
                objeto = modelo.objects.get(descricao=existente)
                self.assertEqual(self.client.put(f"{url}{objeto.id}/", {}, format="json").status_code, 400)

    def test_nao_exclui_quando_esta_em_uso_por_produto(self):
        produto = Produto.objects.create(nome="Latte", descricao="x", preco=Decimal("8.00"))
        produto.categorias.add(self.cafe_cat)
        produto.ingredientes.add(self.leite)
        for nome, url, modelo, existente in self.RECURSOS:
            with self.subTest(recurso=nome):
                objeto = modelo.objects.get(descricao=existente)
                resposta = self.client.delete(f"{url}{objeto.id}/")
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("em uso", resposta.data["detail"])
                self.assertTrue(modelo.objects.filter(pk=objeto.pk).exists())

    def test_exclui_quando_nao_esta_em_uso(self):
        for nome, url, modelo, _ in self.RECURSOS:
            with self.subTest(recurso=nome):
                objeto = modelo.objects.create(descricao="Sem uso")
                self.assertEqual(self.client.delete(f"{url}{objeto.id}/").status_code, 204)

    def test_pode_excluir_depois_de_liberar_o_uso(self):
        produto = Produto.objects.create(nome="Latte", descricao="x", preco=Decimal("8.00"))
        produto.categorias.add(self.cafe_cat)
        self.assertEqual(self.client.delete(f"{CATEGORIAS}{self.cafe_cat.id}/").status_code, 400)
        produto.categorias.clear()
        self.assertEqual(self.client.delete(f"{CATEGORIAS}{self.cafe_cat.id}/").status_code, 204)

    def test_status_do_ingrediente_deve_ser_valido(self):
        resposta = self.client.post(INGREDIENTES, {"descricao": "Canela", "status": 99}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("status", resposta.data)
