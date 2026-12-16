import unittest
from threading import Event
from unittest.mock import Mock, patch

from src.browser.automation import consultar_produto_na_lista


class ProductQuerySnapshotTests(unittest.TestCase):
    def setUp(self):
        self.campo_busca = Mock()
        self.linhas = Mock()
        self.linhas.evaluate.return_value = 0
        self.dialogos = Mock()
        self.dialogos.count.return_value = 0
        self.page = Mock()
        self.page.locator.side_effect = lambda seletor: (
            self.dialogos
            if seletor.startswith(".cdk-overlay-container")
            else self.linhas
        )
        self.botao_pesquisa = Mock()
        self.botao_pesquisa.count.return_value = 0
        self.cabecalhos = Mock()
        self.cabecalhos.count.return_value = 0
        self.page.get_by_role.side_effect = lambda role, **_kwargs: (
            self.cabecalhos
            if role == "heading"
            else self.botao_pesquisa
        )

    def test_detects_matching_product_in_snapshot_with_duplicate_rows(self):
        self.linhas.evaluate_all.return_value = [
            [f"Outro produto {indice}"] for indice in range(10)
        ] + [
            ["100 Produto igual"],
            ["100 Produto igual"],
            ["100 Produto igual"],
        ]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto igual",
            )

        self.assertEqual(encontrado, 3)
        self.linhas.evaluate_all.assert_called_once()
        self.linhas.nth.assert_not_called()
        self.page.wait_for_timeout.assert_not_called()

    def test_does_not_match_a_partial_description(self):
        cancelamento = Event()
        self.linhas.evaluate_all.return_value = [["Produto igual premium"]]
        self.page.wait_for_timeout.side_effect = lambda _tempo: (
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

        self.assertEqual(encontrado, 0)

    def test_matches_description_ignoring_accents_and_case(self):
        self.linhas.evaluate_all.return_value = [["CAFÉ TORRADO"]]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Cafe torrado",
            )

        self.assertEqual(encontrado, 1)

    def test_counts_duplicates_when_gdoor_uses_unrecognized_row_elements(self):
        self.linhas.evaluate_all.return_value = []
        self.linhas.evaluate.return_value = 2

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto igual",
            )

        self.assertEqual(encontrado, 2)
        self.linhas.evaluate.assert_called_once()

    def test_registration_dialog_overrides_text_matching(self):
        self.cabecalhos.count.return_value = 1
        cabecalho = self.cabecalhos.nth.return_value
        cabecalho.is_visible.return_value = True
        cabecalho.inner_text.return_value = "Nada encontrado com Produto igual"
        dialog = Mock()
        dialog.is_visible.return_value = True
        dialog.inner_text.return_value = (
            "Deseja cadastrar o Produto igual?"
        )
        botao_cadastro = Mock()
        botao_cadastro.count.return_value = 1
        botao_cadastro.nth.return_value.is_visible.return_value = True
        dialog.get_by_role.return_value = botao_cadastro
        self.dialogos.count.return_value = 1
        self.dialogos.nth.return_value = dialog
        self.linhas.evaluate_all.return_value = [["Produto igual"]]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto igual",
            )

        self.assertEqual(encontrado, 0)
        botao_cadastro.nth.assert_called_once_with(0)

    def test_ignores_registration_dialog_for_previous_product(self):
        dialog = Mock()
        dialog.is_visible.return_value = True
        dialog.inner_text.return_value = (
            "Deseja cadastrar o Produto anterior?"
        )
        botao_cadastro = Mock()
        botao_cadastro.count.return_value = 1
        botao_cadastro.nth.return_value.is_visible.return_value = True
        dialog.get_by_role.return_value = botao_cadastro
        self.dialogos.count.return_value = 1
        self.dialogos.nth.return_value = dialog
        self.linhas.evaluate_all.return_value = [["Produto atual"]]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto atual",
            )

        self.assertEqual(encontrado, 1)

    def test_no_results_heading_overrides_text_matching(self):
        self.cabecalhos.count.return_value = 1
        cabecalho = self.cabecalhos.nth.return_value
        cabecalho.is_visible.return_value = True
        cabecalho.inner_text.return_value = "Nada encontrado com Produto igual"
        self.linhas.evaluate_all.return_value = [["Produto igual"]]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto igual",
            )

        self.assertEqual(encontrado, 0)
        self.cabecalhos.nth.assert_called_once_with(0)
        self.campo_busca.fill.assert_any_call("", timeout=1000)

    def test_ignores_stale_no_results_heading_for_previous_product(self):
        self.cabecalhos.count.return_value = 1
        cabecalho = self.cabecalhos.nth.return_value
        cabecalho.is_visible.return_value = True
        cabecalho.inner_text.return_value = (
            "Nada encontrado com Produto anterior"
        )
        self.linhas.evaluate_all.return_value = [["Produto atual"]]

        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            encontrado = consultar_produto_na_lista(
                self.page,
                "Produto atual",
            )

        self.assertEqual(encontrado, 1)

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

        self.assertEqual(encontrado, 0)
        self.page.get_by_role.assert_not_called()
        self.linhas.evaluate_all.assert_not_called()


if __name__ == "__main__":
    unittest.main()
