import unittest
from unittest.mock import Mock, patch

from src.browser.automation import (
    GDoorSession,
    abrir_navegador_maximizado,
)


class GDoorSessionTests(unittest.TestCase):
    def setUp(self):
        self.browser = Mock()
        self.page = Mock()
        self.page.url = "https://gdoor.example/products"
        self.browser.new_context.return_value.new_page.return_value = self.page
        self.playwright = Mock()
        self.playwright.chromium.launch.return_value = self.browser
        self.playwright_context = Mock()
        self.playwright_context.start.return_value = self.playwright
        self.configuracao = {
            "products_url": "https://gdoor.example/products",
        }

    def test_opens_browser_maximized_without_fixed_viewport(self):
        context = Mock()
        page = Mock()
        browser = Mock()
        browser.new_context.return_value = context
        context.new_page.return_value = page
        playwright = Mock()
        playwright.chromium.launch.return_value = browser

        opened_browser, opened_page = abrir_navegador_maximizado(playwright)

        self.assertIs(opened_browser, browser)
        self.assertIs(opened_page, page)
        playwright.chromium.launch.assert_called_once_with(
            headless=False,
            args=["--start-maximized"],
        )
        browser.new_context.assert_called_once_with(no_viewport=True)

    def test_closes_browser_and_playwright_after_login_failure(self):
        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value=self.configuracao,
            ),
            patch(
                "src.browser.automation.sync_playwright",
                return_value=self.playwright_context,
            ),
            patch(
                "src.browser.automation.fazer_login",
                side_effect=RuntimeError("login falhou"),
            ),
        ):
            sessao = GDoorSession("usuario", "senha")
            with self.assertRaisesRegex(RuntimeError, "login falhou"):
                sessao.abrir()
            sessao._thread.join(timeout=1)

        self.assertFalse(sessao.ativa)
        self.browser.close.assert_called_once_with()
        self.playwright.stop.assert_called_once_with()

    def test_closes_browser_and_playwright_when_session_is_closed(self):
        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value=self.configuracao,
            ),
            patch(
                "src.browser.automation.sync_playwright",
                return_value=self.playwright_context,
            ),
            patch("src.browser.automation.fazer_login"),
        ):
            sessao = GDoorSession("usuario", "senha")
            self.assertIs(sessao.abrir(), self.page)
            sessao.fechar()
            sessao._thread.join(timeout=1)

        self.assertFalse(sessao.ativa)
        self.browser.close.assert_called_once_with()
        self.playwright.stop.assert_called_once_with()
        with self.assertRaisesRegex(RuntimeError, "não está disponível"):
            sessao.executar(Mock())


if __name__ == "__main__":
    unittest.main()
