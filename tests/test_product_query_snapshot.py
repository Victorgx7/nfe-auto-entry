import unittest
from threading import Event
from unittest.mock import Mock, patch

from src.browser.automation import consultar_produto_na_lista


class ProductQuerySnapshotTests(unittest.TestCase):
    def setUp(self):
        self.campo_busca = Mock()
        self.linhas = Mock()
        self.page = Mock()
        self.page.locator.return_value = self.linhas
        self.botao_pesquisa = Mock()
        self.botao_pesquisa.count.return_value = 0
        self.page.get_by_role.return_value = self.botao_pesquisa

    def test_detects_matching_product_in_snapshot_with_duplicate_rows(self):
        self.linhas.evaluate_all.return_value = [
            f"Outro produto {indice}" for indice in range(10)
        ] + ["100 Produto igual", "100 Produto igual", "100 Produto igual"]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto igual",
            )

        self.assertTrue(encontrado)
        self.linhas.evaluate_all.assert_called_once()
        self.linhas.nth.assert_not_called()
        self.page.wait_for_timeout.assert_not_called()

    def test_stops_before_searching_when_cancelled_during_input(self):
        cancelamento = Event()
        self.campo_busca.fill.side_effect = lambda _termo, **_kwargs: (
            cancelamento.set()
        )

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto igual",
                stop_event=cancelamento,
            )

        self.assertFalse(encontrado)
        self.page.get_by_role.assert_not_called()
        self.linhas.evaluate_all.assert_not_called()


if __name__ == "__main__":
    unittest.main()
