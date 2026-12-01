from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import Compra, Ingrediente, ItensCompra, Produto, User

URL = "/api/compras/"


def item(produto, quantidade):
    return {"produto": produto.id, "quantidade": quantidade}


class CompraBaseTest(APITestCase):
    """Cria dois usuários e dois produtos: café (5 em estoque) e bolo (2 em estoque)."""

    @classmethod
    def setUpTestData(cls):
        cls.ana = User.objects.create_user("ana@coff.com", "senha12345", name="Ana")
        cls.beto = User.objects.create_user("beto@coff.com", "senha12345", name="Beto")
        cls.cafe = Produto.objects.create(nome="Café", descricao="Coado", preco=Decimal("10.00"), quantidade=5)
        cls.bolo = Produto.objects.create(nome="Bolo", descricao="Cenoura", preco=Decimal("4.50"), quantidade=2)

    def setUp(self):
        self.client.force_authenticate(self.ana)

    def criar_compra(self, *itens):
        resposta = self.client.post(URL, {"itens": list(itens)}, format="json")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        return resposta.data["id"]

    def estoque(self, produto):
        produto.refresh_from_db()
        return produto.quantidade


class CriarCompraTest(CompraBaseTest):
    def test_usuario_e_preco_vem_do_servidor(self):
        resposta = self.client.post(
            URL,
            {"usuario": self.beto.id, "itens": [{**item(self.cafe, 2), "preco": "0.01"}]},
            format="json",
        )
        self.assertEqual(resposta.status_code, 201)
        compra = Compra.objects.get(pk=resposta.data["id"])
        self.assertEqual(compra.usuario, self.ana)
        self.assertEqual(compra.itens.get().preco, Decimal("10.00"))
        self.assertEqual(resposta.data["total"], "20.00")

    def test_preco_do_item_nao_muda_quando_o_produto_muda(self):
        compra_id = self.criar_compra(item(self.cafe, 1))
        self.cafe.preco = Decimal("99.00")
        self.cafe.save()
        self.assertEqual(Compra.objects.get(pk=compra_id).total, Decimal("10.00"))

    def test_exige_autenticacao(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.client.post(URL, {"itens": [item(self.cafe, 1)]}, format="json").status_code, 401)

    def test_quantidade_deve_ser_pelo_menos_um(self):
        for quantidade in (0, -3):
            resposta = self.client.post(URL, {"itens": [item(self.cafe, quantidade)]}, format="json")
            self.assertEqual(resposta.status_code, 400)
        self.assertEqual(Compra.objects.count(), 0)

    def test_nao_aceita_o_mesmo_produto_duas_vezes(self):
        resposta = self.client.post(URL, {"itens": [item(self.cafe, 1), item(self.cafe, 2)]}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("itens", resposta.data)

    def test_nao_aceita_compra_sem_itens(self):
        self.assertEqual(self.client.post(URL, {"itens": []}, format="json").status_code, 400)

    def test_produto_com_ingrediente_em_falta_nao_entra_na_compra(self):
        leite = Ingrediente.objects.create(descricao="Leite", status=Ingrediente.StatusIngrediente.EM_FALTA)
        latte = Produto.objects.create(nome="Latte", descricao="Com leite", preco=Decimal("8.00"), quantidade=9)
        latte.ingredientes.add(leite)
        resposta = self.client.post(URL, {"itens": [item(latte, 1)]}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("Leite", str(resposta.data))

        leite.status = Ingrediente.StatusIngrediente.EM_ESTOQUE
        leite.save()
        self.assertEqual(self.client.post(URL, {"itens": [item(latte, 1)]}, format="json").status_code, 201)


class IsolamentoEEdicaoTest(CompraBaseTest):
    def test_usuario_so_ve_as_proprias_compras(self):
        compra_id = self.criar_compra(item(self.cafe, 1))
        self.client.force_authenticate(self.beto)
        self.assertEqual(self.client.get(URL).data["results"], [])
        self.assertEqual(self.client.get(f"{URL}{compra_id}/").status_code, 404)
        self.assertEqual(self.client.delete(f"{URL}{compra_id}/").status_code, 404)
        self.assertEqual(self.client.post(f"{URL}{compra_id}/finalizar/").status_code, 404)

    def test_administrador_ve_todas_e_nao_muda_o_dono(self):
        compra_id = self.criar_compra(item(self.cafe, 1))
        grupo = Group.objects.get_or_create(name="administradores")[0]
        self.beto.groups.add(grupo)
        self.client.force_authenticate(self.beto)
        self.assertEqual(len(self.client.get(URL).data["results"]), 1)
        resposta = self.client.put(f"{URL}{compra_id}/", {"itens": [item(self.bolo, 1)]}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Compra.objects.get(pk=compra_id).usuario, self.ana)

    def test_put_substitui_todos_os_itens(self):
        compra_id = self.criar_compra(item(self.cafe, 1), item(self.bolo, 1))
        resposta = self.client.put(f"{URL}{compra_id}/", {"itens": [item(self.bolo, 2)]}, format="json")
        self.assertEqual(resposta.status_code, 200)
        itens = ItensCompra.objects.filter(compra_id=compra_id)
        self.assertEqual([(i.produto, i.quantidade) for i in itens], [(self.bolo, 2)])
        self.assertEqual(resposta.data["total"], "9.00")

    def test_put_sem_itens_e_recusado(self):
        compra_id = self.criar_compra(item(self.cafe, 1))
        self.assertEqual(self.client.put(f"{URL}{compra_id}/", {}, format="json").status_code, 400)


class FinalizarCompraTest(CompraBaseTest):
    def test_estoque_suficiente_baixa_o_estoque_de_todos_os_itens(self):
        compra_id = self.criar_compra(item(self.cafe, 2), item(self.bolo, 2))
        resposta = self.client.post(f"{URL}{compra_id}/finalizar/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["compra"]["status"], "Realizado")
        self.assertEqual(resposta.data["compra"]["total"], "29.00")
        self.assertEqual(self.estoque(self.cafe), 3)
        self.assertEqual(self.estoque(self.bolo), 0)
        self.assertEqual(Compra.objects.get(pk=compra_id).status, Compra.StatusCompra.REALIZADO)

    def test_estoque_insuficiente_nao_altera_nada(self):
        # O café tem estoque, mas o bolo não: o café também não pode ser baixado.
        compra_id = self.criar_compra(item(self.cafe, 2), item(self.bolo, 3))
        resposta = self.client.post(f"{URL}{compra_id}/finalizar/")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(
            resposta.json(),
            {"detail": "Estoque insuficiente", "produto": "Bolo", "disponivel": 2, "solicitado": 3},
        )
        self.assertEqual(self.estoque(self.cafe), 5)
        self.assertEqual(self.estoque(self.bolo), 2)
        self.assertEqual(Compra.objects.get(pk=compra_id).status, Compra.StatusCompra.CARRINHO)

    def test_falha_no_meio_da_finalizacao_desfaz_a_baixa_de_estoque(self):
        compra_id = self.criar_compra(item(self.cafe, 2), item(self.bolo, 1))
        # Simula um erro depois que o estoque já foi baixado: tudo precisa voltar ao que era.
        with mock.patch.object(Compra, "save", side_effect=RuntimeError("falha simulada")):
            with self.assertRaises(RuntimeError):
                self.client.post(f"{URL}{compra_id}/finalizar/")
        self.assertEqual(self.estoque(self.cafe), 5)
        self.assertEqual(self.estoque(self.bolo), 2)
        self.assertEqual(Compra.objects.get(pk=compra_id).status, Compra.StatusCompra.CARRINHO)

    def test_pode_finalizar_depois_de_ajustar_a_quantidade(self):
        compra_id = self.criar_compra(item(self.bolo, 3))
        self.assertEqual(self.client.post(f"{URL}{compra_id}/finalizar/").status_code, 400)
        self.client.put(f"{URL}{compra_id}/", {"itens": [item(self.bolo, 2)]}, format="json")
        self.assertEqual(self.client.post(f"{URL}{compra_id}/finalizar/").status_code, 200)
        self.assertEqual(self.estoque(self.bolo), 0)

    def test_finalizar_duas_vezes_baixa_o_estoque_uma_vez_so(self):
        compra_id = self.criar_compra(item(self.cafe, 2))
        self.assertEqual(self.client.post(f"{URL}{compra_id}/finalizar/").status_code, 200)
        segunda = self.client.post(f"{URL}{compra_id}/finalizar/")
        self.assertEqual(segunda.status_code, 400)
        self.assertEqual(self.estoque(self.cafe), 3)

    def test_compra_finalizada_nao_pode_ser_editada_nem_apagada(self):
        compra_id = self.criar_compra(item(self.cafe, 1))
        self.client.post(f"{URL}{compra_id}/finalizar/")
        novo = {"itens": [item(self.cafe, 4)]}
        self.assertEqual(self.client.put(f"{URL}{compra_id}/", novo, format="json").status_code, 400)
        self.assertEqual(self.client.patch(f"{URL}{compra_id}/", novo, format="json").status_code, 400)
        self.assertEqual(self.client.delete(f"{URL}{compra_id}/").status_code, 400)
        self.assertEqual(ItensCompra.objects.get(compra_id=compra_id).quantidade, 1)
        self.assertTrue(Compra.objects.filter(pk=compra_id).exists())


class RelatorioVendasTest(CompraBaseTest):
    URL_RELATORIO = f"{URL}relatorio_vendas_mes/"

    def test_soma_so_compras_finalizadas_do_mes(self):
        finalizada = self.criar_compra(item(self.cafe, 2), item(self.bolo, 1))
        self.client.post(f"{URL}{finalizada}/finalizar/")
        self.criar_compra(item(self.cafe, 1))  # continua no carrinho: não conta

        antiga = self.criar_compra(item(self.cafe, 1))
        self.client.post(f"{URL}{antiga}/finalizar/")
        Compra.objects.filter(pk=antiga).update(data=timezone.now() - timedelta(days=40))  # mês passado: não conta

        resposta = self.client.get(self.URL_RELATORIO)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["quantidade_vendas"], 1)
        self.assertEqual(resposta.data["total_vendas"], "24.50")

    def test_sem_vendas_retorna_zero(self):
        resposta = self.client.get(self.URL_RELATORIO)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["total_vendas"], "0.00")
        self.assertEqual(resposta.data["quantidade_vendas"], 0)

    def test_usuario_comum_ve_apenas_as_proprias_vendas(self):
        compra_id = self.criar_compra(item(self.cafe, 1))
        self.client.post(f"{URL}{compra_id}/finalizar/")
        self.client.force_authenticate(self.beto)
        self.assertEqual(self.client.get(self.URL_RELATORIO).data["total_vendas"], "0.00")
