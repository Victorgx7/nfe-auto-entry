import json
import os
import sys
import time
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Lock, Thread
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv

if getattr(sys, "frozen", False):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(
        Path(getattr(sys, "_MEIPASS")) / "ms-playwright"
    )

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from src.nfe.parser import ler_produtos_xml

load_dotenv()


def carregar_configuracao():
    base_url = os.getenv(
        "GDOOR_BASE_URL",
        "https://app.gdoorweb.com.br",
    )
    partes_base_url = urlsplit(base_url.strip())
    if (
        partes_base_url.scheme not in ("http", "https")
        or not partes_base_url.netloc
    ):
        raise RuntimeError(
            "GDOOR_BASE_URL deve conter uma URL HTTP/HTTPS válida."
        )

    configuracao = {
        "base_url": urlunsplit(
            (
                partes_base_url.scheme,
                partes_base_url.netloc,
                "",
                "",
                "",
            )
        ),
        "products_url": os.getenv(
            "GDOOR_PRODUCTS_URL",
            "https://app.gdoorweb.com.br/cadastros/produtos/lista",
        ),
    }
    return configuracao


def exigir_credenciais(email, password):
    if not email or not password:
        raise RuntimeError(
            "Informe o email e a senha pela interface de login."
        )


def verificar_redirecionamento_atualizacao(page):
    if "/atualizacao-banco-de-dados" in urlsplit(page.url).path.lower():
        raise RuntimeError(
            "O Gdoor redirecionou para a atualização do banco de dados. "
            "Conclua a atualização no sistema e tente novamente."
        )


def fazer_login(page, email, password):
    page.locator('input[name="email"]').wait_for(state="visible")
    page.click('input[name="email"]')
    page.type('input[name="email"]', email, delay=80)
    page.click('button[type="submit"]')
    page.locator('input[name="password"]').wait_for(state="visible")
    page.click('input[name="password"]')
    page.type('input[name="password"]', password, delay=80)
    page.get_by_role("button", name="Entrar").click()
    page.wait_for_load_state("networkidle")
    verificar_redirecionamento_atualizacao(page)


def abrir_navegador_maximizado(playwright):
    browser = playwright.chromium.launch(
        headless=False,
        args=["--start-maximized"],
    )
    try:
        contexto = browser.new_context(no_viewport=True)
        page = contexto.new_page()
    except Exception:
        browser.close()
        raise
    return browser, page


class GDoorSession:
    def __init__(self, email, password):
        self.email = email
        self.password = password
        self.playwright = None
        self.browser = None
        self.page = None
        self._solicitacoes = Queue()
        self._pronto = Event()
        self._fechando = Event()
        self._fechar_lock = Lock()
        self._erro = None
        self._thread = None

    def abrir(self):
        with self._fechar_lock:
            if self._fechando.is_set():
                raise RuntimeError("A sessão do Gdoor já foi encerrada.")
            self._thread = Thread(
                target=self._executar_sessao,
                daemon=False,
            )
            self._thread.start()
        if not self._pronto.wait(timeout=30):
            self.fechar()
            raise RuntimeError("Tempo excedido ao abrir o Gdoor.")
        if self._erro:
            raise RuntimeError(self._erro)
        if self._fechando.is_set():
            raise RuntimeError("A sessão do Gdoor foi encerrada.")
        return self.page

    def _executar_sessao(self):
        try:
            try:
                if self._fechando.is_set():
                    return
                configuracao = carregar_configuracao()
                self.playwright = sync_playwright().start()
                self.browser, self.page = abrir_navegador_maximizado(
                    self.playwright
                )
                self.page.goto(
                    configuracao["products_url"],
                    wait_until="domcontentloaded",
                )
                verificar_redirecionamento_atualizacao(self.page)
                if not self._fechando.is_set():
                    fazer_login(
                        self.page,
                        self.email,
                        self.password,
                    )
            except Exception as exc:
                self._erro = str(exc)
                return
            finally:
                self._pronto.set()

            while True:
                funcao, argumentos, palavras_chave, resposta = (
                    self._solicitacoes.get()
                )
                if funcao is None:
                    break
                try:
                    palavras_chave["page"] = self.page
                    resultado = funcao(
                        *argumentos,
                        **palavras_chave
                    )
                    resposta.put(("ok", resultado))
                except Exception as exc:
                    resposta.put(("erro", str(exc)))
        finally:
            self._fechar_recursos()

    def _fechar_recursos(self):
        browser, self.browser = self.browser, None
        playwright, self.playwright = self.playwright, None
        try:
            if browser:
                browser.close()
        finally:
            if playwright:
                playwright.stop()

    def executar(self, funcao, *argumentos, **palavras_chave):
        if (
            self._thread is None
            or not self._thread.is_alive()
            or self._fechando.is_set()
        ):
            raise RuntimeError("A sessão do Gdoor não está disponível.")

        resposta = Queue()
        self._solicitacoes.put(
            (funcao, argumentos, palavras_chave, resposta)
        )
        while True:
            try:
                status, valor = resposta.get(timeout=0.1)
                break
            except Empty:
                if not self._thread.is_alive():
                    raise RuntimeError(
                        "A sessão do Gdoor foi encerrada durante a operação."
                    )
        if status == "erro":
            raise RuntimeError(valor)
        return valor

    def fechar(self):
        with self._fechar_lock:
            if self._fechando.is_set():
                return
            self._fechando.set()
            if self._thread and self._thread.is_alive():
                self._solicitacoes.put((None, (), {}, Queue()))

    @property
    def ativa(self):
        return self._thread is not None and self._thread.is_alive()


def abrir_consulta_produtos(page=None):
    configuracao = carregar_configuracao()
    page.goto(
        configuracao["products_url"],
        wait_until="domcontentloaded",
    )
    page.wait_for_load_state("networkidle")
    return True


def buscar_produto_por_descricao(
    page,
    produto,
    aguardar_selecao_manual=None,
):
    produto_input = page.get_by_role("combobox", name="Produto")
    produto_input.fill(produto["nome"])
    opcao_produto = page.get_by_role("option").filter(
        has_text=produto["nome"]
    ).first
    try:
        opcao_produto.wait_for(state="visible", timeout=5000)
    except PlaywrightTimeout as exc:
        if aguardar_selecao_manual is None:
            raise RuntimeError(
                "Produto nao encontrado automaticamente. "
                f"Codigo: {produto['codigo']} | "
                f"Nome: {produto['nome']}"
            ) from exc
        aguardar_selecao_manual(produto)
        return False

    if opcao_produto.is_visible():
        opcao_produto.click()
    return True


def aguardar_confirmacao_salvamento(page, produto):
    confirmacao = page.locator(".cdk-overlay-container").get_by_text(
        re.compile(r"salvo com sucesso", re.IGNORECASE)
    )
    try:
        confirmacao.wait_for(state="visible", timeout=10000)
    except PlaywrightTimeout as exc:
        raise RuntimeError(
            "O GDOOR não confirmou o salvamento do produto "
            f"{produto['codigo']} - {produto['nome']}."
        ) from exc


def lancar_no_sistema(
    dados_nota,
    id_nota=None,
    page=None,
    aguardar_selecao_manual=None,
    stop_event=None,

    importar_ibscbs=False,
    email=None,
    password=None,
):
    configuracao = carregar_configuracao()

    if not id_nota:
        raise ValueError("Informe o ID da nota.")

    if page is not None:
        if stop_event and stop_event.is_set():
            raise InterruptedError("Importação da nota interrompida.")
        page.goto(
            f"{configuracao['base_url']}/movimentos/nf-e/saidas/"
            f"{id_nota}/editar",
            wait_until="domcontentloaded",
        )
        verificar_redirecionamento_atualizacao(page)

        for produto in dados_nota["produtos"]:
            if stop_event and stop_event.is_set():
                raise InterruptedError("Importação da nota interrompida.")
            page.locator(
                'button[mattooltip="Adicionar produto (Insert)"]'
            ).click()
            buscar_produto_por_descricao(
                page,
                produto,
                aguardar_selecao_manual=aguardar_selecao_manual,
            )
            if stop_event and stop_event.is_set():
                raise InterruptedError("Importação da nota interrompida.")
            page.wait_for_timeout(1000)

            quantidade = page.locator(
                'input[data-placeholder="Quantidade"]'
            )
            quantidade_decimal = Decimal(str(produto["quantidade"]))
            if quantidade_decimal == quantidade_decimal.to_integral_value():
                quantidade_texto = str(int(quantidade_decimal))
            else:
                quantidade_texto = (
                    format(quantidade_decimal, "f")
                    .rstrip("0")
                    .rstrip(".")
                    .replace(".", ",")
                )
            quantidade.click()
            quantidade.press("Control+A")
            quantidade.type(quantidade_texto, delay=50)
            quantidade.blur()
            page.wait_for_timeout(500)
            if not quantidade.input_value():
                raise RuntimeError(
                    "A quantidade nao foi aplicada para o produto: "
                    f"{produto['nome']}"
                )

            tributos = page.get_by_role(
                "button", name="Tributos", exact=True
            )
            tributos.wait_for(state="visible")
            tributos.click()

            cfop = page.locator('input[data-placeholder="CFOP"]')
            cfop.wait_for(state="visible")
            cfop.fill(produto["codigo_fiscal"])
            cfop.blur()
            if importar_ibscbs:
                preencher_ibscbs(page, produto)

            if stop_event and stop_event.is_set():
                raise InterruptedError("Importação da nota interrompida.")
            page.get_by_role(
                "button", name="Confirmar", exact=True
            ).click()
            time.sleep(0.8)

        print(
            "Preenchimento concluido! Confira os dados na tela "
            "antes de salvar."
        )
        return

    with sync_playwright() as playwright:
        exigir_credenciais(email, password)
        browser, nova_pagina = abrir_navegador_maximizado(playwright)
        nova_pagina.goto(
            f"{configuracao['base_url']}/movimentos/nf-e/saidas/"
            f"{id_nota}/editar",
            wait_until="domcontentloaded",
        )
        verificar_redirecionamento_atualizacao(nova_pagina)
        fazer_login(
            nova_pagina,
            email,
            password,
        )
        lancar_no_sistema(
            dados_nota,
            id_nota,
            nova_pagina,
            importar_ibscbs=importar_ibscbs,
        )
        browser.close()


def preencher_ibscbs(page, produto):
    abrir_secao_ibscbs(page)

    impostos_ibscbs = produto.get("impostos", {}).get("IBSCBS", {})
    dados_grupo = impostos_ibscbs.get("gIBSCBS", {})
    ibs_uf = dados_grupo.get("gIBSUF", {})
    ibs_municipio = dados_grupo.get("gIBSMun", {})
    dados = {
        "CST": impostos_ibscbs.get("CST", ""),
        "Código de Classificação Tributária": impostos_ibscbs.get(
            "cClassTrib", ""
        ),
        "Alíquota UF": ibs_uf.get("pIBSUF", ""),
        "Alíquota Município": ibs_municipio.get("pIBSMun", ""),
    }
    ausentes = [nome for nome, valor in dados.items() if not valor]
    if ausentes:
        raise RuntimeError(
            "Dados IBS/CBS ausentes no XML para "
            f"{produto['nome']}: {', '.join(ausentes)}."
        )

    selecionar_opcao_tributo(page, "CST", dados["CST"], usar_ultimo=True)
    selecionar_opcao_tributo(
        page,
        "Código de Classificação Tributária",
        dados["Código de Classificação Tributária"],
    )

    grupos_aliquotas = (
        (
            "IBS UF",
            'input[name="ibsCbs.ibs_uf_rate"]',
            dados["Alíquota UF"],
        ),
        (
            "IBS Município",
            'input[name="ibsCbs.ibs_city_rate"]',
            dados["Alíquota Município"],
        ),
    )
    for nome_grupo, seletor, valor in grupos_aliquotas:
        preencher_aliquota_ibscbs(
            page,
            nome_grupo,
            seletor,
            valor,
            produto["nome"],
        )


def abrir_secao_ibscbs(page):
    campo_cst = page.locator('mat-select[name="ibs_cbs_cst"]')
    if campo_cst.is_visible():
        return

    grupos_controles = (
        page.get_by_role("tab", name="IBS/CBS", exact=True),
        page.get_by_role("button", name="IBS/CBS", exact=True),
        page.get_by_text("IBS/CBS", exact=True),
    )
    selecionou_controle = False
    for grupo in grupos_controles:
        for indice in range(grupo.count()):
            controle = grupo.nth(indice)
            if not controle.is_visible():
                continue
            controle.click()
            selecionou_controle = True
            break
        if selecionou_controle:
            break

    if not selecionou_controle:
        raise RuntimeError(
            "Não foi possível localizar o controle para abrir IBS/CBS."
        )
    try:
        campo_cst.wait_for(state="visible", timeout=5000)
    except PlaywrightTimeout as exc:
        raise RuntimeError(
            "A seção IBS/CBS foi selecionada, mas o campo CST não ficou "
            "visível."
        ) from exc


def preencher_aliquota_ibscbs(page, nome_grupo, seletor, valor, nome_produto):
    botao = page.get_by_role("button", name=nome_grupo, exact=True)
    botao.wait_for(state="visible")
    botao.click()

    campo = page.locator(seletor)
    campo.wait_for(state="visible", timeout=5000)
    if not campo.is_enabled():
        raise RuntimeError(
            f"O campo IBS/CBS '{nome_grupo}' está desabilitado para "
            f"o produto {nome_produto}."
        )
    valor_formatado = format(Decimal(str(valor)), "f").replace(".", ",")
    campo.fill(valor_formatado)
    campo.blur()
    if not campo.input_value():
        raise RuntimeError(
            f"A alíquota de {nome_grupo} não foi preenchida para "
            f"o produto {nome_produto}."
        )


def selecionar_opcao_tributo(page, nome_campo, valor, usar_ultimo=False):
    if nome_campo == "CST":
        campo = page.locator('mat-select[name="ibs_cbs_cst"]')
    else:
        padrao_campo = re.compile(rf"^\s*{re.escape(nome_campo)}\s*$")
        campos = page.locator(".mat-select-placeholder:visible").filter(
            has_text=padrao_campo
        )
        campo = campos.last if usar_ultimo else campos.first
    campo.wait_for(state="visible")
    campo.click()

    padrao_opcao = re.compile(rf"^\s*{re.escape(valor)}(?:\s|$)")
    opcao = page.get_by_role("option").filter(has_text=padrao_opcao).first
    opcao.wait_for(state="visible")
    opcao.click()


def normalizar_texto(valor):
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )
    texto = re.sub(r"[^\w]+", " ", texto.lower(), flags=re.UNICODE)
    return " ".join(texto.split())


def texto_da_linha_corresponde(termo_normalizado, texto_normalizado):
    if not termo_normalizado:
        return False
    return (
        texto_normalizado == termo_normalizado
        or re.fullmatch(
            rf"\d+\s+{re.escape(termo_normalizado)}",
            texto_normalizado,
        )
        is not None
    )


def formatar_contagem_correspondencias(quantidade):
    ocorrencias = "ocorrência" if quantidade == 1 else "ocorrências"
    texto = f"{quantidade} {ocorrencias}"
    duplicatas = max(0, quantidade - 1)
    if duplicatas:
        nome_duplicatas = "duplicata" if duplicatas == 1 else "duplicatas"
        texto += f"; {duplicatas} {nome_duplicatas}"
    return texto


def gdoor_oferece_cadastro_produto(
    page,
    termo_normalizado,
    mensagem_sem_resultado,
):
    if not mensagem_sem_resultado:
        return False

    dialogs = page.locator(
        ".cdk-overlay-container, [role='dialog'], [role='alertdialog'], "
        "mat-dialog-container, .mat-mdc-dialog-container"
    )
    for indice in range(dialogs.count()):
        dialog = dialogs.nth(indice)
        if not dialog.is_visible():
            continue
        if termo_normalizado not in normalizar_texto(dialog.inner_text()):
            continue
        botoes_cadastro = dialog.get_by_role(
            "button",
            name=re.compile(r"cadastr", re.IGNORECASE),
        )
        for indice_botao in range(botoes_cadastro.count()):
            if botoes_cadastro.nth(indice_botao).is_visible():
                return True
    return False


def gdoor_informa_nenhum_resultado(page, termo_normalizado):
    cabecalhos = page.get_by_role(
        "heading",
        name=re.compile(r"^\s*Nada encontrado com", re.IGNORECASE),
    )
    for indice in range(cabecalhos.count()):
        cabecalho = cabecalhos.nth(indice)
        if (
            cabecalho.is_visible()
            and normalizar_texto(cabecalho.inner_text())
            == f"nada encontrado com {termo_normalizado}"
        ):
            return True
    return False


def encontrar_campo_busca(page):
    seletores = [
        'input[data-placeholder="Pesquisar"]',
        'input[placeholder*="Pesquisar"]',
        'input[aria-label*="Pesquisar"]',
        'input[placeholder*="Buscar"]',
        'input[aria-label*="Buscar"]',
        'input[placeholder*="Filtrar"]',
        'input[aria-label*="Filtrar"]',
        'input[placeholder*="Nome"]',
        'input[data-placeholder="Codigo"]',
        'input[placeholder*="Codigo"]',
        'input[placeholder*="C\u00f3digo"]',
        'input[aria-label*="Codigo"]',
        'input[aria-label*="C\u00f3digo"]',
        'input[type="search"]',
    ]
    for seletor in seletores:
        campo = page.locator(seletor)
        for indice in range(campo.count()):
            candidato = campo.nth(indice)
            if candidato.is_visible():
                return candidato

    seletores_matriciais = [
        'input[matinput]',
        'input[role="textbox"]',
        'input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"])',
    ]
    for seletor in seletores_matriciais:
        campo = page.locator(seletor)
        for indice in range(campo.count()):
            candidato = campo.nth(indice)
            if candidato.is_visible():
                return candidato

    for candidato in page.locator('input[type="text"], input:not([type])').all():
        if candidato.is_visible():
            return candidato
    return None


def consultar_produto_na_lista(
    page,
    termo,
    timeout_segundos=10,
    stop_event=None,
):
    if not termo:
        print("[CONSULTA] Termo vazio.")
        return 0

    campo_busca = encontrar_campo_busca(page)
    if campo_busca is None:
        print(
            "Campo de busca nao identificado automaticamente. "
            "A consulta deste produto precisa ser feita manualmente."
        )
        return 0

    termo_normalizado = normalizar_texto(termo)
    if not termo_normalizado:
        print(f"[CONSULTA] Termo invalido apos normalizacao: {termo!r}")
        return 0

    prazo = time.monotonic() + max(timeout_segundos, 0)

    def interrompida():
        return (
            (stop_event is not None and stop_event.is_set())
            or time.monotonic() >= prazo
        )

    def timeout_restante_ms():
        return max(1, int((prazo - time.monotonic()) * 1000))

    def limpar_pesquisa():
        campo_busca.press("Escape", timeout=1000)
        campo_busca.fill("", timeout=1000)
        campo_busca.dispatch_event("input", timeout=1000)
        campo_busca.dispatch_event("change", timeout=1000)

    print(
        f"[CONSULTA] Iniciando termo={termo!r} "
        f"normalizado={termo_normalizado!r}"
    )

    if interrompida():
        return 0
    campo_busca.click(timeout=timeout_restante_ms())
    if interrompida():
        return 0
    campo_busca.press("Control+A", timeout=timeout_restante_ms())
    if interrompida():
        return 0
    campo_busca.fill(str(termo), timeout=timeout_restante_ms())
    if interrompida():
        return 0
    campo_busca.dispatch_event(
        "input",
        timeout=timeout_restante_ms(),
    )
    if interrompida():
        return 0
    campo_busca.dispatch_event(
        "change",
        timeout=timeout_restante_ms(),
    )
    if interrompida():
        return 0

    botao_pesquisa = None
    for nome in ("Pesquisar", "Buscar", "Filtrar"):
        if interrompida():
            return 0
        candidato = page.get_by_role(
            "button",
            name=nome,
            exact=False,
        )
        if candidato.count() and candidato.first.is_visible():
            botao_pesquisa = candidato.first
            break

    if botao_pesquisa is not None:
        botao_pesquisa.click(timeout=timeout_restante_ms())
    else:
        campo_busca.press(
            "Enter",
            timeout=timeout_restante_ms(),
        )
        campo_busca.blur(timeout=timeout_restante_ms())

    while time.monotonic() < prazo:
        if interrompida():
            return 0

        mensagem_sem_resultado = gdoor_informa_nenhum_resultado(
            page,
            termo_normalizado,
        )
        if mensagem_sem_resultado:
            if gdoor_oferece_cadastro_produto(
                page,
                termo_normalizado,
                mensagem_sem_resultado,
            ):
                print(
                    "[CONSULTA] GDOOR ofereceu o cadastro; "
                    "produto não encontrado."
                )
            else:
                print(
                    "[CONSULTA] GDOOR exibiu 'Nada encontrado com'; "
                    "produto não encontrado."
                )
            limpar_pesquisa()
            return 0

        linhas = page.locator(
            "mat-list-item:visible, tbody tr:visible, mat-row:visible, "
            "[role='row']:visible"
        ).evaluate_all(
            "(elementos) => elementos.map((elemento) => {"
            "if (elemento.closest("
            "'[role=\"dialog\"], .cdk-overlay-container, "
            "mat-dialog-container, .mat-mdc-dialog-container'"
            ")) return [];"
            "const celulas = Array.from(elemento.querySelectorAll("
            "'td, [role=\"gridcell\"], mat-cell'"
            "));"
            "return celulas.length"
            "? celulas.map((celula) => celula.innerText || '')"
            ": [elemento.innerText || ''];"
            "})"
        )
        quantidade = sum(
            1
            for linha in linhas
            if any(
                texto_da_linha_corresponde(
                    termo_normalizado,
                    normalizar_texto(celula),
                )
                for celula in (
                    linha if isinstance(linha, list) else [linha]
                )
            )
        )
        if not quantidade:
            quantidade = page.locator("body").evaluate(
                "(corpo, termo) => {"
                "const normalizar = (valor) => String(valor || '')"
                ".normalize('NFKD')"
                ".replace(/[\\u0300-\\u036f]/g, '')"
                ".toLowerCase()"
                ".replace(/[^\\w]+/g, ' ')"
                ".trim()"
                ".replace(/\\s+/g, ' ');"
                "const corresponde = (valor) => {"
                "const texto = normalizar(valor);"
                "const semCodigo = texto.replace(/^\\d+\\s+/, '');"
                "return texto === termo || "
                "(semCodigo !== texto && semCodigo === termo);"
                "};"
                "const correspondencias = Array.from("
                "corpo.querySelectorAll('*')"
                ").filter((elemento) => {"
                "if (elemento.closest("
                "'[role=\"dialog\"], .cdk-overlay-container, "
                "mat-dialog-container, .mat-mdc-dialog-container'"
                ")) return false;"
                "const estilo = window.getComputedStyle(elemento);"
                "const retangulo = elemento.getBoundingClientRect();"
                "return estilo.display !== 'none' && "
                "estilo.visibility !== 'hidden' && "
                "retangulo.width > 0 && retangulo.height > 0 && "
                "!(elemento.closest('h3') && "
                "normalizar(elemento.closest('h3').innerText)"
                ".startsWith('nada encontrado com')) && "
                "corresponde(elemento.innerText);"
                "});"
                "return correspondencias.filter((elemento) => "
                "!Array.from(elemento.children).some((filho) => "
                "corresponde(filho.innerText))).length;"
                "}",
                termo_normalizado,
            )
        if quantidade:
            print(
                "[CONSULTA] "
                f"{formatar_contagem_correspondencias(quantidade)} "
                f"para {termo!r}."
            )
            return quantidade

        tempo_espera_ms = min(
            100,
            max(1, int((prazo - time.monotonic()) * 1000)),
        )
        page.wait_for_timeout(tempo_espera_ms)

    print(f"[CONSULTA] Nenhuma linha correspondente para {termo!r}.")
    limpar_pesquisa()
    return 0


def produto_ja_cadastrado(page, produto):
    if encontrar_campo_busca(page) is None:
        raise RuntimeError(
            "Não foi possível consultar os produtos cadastrados. "
            "Nenhum produto foi enviado para cadastro."
        )
    return bool(
        consultar_produto_na_lista(
            page,
            produto["nome"],
            timeout_segundos=10,
        )
    )


def consultar_produtos_no_sistema(
    caminhos_arquivos,
    callback=None,
    page=None,
    stop_event=None,
    progress_callback=None,
    email=None,
    password=None,
):
    configuracao = carregar_configuracao()
    resultados = []
    itens = []

    for caminho in map(Path, caminhos_arquivos):
        itens.extend(
            (caminho, produto)
            for produto in ler_produtos_xml(caminho)
        )

    total = len(itens)
    if progress_callback:
        progress_callback(0, total, 0)

    def consultar_na_pagina(pagina):
        faltantes = 0
        for caminho, produto in itens:
            if stop_event and stop_event.is_set():
                break

            quantidade_correspondencias = consultar_produto_na_lista(
                pagina,
                produto["nome"],
                stop_event=stop_event,
            )
            if stop_event and stop_event.is_set():
                break
            encontrado = quantidade_correspondencias > 0
            criterio = f"Nome: {produto['nome']}"
            if encontrado:
                detalhe_contagem = formatar_contagem_correspondencias(
                    quantidade_correspondencias
                )
                criterio += f" ({detalhe_contagem})"

            if not encontrado:
                faltantes += 1

            resultado = {
                "arquivo": caminho.name,
                "codigo": produto["codigo"],
                "nome": produto["nome"],
                "existe": encontrado,
                "quantidade_correspondencias": quantidade_correspondencias,
                "duplicados": max(0, quantidade_correspondencias - 1),
                "produto": produto,
                "texto": (
                    f"[{caminho.name}] "
                    f"{'EXISTE' if encontrado else 'NÃO EXISTE'} - "
                    f"{criterio}"
                )
            }
            resultados.append(resultado)
            if callback:
                callback(resultado)
            if progress_callback:
                progress_callback(len(resultados), total, faltantes)

    if page is not None:
        consultar_na_pagina(page)
    else:
        exigir_credenciais(email, password)
        with sync_playwright() as playwright:
            browser, nova_pagina = abrir_navegador_maximizado(playwright)
            try:
                nova_pagina.goto(
                    configuracao["products_url"],
                    wait_until="domcontentloaded",
                )
                fazer_login(
                    nova_pagina,
                    email,
                    password,
                )
                consultar_na_pagina(nova_pagina)
            finally:
                browser.close()

    return resultados

def unidade_padrao_corresponde_opcao(texto_opcao):
    partes = re.split(r"[-–]", texto_opcao, maxsplit=1)
    return (
        len(partes) == 2
        and normalizar_texto(partes[0]) == "unid"
        and normalizar_texto(partes[1]).startswith("unidade")
    )


def codigo_origem_corresponde_opcao(texto_opcao, codigo_origem):
    partes = re.split(r"[-–]", texto_opcao, maxsplit=1)
    return (
        len(partes) == 2
        and partes[0].strip() == str(codigo_origem).strip()
    )


def normalizar_codigo_ncm(valor):
    return re.sub(r"\D", "", str(valor or ""))


def formatar_custo_xml(valor):
    try:
        custo = Decimal(str(valor).replace(",", "."))
        if not custo.is_finite():
            raise InvalidOperation
        custo_centavos = custo.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    except InvalidOperation as exc:
        raise ValueError(f"Custo de compra inválido no XML: {valor!r}.") from exc
    return format(custo_centavos, ".2f").replace(".", ",")


def decimalizar_valor_campo(valor):
    texto = re.sub(r"[^0-9,.-]", "", str(valor or ""))
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return Decimal(texto)
    except InvalidOperation:
        return None


def preencher_campo_monetario(page, seletor, valor, descricao, codigo):
    if not valor:
        raise RuntimeError(
            f"O XML não informa {descricao} do produto {codigo}."
        )

    valor_formatado = formatar_custo_xml(valor)
    campo = page.locator(seletor)
    campo.wait_for(state="visible", timeout=10000)
    campo.scroll_into_view_if_needed()
    campo.click()
    campo.press("Control+A")
    campo.type(valor_formatado, delay=60)
    campo.blur()

    valor_aplicado = decimalizar_valor_campo(campo.input_value())
    valor_esperado = Decimal(valor_formatado.replace(",", "."))
    if valor_aplicado != valor_esperado:
        raise RuntimeError(
            f"O GDOOR não aplicou {descricao} do produto {codigo}: "
            f"XML={valor_formatado}, campo={campo.input_value()!r}."
        )


def selecionar_opcao_dropdown(page, seletor, corresponde, descricao):
    campo = page.locator(seletor)
    campo.wait_for(state="visible")
    campo.click()

    opcoes = page.get_by_role("option")
    correspondentes = []
    for indice in range(opcoes.count()):
        opcao = opcoes.nth(indice)
        if (
            opcao.is_visible()
            and corresponde(opcao.inner_text().strip())
        ):
            correspondentes.append(opcao)

    if len(correspondentes) != 1:
        page.keyboard.press("Escape")
        raise RuntimeError(
            f"Esperava uma opção para {descricao}, "
            f"mas encontrei {len(correspondentes)}."
        )

    correspondentes[0].click()


def preencher_dados_produto(page, produto):
    campo_nome = page.locator('input[name="name"]')
    campo_nome.wait_for(state="visible")
    campo_nome.fill(produto["nome"])

    selecionar_opcao_dropdown(
        page,
        'mat-select[name="measure_unit"]',
        unidade_padrao_corresponde_opcao,
        "unidade padrão UNID - UNIDADE",
    )

    gtin = produto["ean"].strip()
    if gtin and gtin.upper() != "SEM GTIN":
        campo_gtin = page.locator(
            'input[data-placeholder="GTIN, EAN, UPC, etc."]'
        )
        campo_gtin.wait_for(state="visible", timeout=10000)
        campo_gtin.scroll_into_view_if_needed()
        campo_gtin.fill(gtin)
        campo_gtin.blur()
        if campo_gtin.input_value() != gtin:
            raise RuntimeError(
                f"Não foi possível aplicar o GTIN do produto "
                f"{produto['codigo']}."
            )

    preencher_campo_monetario(
        page,
        'input[data-placeholder="Custo de compra"]',
        produto["valor_unitario"],
        "o custo de compra",
        produto["codigo"],
    )

    codigo_origem = produto["impostos"]["ICMS"]["orig"]
    selecionar_opcao_dropdown(
        page,
        'mat-select[placeholder="Origem"]',
        lambda texto: codigo_origem_corresponde_opcao(
            texto,
            codigo_origem,
        ),
        f"origem ICMS {codigo_origem}",
    )
    ncm = produto["ncm"].strip()
    if ncm:
        campo_ncm = page.locator('input[name="detail.0.ncm_code"]')
        campo_ncm.wait_for(state="visible", timeout=10000)
        campo_ncm.fill(ncm)
        campo_ncm.blur()
        ncm_esperado = normalizar_codigo_ncm(ncm)
        ncm_aplicado = normalizar_codigo_ncm(campo_ncm.input_value())
        if not ncm_esperado or ncm_aplicado != ncm_esperado:
            raise RuntimeError(
                f"Não foi possível aplicar o NCM do produto "
                f"{produto['codigo']}."
            )


def salvar_produto(page, produto):
    botao = page.get_by_role(
        "button",
        name=re.compile(r"^\s*salvar\s*$", re.IGNORECASE),
    )
    botao.wait_for(state="visible", timeout=10000)

    if not botao.is_enabled():
        raise RuntimeError("Houve algum erro no cadastro, revise.")
    botao.click()
    aguardar_confirmacao_salvamento(page, produto)


def preencher_campos_iniciais_produto(
    page,
    produto,
    aguardar_correcao_manual=None,
):
    configuracao = carregar_configuracao()
    url_produtos = urlsplit(configuracao["products_url"])
    url_novo_produto = urlunsplit(
        (
            url_produtos.scheme,
            url_produtos.netloc,
            "/cadastros/produtos/novo",
            "",
            "",
        )
    )
    page.goto(url_novo_produto, wait_until="domcontentloaded")

    try:
        preencher_dados_produto(page, produto)
    except Exception as exc:
        if aguardar_correcao_manual is None:
            raise
        if aguardar_correcao_manual(produto, exc) is False:
            raise InterruptedError(
                "Cadastro interrompido durante a correção manual."
            ) from exc

    salvar_produto(page, produto)


def importar_produtos_no_sistema(
    caminho_arquivo,
    page=None,
    aguardar=False,
    progress_callback=None,
    stop_event=None,
    aguardar_correcao_manual=None,
    email=None,
    password=None,
):
    configuracao = carregar_configuracao()
    produtos = ler_produtos_xml(caminho_arquivo)
    if not produtos:
        print(f"Nenhum produto encontrado em {caminho_arquivo.name}.")
        return

    print(
        f"{len(produtos)} produto(s) encontrado(s) em "
        f"{caminho_arquivo.name}. "
        "Preencha o cadastro no sistema conforme a tela exibida."
    )

    if page is not None:
        if progress_callback:
            progress_callback(0, len(produtos), None, "consultando")

        abrir_consulta_produtos(page)
        produtos_para_cadastrar = []
        for indice, produto in enumerate(produtos, start=1):
            if stop_event and stop_event.is_set():
                if progress_callback:
                    progress_callback(
                        indice - 1,
                        len(produtos),
                        None,
                        "consulta_interrompida",
                    )
                return []

            encontrado = produto_ja_cadastrado(page, produto)
            if encontrado:
                estado_consulta = "existente"
            else:
                estado_consulta = "ausente"
                produtos_para_cadastrar.append(produto)
            if progress_callback:
                progress_callback(
                    indice,
                    len(produtos),
                    produto,
                    estado_consulta,
                )

        if stop_event and stop_event.is_set():
            if progress_callback:
                progress_callback(
                    len(produtos),
                    len(produtos),
                    None,
                    "consulta_interrompida",
                )
            return []

        produtos = produtos_para_cadastrar
        if progress_callback:
            progress_callback(0, len(produtos), None, "preparando")

        produtos_enviados = []
        for indice, produto in enumerate(produtos, start=1):
            if stop_event and stop_event.is_set():
                if progress_callback:
                    progress_callback(
                        len(produtos_enviados),
                        len(produtos),
                        None,
                        "interrompido",
                    )
                break

            print(
                f"Iniciando produto {indice}/{len(produtos)}: "
                f"{produto['codigo']} - {produto['nome']}"
            )
            if progress_callback:
                progress_callback(
                    indice,
                    len(produtos),
                    produto,
                    "processando",
                )
            try:
                preencher_campos_iniciais_produto(
                    page,
                    produto,
                    aguardar_correcao_manual=aguardar_correcao_manual,
                )
            except InterruptedError:
                if progress_callback:
                    progress_callback(
                        len(produtos_enviados),
                        len(produtos),
                        None,
                        "interrompido",
                    )
                break
            except Exception:
                if progress_callback:
                    progress_callback(
                        indice,
                        len(produtos),
                        produto,
                        "erro",
                    )
                raise
            if progress_callback:
                progress_callback(
                    indice,
                    len(produtos),
                    produto,
                    "enviado",
                )
            produtos_enviados.append(produto)
        return produtos_enviados
#Pega a credencial para acessar o GDOOR
    exigir_credenciais(email, password)
    with sync_playwright() as playwright:
        browser, page = abrir_navegador_maximizado(playwright)
        page.goto(
            configuracao["products_url"],
            wait_until="domcontentloaded",
        )
        fazer_login(
            page,
            email,
            password,
        )

        for indice, produto in enumerate(produtos, start=1):
            print(
                f"\nProduto {indice}/{len(produtos)}:\n"
                f"  Codigo: {produto['codigo']}\n"
                f"  Nome: {produto['nome']}\n"
                #f"  GTIN: {produto['ean'] or '-'}\n"
                f"  NCM: {produto['ncm'] or '-'}\n"
                f"  Unidade: {produto['unidade'] or '-'}\n"
                f"  Valor unitario: {produto['valor_unitario'] or '-'}\n"
                "  Grupo DI:\n"
                f"{json.dumps(produto['di'], ensure_ascii=False, indent=4)}\n"
                "  Grupo imposto:\n"
                f"{json.dumps(produto['impostos'], ensure_ascii=False, indent=4)}\n"
                f"  infAdProd: {produto['inf_adicional_produto'] or '-'}"
            )

            quantidade_correspondencias = consultar_produto_na_lista(
                page,
                produto["nome"],
            )
            if quantidade_correspondencias:
                detalhe_contagem = formatar_contagem_correspondencias(
                    quantidade_correspondencias
                )
                print(
                    f"Produto encontrado pelo nome: {produto['nome']} "
                    f"({detalhe_contagem})"
                )
            else:
                print(
                    "Produto nao encontrado pelo nome. "
                    "Confira/cadastre manualmente."
                )

            input(
                "Pressione Enter para consultar o próximo produto..."
            )

        print(
            "Importação de produtos concluída. "
            "Confira os cadastros antes de fechar."
        )
        time.sleep(300)
        browser.close()
