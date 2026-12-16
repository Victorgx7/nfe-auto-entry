# NotaÁgil

Aplicativo desktop em Python para consultar produtos, cadastrar itens e auxiliar na importação de notas fiscais eletrônicas (NF-e) no GDOOR Web. A leitura dos arquivos XML é feita localmente; o preenchimento do sistema web é automatizado com Playwright.

> **Aviso:** este projeto é demonstrativo. Utilize a automação somente em sistemas e contas para os quais você tenha autorização. Não publique XMLs reais, credenciais, certificados ou dados de clientes.

## Recursos

- Consulta produtos do GDOOR usando os dados dos XMLs selecionados.
- Cadastra produtos que ainda não foram encontrados no sistema.
- Preenche uma nota a partir de um XML e permite selecionar manualmente produtos que não foram localizados.
- Mantém uma cópia local dos XMLs adicionados à consulta de produtos.
- Solicita email e senha na tela de login; não os armazena no arquivo `.env`.

## Requisitos

- Windows.
- Python 3.10 ou superior para executar a partir do código-fonte.
- Acesso autorizado ao GDOOR Web.
- Chromium instalado pelo Playwright para executar a aplicação em Python.

## Configuração do ambiente

Abra o PowerShell na pasta do projeto e crie um ambiente virtual:

```powershell
py -3 -m venv .venv
```

Instale as dependências e o navegador Chromium:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Opcionalmente, configure as URLs do ambiente autorizado. Copie o arquivo de exemplo:

```powershell
Copy-Item .env.example .env
```

Edite `.env` se necessário:

| Variável | Descrição |
| --- | --- |
| `GDOOR_BASE_URL` | URL base do sistema. |
| `GDOOR_PRODUCTS_URL` | URL da tela de cadastro/lista de produtos. |

O email e a senha são informados diretamente na interface. Não os coloque no `.env`.

## Executar

Com o ambiente configurado, inicie o aplicativo:

```powershell
.\.venv\Scripts\python.exe .\main.py
```

No NotaÁgil, você pode:

- **Consultar produtos:** selecionar XMLs e verificar quais produtos foram encontrados no GDOOR.
- **Cadastrar produtos:** selecionar um XML; o aplicativo procura cada item pela descrição e, se necessário, pelo código. Se não conseguir consultar os produtos existentes, interrompe o cadastro para evitar duplicidades.
- **Importar nota:** informar o identificador da nota e selecionar o XML. Produtos não localizados podem ser escolhidos manualmente. Confira os dados no sistema antes de salvar.

## Arquivos XML e dados locais

Na consulta de produtos, os XMLs selecionados são validados e copiados para `notasXMLs/`; os originais permanecem onde estavam. Cópias idênticas não são duplicadas, e arquivos diferentes com o mesmo nome recebem um sufixo. O cadastro de produtos e a importação de notas também permitem selecionar um XML diretamente.

A pasta `notasXMLs/`, arquivos `.env` e outros dados locais não devem ser enviados ao repositório. Para demonstrações e testes, use somente arquivos fictícios ou dados devidamente anonimizados.

## Gerar o executável (Windows)

O projeto inclui `NFeAutoEntry.spec`, configuração do PyInstaller que empacota o NotaÁgil, as dependências e o Chromium em um único executável. Com o ambiente virtual criado e as dependências do projeto instaladas, execute na raiz do repositório:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean .\NFeAutoEntry.spec
```

O resultado será `dist\NotaÁgil.exe`. Como o Chromium está incluído, o arquivo pode ser grande. Quem receber o executável não precisa instalar Python nem baixar o navegador separadamente; o login continua sendo feito pela interface do aplicativo.

Antes de distribuir, teste o executável e confirme que ele não contém XMLs, credenciais ou outros dados locais. Não adicione o binário gerado ao código-fonte; para distribuir uma versão, anexe `dist\NotaÁgil.exe` a uma GitHub Release.

## Testes

Execute os testes automatizados com:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Estrutura do projeto

| Caminho | Descrição |
| --- | --- |
| `main.py` | Inicialização da aplicação. |
| `src/gui/` | Interface desktop. |
| `src/nfe/` | Leitura e armazenamento local dos XMLs. |
| `src/browser/` | Automação do navegador com Playwright. |
| `tests/` | Testes automatizados. |
| `NFeAutoEntry.spec` | Configuração do PyInstaller. |
| `notasXMLs/` | Cópias locais de XMLs usados na consulta. |
| `dist/` e `build/` | Artefatos gerados ao empacotar o aplicativo. |

## Documentação do código

A explicação completa dos módulos, classes, funções, fluxos, threads e estrutura dos dados está em [`docs/CODIGO.md`](docs/CODIGO.md).

## Tecnologias

- Python
- CustomTkinter
- Playwright
- xmltodict
- python-dotenv
- PyInstaller
