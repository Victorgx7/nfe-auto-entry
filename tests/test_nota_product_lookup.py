import unittest
from unittest.mock import Mock

from playwright.sync_api import TimeoutError as PlaywrightTimeout

from src.browser.automation import buscar_produto_por_descricao


class NotaProductLookupTests(unittest.TestCase):
    def setUp(self):
        self.campo_produto = Mock()
        self.opcao_produto = Mock()
        self.page = Mock()
        self.page.get_by_role.side_effect = [
            self.campo_produto,
            Mock(filter=Mock(return_value=Mock(first=self.opcao_produto))),
        ]
        self.produto = {
            "codigo": "100",
            "ean": "7891234567890",
            "nome": "Produto de exemplo",
        }

    def test_searches_and_selects_product_by_description(self):
        encontrado = buscar_produto_por_descricao(
            self.page,
            self.produto,
        )

        self.assertTrue(encontrado)
        self.campo_produto.fill.assert_called_once_with(
            "Produto de exemplo"
        )
        self.page.get_by_role.assert_any_call(
            "combobox",
            name="Produto",
        )
        self.page.get_by_role.assert_any_call("option")
        self.opcao_produto.wait_for.assert_called_once_with(
            state="visible",
            timeout=5000,
        )
        self.opcao_produto.click.assert_called_once_with()
        self.page.locator.assert_not_called()

    def test_requests_manual_selection_when_description_is_not_found(self):
        self.opcao_produto.wait_for.side_effect = PlaywrightTimeout(
            "not found"
        )
        selecionar_manualmente = Mock()

        encontrado = buscar_produto_por_descricao(
            self.page,
            self.produto,
            aguardar_selecao_manual=selecionar_manualmente,
        )

        self.assertFalse(encontrado)
        selecionar_manualmente.assert_called_once_with(self.produto)
        self.campo_produto.fill.assert_called_once_with(
            "Produto de exemplo"
        )

    def test_raises_when_description_is_not_found_without_manual_handler(self):
        self.opcao_produto.wait_for.side_effect = PlaywrightTimeout(
            "not found"
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Produto nao encontrado automaticamente",
        ):
            buscar_produto_por_descricao(self.page, self.produto)


if __name__ == "__main__":
    unittest.main()
