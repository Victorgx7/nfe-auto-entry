import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from src.gui.app import NFeAutoEntry


class NotaXmlImportSelectionTests(unittest.TestCase):
    def setUp(self):
        self.app = NFeAutoEntry.__new__(NFeAutoEntry)
        self.app.root = Mock()
        self.app.label_xml_nota = Mock()
        self.app.status_importacao = Mock()
        self.app.btn_iniciar = Mock()
        self.app.importacao_nota_cancelada = Event()

    def test_selects_xml_file_for_note_import(self):
        caminho_xml = Path("C:/notas/nota.xml")
        with patch(
            "src.gui.app.filedialog.askopenfilename",
            return_value=str(caminho_xml),
        ) as selecionar_arquivo:
            self.app.selecionar_xml_nota()

        selecionar_arquivo.assert_called_once()
        self.assertEqual(self.app.caminho_xml_nota, caminho_xml)
        self.app.label_xml_nota.configure.assert_called_once_with(
            text="XML selecionado: nota.xml"
        )
        self.app.btn_iniciar.configure.assert_called_once_with(
            state="normal"
        )

    def test_starts_import_with_selected_xml_only(self):
        with tempfile.NamedTemporaryFile(suffix=".xml") as arquivo_xml:
            caminho_xml = Path(arquivo_xml.name)
            self.app.caminho_xml_nota = caminho_xml
            self.app.sessao_gdoor = Mock()
            self.app.sessao_gdoor.page = Mock()
            self.app.campo_id = Mock()
            self.app.campo_id.get.return_value = "123"
            self.app.checkbox_ibscbs = Mock()
            self.app.checkbox_ibscbs.get.return_value = False
            self.app.btn_selecionar_xml_nota = Mock()
            self.app.btn_produtos = Mock()
            self.app.btn_notas = Mock()

            with patch("src.gui.app.threading.Thread") as thread_class:
                self.app.iniciar_importacao()

        thread_class.assert_called_once()
        thread_class.return_value.start.assert_called_once_with()
        self.assertEqual(
            thread_class.call_args.kwargs["args"],
            ("123", caminho_xml, False),
        )


if __name__ == "__main__":
    unittest.main()
