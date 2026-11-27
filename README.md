# NFe Auto Entry

Automação em Python para ler arquivos XML de NF-e e auxiliar no preenchimento de informações em um sistema web usando Playwright.

> Projeto demonstrativo. Não inclua XMLs reais, dados fiscais, credenciais, certificados ou informações de clientes neste repositório.

## Tecnologias

- Python
- CustomTkinter
- Playwright
- xmltodict
- python-dotenv

## Requisitos

- Python 3.10+
- Navegador Chromium instalado pelo Playwright
- Acesso autorizado ao sistema de destino

## Configuração

1. Crie e ative um ambiente virtual.
2. Instale as dependências:

```bash
pip install -r requirements.txt
playwright install chromium
```

3. Opcionalmente, copie `.env.example` para `.env` e ajuste as URLs do seu ambiente autorizado:

| Variável | Descrição |
|---|---|
| `GDOOR_BASE_URL` | Origem do sistema, por exemplo `https://app.gdoorweb.com.br` |
| `GDOOR_PRODUCTS_URL` | Endereço da tela de cadastro de produtos |

O usuário informa email e senha na tela de login ao abrir o aplicativo. Essas credenciais não são lidas nem armazenadas no `.env`.

## Arquivos XML

Na tela de consulta de produtos, selecione um XML de NF-e para validá-lo e copiá-lo para `notasXMLs/`; o original permanece no local escolhido. Uma cópia idêntica não é duplicada e arquivos diferentes com o mesmo nome recebem um sufixo. Essa pasta é ignorada pelo Git para evitar a publicação de documentos fiscais. O cadastro de produtos e a importação de nota permitem selecionar um XML diretamente.

Use somente arquivos fictícios ou dados devidamente anonimizados em demonstrações.

## Estrutura

- `main.py`: ponto de entrada e menu da aplicação.
- `src/nfe/`: leitura, interpretação e armazenamento local dos XMLs.
- `src/browser/`: autenticação e automação com Playwright.
- `tests/`: testes automatizados do parser e da lógica de importação.
- `notasXMLs/`: arquivos XML locais; não são enviados ao repositório.
- `dist/` e `build/`: artefatos gerados pelo empacotamento.
- `NFeAutoEntry.spec`: configuração usada pelo PyInstaller para gerar o executável.

## Execução

```bash
python main.py
```

Depois de abrir o Gdoor:

- **Consultar produtos no sistema**: consulta os produtos dos XMLs adicionados a `notasXMLs/` e mostra quais foram encontrados, o progresso e quantos não foram encontrados.
- **Cadastrar produtos**: selecione um XML. Antes de cadastrar, a aplicação procura cada produto pela descrição e, se necessário, pelo código. Só envia ao cadastro os produtos não encontrados. Se não conseguir consultar a lista do GDOOR, interrompe o processo para evitar cadastros duplicados.
- **Importar nota**: informe o identificador da nota e selecione o XML desejado. A aplicação preenche os itens procurando o produto pela descrição; se não encontrar, solicita a seleção manual. Revise os dados e salve a nota no GDOOR.

## Executável independente (Windows)

O arquivo `NFeAutoEntry.spec` gera um único `.exe` contendo a aplicação, as dependências Python e o Chromium do Playwright. Execute os comandos abaixo na pasta raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean .\NFeAutoEntry.spec
```

O resultado será `dist\NFeAutoEntry.exe`. A pessoa que usar o programa precisa baixar somente esse executável; email e senha são informados na tela de login. Como o navegador vai dentro do arquivo, o `.exe` será grande.

### Publicação do executável

Mantenha os comandos de compilação e o arquivo `.spec` no repositório para que o processo continue reproduzível, mas não adicione o `.exe` gerado ao código-fonte. Para distribuir uma versão, gere e teste o executável e anexe `dist\NFeAutoEntry.exe` como asset de uma **GitHub Release**. Antes de publicar, confirme que o pacote não contém XMLs, credenciais ou outros dados locais.

## Testes

Execute os testes automatizados com:

```bash
python -m unittest discover -s tests -v
```

## Segurança

- Email e senha são informados na tela de login e não são armazenados no arquivo `.env`.
- Arquivos `.env`, XMLs fiscais e certificados são ignorados pelo Git.
- Nunca reutilize senhas de produção em projetos de demonstração.
- A automação deve ser utilizada somente em sistemas e contas para os quais você tenha autorização.

## Aviso

Este projeto é fornecido para fins de estudo e demonstração. Ajustes nos seletores e no fluxo podem ser necessários conforme a versão do sistema utilizado.
