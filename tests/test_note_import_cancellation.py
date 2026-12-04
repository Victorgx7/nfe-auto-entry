import unittest
from threading import Event
from unittest.mock import Mock, patch

from src.browser.automation import lancar_no_sistema


class NotaImportCancellationTests(unittest.TestCase):
    def test_stops_after_manual_selection_when_cancellation_is_requested(self):
        produto = {
            "codigo": "100",
            "nome": "Produto teste",
        }
        page = Mock()
        page.url = "https://gdoor.example"
        cancelamento = Event()

        def selecionar_produto(_page, _produto, aguardar_selecao_manual):
            aguardar_selecao_manual(produto)
            cancelamento.set()

        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value={"base_url": "https://gdoor.example"},
            ),
            patch(
                "src.browser.automation.buscar_produto_por_descricao",
                side_effect=selecionar_produto,
            ),
        ):
            with self.assertRaisesRegex(
                InterruptedError,
                "Importação da nota interrompida",
            ):
                lancar_no_sistema(
                    {"produtos": [produto]},
                    id_nota="123",
                    page=page,
                    aguardar_selecao_manual=Mock(),
                    stop_event=cancelamento,
                )

        page.wait_for_timeout.assert_not_called()
        page.get_by_role.assert_not_called()


if __name__ == "__main__":
    unittest.main()
