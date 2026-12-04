import unittest
from threading import Event
from unittest.mock import Mock

from src.gui.app import NFeAutoEntry


class GuiShutdownTests(unittest.TestCase):
    def test_closing_releases_waiters_and_closes_browser_session(self):
        app = NFeAutoEntry.__new__(NFeAutoEntry)
        app.root = Mock()
        app._encerrando = False
        app.consulta_cancelada = Event()
        app.importacao_cancelada = Event()
        app.importacao_nota_cancelada = Event()
        app.evento_continuar_cadastro = Event()
        app.evento_continuar_importacao = Event()
        app.thread_abertura_gdoor = None
        app.sessao_gdoor = Mock()
        app.sessao_gdoor.ativa = False

        app.fechar_aplicacao()

        self.assertTrue(app.consulta_cancelada.is_set())
        self.assertTrue(app.importacao_cancelada.is_set())
        self.assertTrue(app.importacao_nota_cancelada.is_set())
        self.assertTrue(app.evento_continuar_cadastro.is_set())
        self.assertTrue(app.evento_continuar_importacao.is_set())
        app.sessao_gdoor.fechar.assert_called_once_with()
        app.root.destroy.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
