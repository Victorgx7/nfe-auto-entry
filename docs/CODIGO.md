# Documentação completa do código — NotaÁgil

## 1. Visão geral

O NotaÁgil é um aplicativo desktop para Windows feito em Python. Ele combina três responsabilidades:

1. **Ler NF-e em XML**.
2. **Usar uma interface gráfica** para escolher operações e informar dados de acesso.
3. **Automatizar o GDOOR Web** com Playwright.

As três operações disponíveis são:

- consultar quais produtos de vários XMLs já existem no GDOOR;
- cadastrar no GDOOR os produtos que ainda não existem;
- preencher uma nota fiscal no GDOOR a partir de um XML.

Fluxo geral:

```text
main.py
  -> cria janela CustomTkinter
  -> src/gui/app.py
       -> login
       -> src/browser/automation.py
            -> cria navegador Playwright
            -> cria uma sessão dedicada em uma thread
            -> executa consultas e cadastros na mesma página
       -> src/nfe/parser.py
            -> transforma XML em dicionários Python
       -> src/nfe/xml_storage.py
            -> valida e copia XMLs para notasXMLs/
```

O navegador não é criado pela interface diretamente. A interface cria `GDoorSession`, que inicia uma thread, abre o Chromium e permite que outras threads solicitem operações para essa página.

---

## 2. Estrutura do projeto

| Caminho | Finalidade |
| --- | --- |
| `main.py` | Ponto de entrada do programa. |
| `src/gui/app.py` | Interface gráfica e coordenação das três operações. |
| `src/browser/automation.py` | Login, Playwright, sessão do GDOOR e automação da tela. |
| `src/nfe/parser.py` | Conversão dos XMLs NF-e em estruturas Python. |
| `src/nfe/xml_storage.py` | Validação, cópia e remoção de XMLs da consulta. |
| `tests/` | Testes unitários das regras e integrações simuladas. |
| `NFeAutoEntry.spec` | Configuração de empacotamento com PyInstaller. |
| `NotaAgil.iss` | Configuração do Inno Setup para o instalador Windows. |
| `requirements.txt` | Dependências Python. |
| `.env.example` | Modelo das opções de URL do GDOOR. |
| `README.md` | Instruções rápidas de execução e empacotamento. |

Os diretórios `build/`, `dist/`, `.venv/` e `notasXMLs/` são artefatos locais. Não fazem parte da lógica principal e não devem conter dados reais distribuídos.

---

## 3. Dependências

### CustomTkinter

Fornece os componentes da janela: entradas, botões, abas visuais, barras de progresso e caixas de texto.

### Playwright

Controla o Chromium usado para abrir o GDOOR. O código usa a API síncrona `playwright.sync_api`.

### xmltodict

Converte o XML em um dicionário Python. Depois, `parser.py` seleciona e transforma apenas os campos necessários.

### python-dotenv

Carrega o arquivo `.env`. O projeto usa isso apenas para URLs. Email e senha não são armazenados no `.env`.

### PyInstaller

Empacota o programa em `NotaÁgil.exe`.

---

## 4. Inicialização

## `main.py`

```python
from src.gui.app import NFeAutoEntry
import customtkinter as ctk
```

O módulo importa a classe da interface e a biblioteca gráfica.

```python
if __name__ == "__main__":
```

Esse bloco só executa a inicialização quando o arquivo é iniciado diretamente. Assim, importar `main.py` como módulo não abre uma janela automaticamente.

Dentro do bloco:

1. `ctk.CTk()` cria a janela principal.
2. `NFeAutoEntry(root)` cria a tela de login e suas variáveis.
3. `root.mainloop()` entrega o controle da janela ao loop de eventos do CustomTkinter.

---

## 5. Interface gráfica

Arquivo: `src/gui/app.py`.

## Função `obter_pasta_notas()`

Decide onde os XMLs da consulta serão armazenados:

- em execução normal, usa a pasta raiz do repositório, dois níveis acima de `src/gui/app.py`;
- em executável PyInstaller, usa a pasta que contém o executável.

Retorna a `Path` correspondente a `notasXMLs`.

Isso permite que o executável tenha uma pasta de dados ao lado dele, em vez de tentar gravar dentro da pasta temporária usada pelo PyInstaller.

## Classe `NFeAutoEntry`

É a classe principal da interface. Todos os métodos abaixo pertencem a essa classe.

### `__init__(root)`

Inicializa:

- a janela;
- a sessão GDOOR;
- eventos de cancelamento e continuação;
- o estado de encerramento;
- a thread de abertura da sessão.

Também define:

- título `NotaÁgil`;
- tamanho inicial `900x600`;
- tamanho mínimo `750x500`;
- tema escuro;
- tema azul;
- ação de fechamento da janela.

Depois cria a tela de login.

### `criar_tela_login()`

Cria o formulário central com:

- título “Acesso ao Gdoor”;
- campo de email;
- campo de senha com caracteres mascarados;
- rótulo de mensagens;
- botão “Abrir Gdoor”.

O botão chama `abrir_gdoor()`.

### `limpar_container()`

Destrói todos os widgets filhos do container principal. É usada ao trocar telas ou ao abrir a interface após o login.

### `abrir_gdoor()`

Lê email e senha.

Se algum estiver vazio:

- mostra “Informe o email e a senha.”;
- não tenta iniciar o navegador.

Se estiverem preenchidos:

- desabilita o botão;
- muda o texto para “Abrindo Gdoor...”;
- limpa a mensagem anterior;
- inicia `executar_abertura_gdoor()` em uma thread separada.

O uso de thread evita bloquear o loop gráfico enquanto o navegador abre.

### `executar_abertura_gdoor(email, senha)`

Executado pela thread da tela de login.

Cria `GDoorSession(email, senha)`, inicia a sessão e chama `abrir()`. Depois agenda `criar_interface()` na thread da interface usando `root.after`.

Se o usuário fechar a aplicação durante a abertura, a nova sessão é encerrada.

Se ocorrer um erro:

- não fecha a aplicação;
- envia a mensagem para `mostrar_erro_login()` por `root.after`.

### `fechar_aplicacao()`

Inicia o encerramento seguro.

Altera `_encerrando` para impedir novas operações, ativa os eventos de cancelamento e desbloqueia eventuais esperas de correção manual.

Se existe uma sessão GDOOR:

- chama `sessao_gdoor.fechar()`.

Depois `_aguardar_fechamento()` verifica periodicamente se a thread e o navegador já encerraram.

### `_aguardar_fechamento()`

Executado a cada 100 ms pela interface.

Verifica:

- se a thread de abertura ainda existe;
- se a sessão continua ativa.

Somente quando ambas terminaram, chama `root.destroy()`.

### `mostrar_erro_login(mensagem)`

Atualiza o rótulo de erro e reativa o botão de abrir o GDOOR.

### `criar_interface()`

Troca a tela de login pela tela principal.

Cria:

- título “NotaÁgil”;
- subtítulo;
- três botões de operação;
- área de conteúdo;
- tela padrão de consulta de produtos.

Os botões chamam:

- `selecionar_produtos()`;
- `selecionar_cadastro_produtos()`;
- `selecionar_nota()`.

---

## 6. Tela de cadastro de produtos

### `selecionar_cadastro_produtos()`

Limpa o conteúdo atual e cria a tela de cadastro.

Ela contém:

- campo de seleção de XML;
- botão iniciar;
- botão parar;
- rótulo do XML;
- barra de progresso;
- status;
- caixa de texto com o progresso detalhado.

O campo `caminho_xml_cadastro` é criado e começa como `None`.

### `selecionar_xml_cadastro()`

Abre `filedialog.askopenfilename`.

Ao escolher um XML:

- guarda `Path(caminho_arquivo)`;
- mostra o nome do arquivo;
- atualiza o status;
- zera a barra;
- limpa a caixa de resultados;
- habilita “Iniciar cadastro”.

### `iniciar_importacao_produtos()`

Exige uma sessão ativa e um arquivo XML existente.

Configura o estado inicial:

- limpa o evento de cancelamento;
- desabilita seleção e início;
- habilita “Parar cadastro”;
- zera progresso;
- desabilita os outros módulos da interface.

A operação real começa em uma nova thread chamando `executar_importacao_produtos()`.

### `parar_importacao_produtos()`

Ativa `importacao_cancelada`.

Se houver uma pausa de correção manual, o evento dessa pausa também é liberado para que o fluxo possa finalizar.

A interface muda o botão para informar que o programa parará após o produto atual.

### `executar_importacao_produtos(caminho_arquivo)`

Executa `importar_produtos_no_sistema()` pela sessão GDOOR.

Também define `informar_progresso()`, que traduz estados técnicos em atualizações da interface:

- `consultando`;
- `existente`;
- `ausente`;
- `preparando`;
- `consulta_interrompida`;
- `processando`;
- `enviado`;
- `erro`;
- `interrompido`.

A função monta uma mensagem final considerando:

- quantidade de produtos já existentes;
- quantidade enviada;
- quantidade esperada;
- interrupção;
- consulta interrompida;
- ausência de produtos.

Erros são enviados para `finalizar_importacao_produtos()` com o marcador `erro=True`.

### `aguardar_correcao_cadastro(produto, erro)`

Cria um `threading.Event`, conecta o evento à interface e chama `solicitar_correcao_cadastro()`.

A thread da automação espera `evento.wait()`. Assim, ela pausa enquanto o usuário corrige o GDOOR manualmente.

Se o botão Continuar for acionado sem cancelamento, a função retorna `True`; se houver cancelamento, retorna `False`.

### `solicitar_correcao_cadastro(produto, erro)`

Informa qual produto apresentou problema e transforma o botão “Iniciar cadastro” em “Continuar”.

O botão passa a chamar `continuar_cadastro_produto()`.

### `continuar_cadastro_produto()`

Confirma a correção manual e libera o evento que estava bloqueando a automação.

### `finalizar_importacao_produtos(mensagem, erro)`

Restaura os controles da interface e mostra uma mensagem de sucesso ou falha.

O botão “Iniciar cadastro” volta ao estado normal ou desabilitado conforme o XML continua válido.

### `atualizar_progresso_cadastro(indice, total, produto, estado)`

Calcula a porcentagem da barra e escreve uma linha na caixa de resultados.

O estado `consultando` apenas relata a fase inicial. Os estados `existente` e `ausente` relatam o resultado individual da consulta. Já `processando`, `enviado` e `erro` pertencem ao cadastro efetivo.

---

## 7. Tela de consulta de produtos

### `selecionar_produtos()`

Cria a tela principal de consulta.

Contém:

- botão para selecionar XML;
- botão para remover XML;
- botão para parar a consulta;
- botão para iniciar;
- barra de progresso;
- rótulo “Consultados / Faltantes”;
- caixa de resultados colorida.

Também configura as marcas visuais:

- verde para existente;
- vermelho para inexistente.

### `adicionar_xml_notas()`

Abre o seletor de XML.

Chama `copiar_xml_para_notas()` e trata erros de:

- XML inválido;
- arquivo não encontrável;
- problema de leitura;
- XML sem produtos;
- problemas de sistema de arquivos.

Se o arquivo foi copiado, informa que foi validado e está pronto.

Se o mesmo conteúdo já existia, informa que o XML já estava disponível.

### `gerenciar_xml_notas()`

Lista os XMLs presentes em `notasXMLs/`.

Cria uma janela modal com um botão Remover para cada arquivo.

### `atualizar_lista()` — interno de `gerenciar_xml_notas()`

Recarrega a lista de arquivos da pasta.

Se não houver arquivos, mostra “Não há XMLs adicionados”.

### `remover_xml(arquivo)` — interno de `gerenciar_xml_notas()`

Pergunta confirmação com `askyesno`.

Chama `remover_xml_para_consulta()` e atualiza a lista.

Essa operação remove apenas a cópia da pasta da aplicação. O XML original permanece no local escolhido pelo usuário.

### `parar_consulta()`

Ativa `consulta_cancelada` e informa que a consulta está parando.

### `iniciar_consulta_produtos()`

Limpa o evento de cancelamento e prepara os componentes visuais.

Desabilita a seleção e a remoção durante a operação e inicia `executar_consulta_produtos()` em uma thread.

### `executar_consulta_produtos()`

Verifica:

- a existência da sessão GDOOR;
- a existência da página;
- a existência de pelo menos um XML em `notasXMLs`.

Depois chama `consultar_produtos_no_sistema()` pela sessão.

Passa dois callbacks:

- `callback`: adiciona cada resultado à caixa;
- `progress_callback`: atualiza quantidade consultada e faltantes.

Ao terminar, calcula totais e mostra uma conclusão.

### `atualizar_progresso_consulta(consultados, total, faltantes)`

Atualiza o rótulo e a barra de progresso.

### `atualizar_resultado(texto, finalizar=False, existe=None)`

Escreve no `CTkTextbox`.

Quando `existe` é informado:

- pinta o marcador como verde ou vermelho;
- mostra o nome do arquivo e o critério utilizado;
- colore o texto conforme o resultado.

Quando `finalizar=True`, reativa os controles da consulta.

### `finalizar_consulta(texto)`

Escreve o resumo final e garante que os controles sejam reativados.

---

## 8. Tela de importação de nota

### `selecionar_nota()`

Cria a tela com:

- campo do ID da nota;
- checkbox IBS/CBS;
- botão de seleção de XML;
- rótulo do XML;
- status;
- botão iniciar.

### `selecionar_xml_nota()`

Abre o seletor de XML e guarda o `Path` em `caminho_xml_nota`.

Habilita o botão Iniciar.

### `alternar_ibscbs()`

Mostra ou esconde `campos_adicionais` conforme o checkbox.

Atualmente não cria campos internos nessa área; o valor do checkbox é usado para ativar o preenchimento automático na automação.

### `limpar_conteudo()`

Remove os widgets atuais da área de conteúdo ao trocar de tela.

### `iniciar_importacao()`

Exige sessão ativa, ID da nota e XML válido.

Lê o estado da opção IBS/CBS.

Desabilita os botões de operação e inicia `executar_importacao_nota()` em uma thread.

### `aguardar_selecao_manual(produto)`

Usada quando o Playwright não encontra um produto pelo nome.

Cria um evento e agenda `solicitar_selecao_manual()` na thread da interface.

A automação espera até o usuário selecionar o produto no navegador GDOOR e clicar em Continuar.

### `solicitar_selecao_manual(mensagem)`

Mostra uma mensagem vermelha e troca o botão por “Continuar”.

### `continuar_importacao_manual()`

Confirma a seleção manual e libera o evento.

### `executar_importacao_nota(id_nota, caminho_xml, importar_ibscbs=False)`

Executa:

1. `ler_xml_nfe(caminho_xml)`;
2. `lancar_no_sistema()` pela sessão GDOOR;
3. passagem dos eventos de cancelamento e seleção manual.

Se terminar, informa que os dados devem ser conferidos antes do salvamento.

Se falhar, informa o erro.

### `finalizar_importacao(mensagem)`

Restaura os controles da tela e mantém o botão iniciar habilitado enquanto o XML continuar existindo.

### `mostrar_aviso_sessao()`

Escreve no console uma orientação para abrir o GDOOR antes da operação.

---

## 9. Leitura e interpretação de XML

Arquivo: `src/nfe/parser.py`.

## `ler_xml_nfe(caminho_arquivo)`

Usado na importação da nota fiscal.

Executa `xmltodict.parse()` em modo binário e localiza `infNFe` com `extrair_infnfe()`.

Normaliza `det`:

- se houver apenas um item, XMLtodict retorna um dicionário;
- se houver vários, retorna uma lista;
- o código transforma ambos em uma lista.

Para cada item:

- lê os dados de `prod`;
- lê imposto de `item["imposto"]`;
- lê a informação adicional do próprio item.

O dicionário retornado contém:

- `numero_nota`;
- `cnpj_emitente`;
- `valor_total`;
- `produtos`;
- `codigo_fiscal`, uma lista construída com um CFOP por produto.

Campos extraídos por produto:

- `codigo`;
- `nome`;
- `ean`;
- `ncm`;
- `unidade`;
- `quantidade`;
- `valor_unitario`;
- `codigo_fiscal`;
- `di`;
- `impostos`;
- `inf_adicional_produto`.

No documento XML, `CNPJ` tem prioridade sobre `CPF` para o emissor.

## `ler_produtos_xml(caminho_arquivo)`

Usado por consultas e cadastro.

Extrai itens de `infNFe`, mas evita duplicar produtos com o mesmo `cProd`.

O campo GTIN segue esta regra:

1. tenta `cEAN`;
2. se estiver vazio ou igual a `SEM GTIN`, tenta `cEANTrib`.

O resultado contém apenas os dados necessários ao cadastro:

- código;
- nome;
- GTIN;
- NCM;
- unidade;
- custo;
- DI;
- impostos;
- informação adicional.

## `extrair_infnfe(documento)`

Aceita dois formatos:

- XML com `<nfeProc><NFe>...`;
- XML com `<NFe>...`.

Retorna `infNFe`.

Se nenhum formato reconhecido aparecer, lança `ValueError`.

## `obter_texto(dicionario, chave, padrao="")`

Busca uma chave no dicionário.

Comportamento:

- chave inexistente: usa `padrao`;
- valor `None`: retorna string vazia;
- demais valores: convertem para `str()` e removem espaços laterais.

## `como_lista(valor)`

Normaliza campos XML que podem ser:

- ausentes (`None`);
- dicionário;
- lista.

Retorna uma lista sempre.

## `extrair_di(prod)`

Extrai declarações de importação do nó `<DI>`.

Cada DI pode conter:

- `nDI`;
- `dDI`;
- `xLocDesemb`;
- `UFDesemb`;
- `tpViaTransp`;
- `tpIntermediario`;
- `CNPJ`;
- `UFTerceiro`;
- `cExportador`;
- adições.

Cada adição contém:

- número da adição;
- sequência;
- código do fabricante.

O código também reconhece um possível erro ortográfico `cFrabrincante` como alternativa.

## `extrair_nodo_principal(dicionario, chave)`

Extrai grupos de imposto cujos XMLs podem ter um nome intermediário como `ICMS00`, `ICMS10`, `PISAliq` ou `COFINSAliq`.

O método encontra o primeiro valor que é dicionário dentro da chave principal.

## `extrair_impostos(imposto)`

Normaliza todos os tributos relevantes em uma estrutura fixa:

- ICMS;
- IPI;
- II;
- PIS;
- COFINS;
- IBS/CBS.

Para ICMS extrai origem, CST, base e alíquota.

Para IPI extrai CST, base e alíquota.

Para II extrai base, despesa aduaneira, imposto e IOF.

PIS e COFINS seguem CST, base e alíquota.

IBS/CBS inclui CST, classificação tributária e dados dos grupos UF, Município e CBS.

Isso evita que o restante do programa precise lidar diretamente com diferentes formatos intermediários do XML.

---

## 10. Armazenamento local de XML

Arquivo: `src/nfe/xml_storage.py`.

## `copiar_xml_para_notas(caminho_origem, pasta_notas)`

Valida o arquivo:

1. exige extensão `.xml`;
2. chama `ler_xml_nfe()` para validar o conteúdo;
3. exige pelo menos um produto;
4. cria `pasta_notas`;
5. decide o destino.

Se o destino já existe:

- compara o conteúdo com `filecmp.cmp(..., shallow=False)`;
- retorna o destino sem duplicar caso o conteúdo seja idêntico;
- se o conteúdo for diferente, usa nome com sufixo `_1`, `_2`, etc.

O arquivo original é copiado com `shutil.copy2()`, preservando metadados relevantes.

O retorno é `(destino, copiado)`, onde `copiado` indica se um novo arquivo foi criado.

## `remover_xml_para_consulta(caminho_xml, pasta_notas)`

Só aceita arquivos que:

- tenham extensão `.xml`;
- pertençam diretamente à pasta de notas;
- ainda existam no disco.

Se o arquivo estiver fora da pasta ou não existir, lança erro.

Caso válido, remove apenas a cópia.

---

## 11. Configuração e login

Arquivo: `src/browser/automation.py`.

## `carregar_configuracao()`

Carrega:

- `GDOOR_BASE_URL`;
- `GDOOR_PRODUCTS_URL`.

Usa o valor padrão `https://app.gdoorweb.com.br` caso a variável não exista.

A URL base é reduzida à origem:

- mantém protocolo;
- mantém host;
- remove caminho, parâmetros e fragmento.

Valida que o esquema seja `http` ou `https` e que exista host.

## `exigir_credenciais(email, password)`

Garante que email e senha não estejam vazios.

## `verificar_redirecionamento_atualizacao(page)`

Verifica se a página atual redirecionou para `/atualizacao-banco-de-dados`.

Nesse caso, lança uma instrução para concluir a atualização no GDOOR antes de tentar novamente.

## `fazer_login(page, email, password)`

Realiza o login em duas etapas:

1. aguarda o campo de email;
2. clica e digita o email;
3. envia o formulário;
4. aguarda o campo de senha;
5. digita a senha;
6. clica em Entrar;
7. espera o carregamento da rede;
8. verifica redirecionamento de atualização.

Os campos são preenchidos com delay para imitar entrada mais gradual.

## `abrir_navegador_maximizado(playwright)`

Inicia Chromium visível:

- `headless=False`;
- argumento `--start-maximized`.

Cria contexto sem viewport fixo (`no_viewport=True`) para aproveitar a janela maximizada.

Se a página não puder ser criada, fecha o navegador antes de propagar o erro.

---

## 12. Sessão Playwright em thread própria

## Classe `GDoorSession`

Mantém o estado da integração com o navegador.

### Atributos principais

- `email` e `password`;
- `playwright`;
- `browser`;
- `page`;
- fila `_solicitacoes`;
- evento `_pronto`;
- evento `_fechando`;
- lock `_fechar_lock`;
- `_erro`;
- `_thread`.

As credenciais vivem somente na memória da sessão. Não são gravadas em arquivo.

### `abrir()`

Inicia `_executar_sessao()` em uma nova thread.

Espera até 30 segundos pelo evento `_pronto`.

Se ocorrer erro ou a sessão fechar durante a abertura, lança `RuntimeError`.

### `_executar_sessao()`

É executada em background.

Primeiro:

1. carrega configuração;
2. inicia Playwright;
3. abre navegador e página;
4. navega para a lista de produtos;
5. verifica atualização do banco;
6. faz login.

Depois entra em um loop que:

1. lê uma operação da fila;
2. adiciona `page` aos argumentos nomeados;
3. executa a função solicitada;
4. envia `(“ok”, resultado)` ou `(“erro”, mensagem)` para a fila de resposta.

Uma solicitação com função `None` encerra o loop.

O bloco `finally` fecha navegador e Playwright.

### `_fechar_recursos()`

Limpa referências do browser e do Playwright, fecha o browser e para o Playwright.

### `executar(funcao, *argumentos, **palavras_chave)`

Coloca uma operação na fila da sessão.

Enquanto aguarda:

- consulta uma resposta a cada 100 ms;
- se a thread morrer, informa encerramento;
- se a resposta contém erro, lança `RuntimeError`;
- caso contrário, retorna o resultado.

Isso evita que várias threads da interface controlem o Playwright diretamente.

### `fechar()`

Marca a sessão como encerrando.

Se a thread estiver ativa, coloca uma solicitação especial na fila para que ela pare.

O método é protegido por lock para evitar dois fechamentos simultâneos.

### `ativa`

Propriedade que indica se a thread da sessão ainda está viva.

---

## 13. Busca e seleção de produtos na nota

## `abrir_consulta_produtos(page=None)`

Navega para a URL configurada da lista de produtos e espera a rede ficar ociosa.

## `buscar_produto_por_descricao(page, produto, aguardar_selecao_manual=None)`

Localiza o campo `combobox` chamado Produto.

Preenche com o nome do XML e procura uma opção cujo texto contenha esse nome.

Se encontra:

- espera até aparecer;
- clica na primeira opção correspondente.

Se não encontra e existe callback manual:

- chama `aguardar_selecao_manual(produto)`;
- retorna `False`.

Sem callback manual, lança `RuntimeError`.

## `aguardar_confirmacao_salvamento(page, produto)`

Procura uma mensagem “salvo com sucesso” em `.cdk-overlay-container`.

Espera até 10 segundos.

Se não aparecer, interpreta que o GDOOR não confirmou o cadastro e lança erro.

---

## 14. Importação de nota fiscal

## `lancar_no_sistema(...)`

Função principal para preencher uma NF-e existente no GDOOR.

Parâmetros principais:

- `dados_nota`;
- `id_nota`;
- `page`;
- `aguardar_selecao_manual`;
- `stop_event`;
- `importar_ibscbs`;
- credenciais, usadas pelo modo independente sem sessão.

Com uma `page` já aberta:

1. exige ID da nota;
2. navega para `/movimentos/nf-e/saidas/<id>/editar`;
3. verifica atualização do banco;
4. percorre os produtos da nota;
5. antes de cada produto verifica cancelamento;
6. clica no botão “Adicionar produto (Insert)”;
7. busca o produto pela descrição;
8. aguarda a seleção de uma opção;
9. converte a quantidade para o formato brasileiro;
10. limpa e digita a quantidade;
11. confirma que o campo não ficou vazio;
12. abre a aba Tributos;
13. preenche CFOP;
14. opcionalmente preenche IBS/CBS;
15. clica em Confirmar.

A função não salva a nota inteira. Ela apenas informa que o preenchimento terminou e deixa o usuário conferir e salvar no GDOOR.

No modo sem `page`, abre Playwright, faz login e chama a mesma função recursivamente com a página criada.

## Conversão da quantidade

Se a quantidade Decimal é inteira, envia apenas o número inteiro.

Se decimal:

- usa `format(..., "f")`;
- remove zeros finais;
- troca ponto por vírgula.

Exemplo: `1.500` vira `1,5`.

---

## 15. Preenchimento de IBS/CBS

## `preencher_ibscbs(page, produto)`

Abre a seção e lê os dados normalizados em `produto["impostos"]["IBSCBS"]`.

Exige:

- CST;
- código de classificação tributária;
- alíquota UF;
- alíquota Município.

Depois:

1. seleciona CST;
2. seleciona classificação tributária;
3. abre o grupo IBS UF;
4. preenche a alíquota UF;
5. abre o grupo IBS Município;
6. preenche a alíquota Município.

Se algum dado estiver ausente, lança erro listando exatamente os campos faltantes.

## `abrir_secao_ibscbs(page)`

Primeiro verifica se `mat-select[name="ibs_cbs_cst"]` já está visível.

Caso contrário, procura controles pelo role:

- aba;
- botão;
- texto exato.

Quando encontra, clica e aguarda o campo CST aparecer por até cinco segundos.

## `preencher_aliquota_ibscbs(page, nome_grupo, seletor, valor, nome_produto)`

Clica no botão do grupo, aguarda o campo, verifica se está habilitado, converte o valor para formato brasileiro e chama `fill()`.

O campo precisa continuar preenchido; caso contrário, lança erro.

## `selecionar_opcao_tributo(page, nome_campo, valor, usar_ultimo=False)`

Para CST usa o seletor específico `mat-select[name="ibs_cbs_cst"]`.

Para classificação tributária procura os placeholders de `mat-select`.

Abre o seletor e procura uma opção que comece com o valor informado.

`usar_ultimo=True` é usado no CST para preferir o último placeholder correspondente.

---

## 16. Consulta de produto no GDOOR

## `normalizar_texto(valor)`

Usada para comparar nomes independentemente de diferença visual.

Processo:

1. transforma em string;
2. aplica decomposição Unicode NFKD;
3. remove sinais diacríticos;
4. converte para minúsculas;
5. substitui caracteres não alfanuméricos por espaço;
6. remove espaços duplicados.

Exemplo: `CAFÉ Torrado` vira `cafe torrado`.

## `texto_da_linha_corresponde(termo_normalizado, texto_normalizado)`

Aceita uma correspondência exata ou uma linha começando por código numérico seguido do termo.

Isso impede correspondências parciais como buscar “água” dentro de “aguardente”.

## `formatar_contagem_correspondencias(quantidade)`

Transforma quantidade em texto humano:

- `1` vira `1 ocorrência`;
- `2` vira `2 ocorrências; 1 duplicata`;
- `3` vira `3 ocorrências; 2 duplicatas`.

## `gdoor_oferece_cadastro_produto(page, termo_normalizado, mensagem_sem_resultado)`

Procura diálogos ou overlays que ofereçam um botão de cadastro.

Só retorna verdadeiro quando o texto do diálogo contém o termo pesquisado.

Isso evita confundir uma janela anterior com o produto atual.

## `gdoor_informa_nenhum_resultado(page, termo_normalizado)`

Procura o heading cujo texto começa com “Nada encontrado com”.

Compara o texto normalizado integralmente com `nada encontrado com <termo>`.

Esse resultado é considerado definitivo.

## `encontrar_campo_busca(page)`

Procura o campo de pesquisa usando uma lista de seletores.

A prioridade inclui:

- `Pesquisar`;
- `Buscar`;
- `Filtrar`;
- `Nome`;
- `Código`;
- campos `search`;
- campos matriciais com `matinput`;
- campos textbox;
- campos textuais comuns.

Somente retorna um candidato que esteja visível.

Se nenhum campo é encontrado, a consulta não pode continuar automaticamente.

## `consultar_produto_na_lista(page, termo, timeout_segundos=10, stop_event=None)`

Realiza uma consulta individual.

Etapas:

1. valida o termo;
2. encontra o campo de busca;
3. normaliza o termo;
4. define um prazo;
5. limpa a pesquisa anterior;
6. clica no campo;
7. seleciona todo o conteúdo;
8. preenche o novo termo;
9. dispara os eventos `input` e `change`;
10. procura o botão Pesquisar/Buscar/Filtrar;
11. executa a pesquisa.

Enquanto estiver dentro do prazo:

- verifica cancelamento;
- verifica heading “Nada encontrado”;
- coleta linhas e células visíveis;
- compara nomes;
- conta correspondências exatas;
- como fallback, faz uma varredura no DOM;
- espera até 100 ms e repete.

Retorna:

- `0` se não encontrou;
- `1` ou mais para quantidade de correspondências.

### Proteções

- não usa correspondência parcial;
- ignora diálogos antigos;
- ignora cabeçalhos de resultado para outro produto;
- pode ser cancelada por `stop_event`;
- respeita timeout;
- limpa a pesquisa antes de terminar.

## `produto_ja_cadastrado(page, produto)`

Verifica se existe campo de pesquisa.

Se não houver, lança erro para impedir cadastro duplicado ou envio sem confiança.

Caso contrário, consulta apenas pelo nome e transforma o resultado em booleano.

## `consultar_produtos_no_sistema(...)`

Orquestra várias consultas.

Parâmetros principais:

- caminhos dos XMLs;
- `callback`;
- `page`;
- `stop_event`;
- `progress_callback`;
- credenciais opcionais.

Para cada arquivo:

1. chama `ler_produtos_xml()`;
2. forma uma lista de `(caminho, produto)`;
3. consulta o nome na página;
4. registra encontrado ou não encontrado;
5. conta duplicatas;
6. envia resultado ao callback;
7. envia progresso.

Cada resultado possui:

- `arquivo`;
- `codigo`;
- `nome`;
- `existe`;
- `quantidade_correspondencias`;
- `duplicados`;
- `texto`.

Se `page` já existe, usa a página da sessão.

Caso contrário, inicia Playwright próprio, faz login e usa uma nova página.

---

## 17. Cadastro automático de produtos

## `unidade_padrao_corresponde_opcao(texto_opcao)`

Aceita opções no formato `UNID - UNIDADE`.

Só aceita texto normalizado começado por `UNID` e descrição iniciada por `UNIDADE`.

## `codigo_origem_corresponde_opcao(texto_opcao, codigo_origem)`

Divide a opção pelo hífen e compara o código antes dele com a origem ICMS do XML.

## `normalizar_codigo_ncm(valor)`

Remove tudo que não é número do NCM.

## `formatar_custo_xml(valor)`

Converte o custo XML em `Decimal`, limita a duas casas decimais e arredonda com `ROUND_HALF_UP`.

Depois retorna no formato brasileiro com vírgula.

Valores inválidos ou não finitos lançam `ValueError`.

## `decimalizar_valor_campo(valor)`

Remove caracteres não numéricos.

Se houver vírgula:

- remove pontos;
- troca vírgula por ponto.

Retorna `Decimal` ou `None`.

## `preencher_campo_monetario(page, seletor, valor, descricao, codigo)`

Usado para custo de compra.

Exige que o XML forneça o valor.

Formata o custo e depois:

1. localiza o campo;
2. espera ficar visível;
3. rola até ele;
4. seleciona o conteúdo;
5. digita com delay;
6. sai do campo;
7. lê e compara o valor aplicado.

Se o GDOOR modificar ou não aceitar o valor, lança erro.

## `selecionar_opcao_dropdown(page, seletor, corresponde, descricao)`

Abre um `mat-select`, varre opções e usa a função `corresponde`.

Exige exatamente uma opção correspondente.

Se encontrar mais ou menos de uma, fecha o dropdown e lança `RuntimeError`.

## `preencher_dados_produto(page, produto)`

Preenche o formulário de novo produto:

1. nome;
2. unidade padrão;
3. GTIN, quando disponível;
4. custo de compra;
5. origem ICMS;
6. NCM.

Para NCM remove formatação antes de comparar o valor aplicado.

Se o GTIN não puder ser aplicado, lança erro.

## `salvar_produto(page, produto)`

Busca o botão `Salvar`, verifica se está habilitado e clica.

Depois espera pela confirmação de sucesso.

## `preencher_campos_iniciais_produto(page, produto, aguardar_correcao_manual=None)`

Navega para `/cadastros/produtos/novo`.

Tenta preencher os dados.

Se houver erro:

- sem callback, propaga o erro;
- com callback, pausa para correção manual;
- se o callback retornar `False`, lança `InterruptedError`.

Após resolver ou preencher normalmente, chama `salvar_produto()`.

## `importar_produtos_no_sistema(...)`

Orquestra o cadastro completo.

Etapas:

1. lê produtos com `ler_produtos_xml()`;
2. informa quantidade encontrada;
3. abre a lista de produtos;
4. consulta cada produto pelo nome;
5. separa produtos existentes e ausentes;
6. envia callbacks de progresso;
7. interrompe antes do cadastro se o usuário cancelou;
8. cadastra apenas produtos ausentes;
9. aguarda correção manual em caso de erro;
10. retorna a lista de produtos efetivamente enviados.

O programa consulta todos os produtos antes de iniciar o cadastro. Isso reduz o risco de cadastrar itens já existentes.

Se o campo de busca não puder ser identificado, a proteção interna impede o envio.

O modo com `page=None` abre Playwright próprio e faz login. Porém, esse modo de demonstração também contém uma rotina interativa que imprime os produtos e aguarda Enter para cada consulta.

---

## 18. Arquitetura das threads

## Threads da interface

A interface usa `threading.Thread(daemon=True)` para operações longas:

- abertura do GDOOR;
- consulta de produtos;
- cadastro de produtos;
- importação de nota.

Os widgets do CustomTkinter não são alterados diretamente pelas threads. O código usa `root.after(0, ...)` para executar atualizações na thread da interface.

## Sessão do GDOOR

`GDoorSession` possui sua própria thread não daemon.

As operações são transmitidas por `Queue`, mantendo todas as chamadas Playwright em uma única thread dedicada.

Cada operação espera uma resposta antes de continuar:

```text
thread da interface
  -> GDoorSession.executar()
  -> coloca operação na fila
  -> thread do GDoor executa na página
  -> retorna resultado pela fila
  -> thread da interface continua
```

## Eventos

`threading.Event` controla cancelamento e pausas:

- `consulta_cancelada`;
- `importacao_cancelada`;
- `importacao_nota_cancelada`;
- `evento_continuar_cadastro`;
- `evento_continuar_importacao`.

O evento permite que o usuário solicite interrupção sem fechar o navegador imediatamente.

---

## 19. Encerramento seguro

Ao fechar a janela:

1. `_encerrando` é marcado;
2. todos os eventos de cancelamento são ativados;
3. eventuais esperas de correção são liberadas;
4. a sessão GDOOR recebe `fechar()`;
5. a interface continua verificando a sessão;
6. a janela só é destruída quando a thread e o navegador terminarem.

Isso evita destruir a interface enquanto callbacks ainda tentam atualizar widgets.

---

## 20. Empacotamento

## `NFeAutoEntry.spec`

Arquivo usado pelo PyInstaller.

Principais ações:

1. coleta todos os dados e hooks de `customtkinter`;
2. coleta dados e hooks de `playwright`;
3. lê `browsers.json` para descobrir a revisão instalada do Chromium;
4. procura Chromium em `%LOCALAPPDATA%\ms-playwright\chromium-<revisão>`;
5. falha com instrução clara caso Chromium não esteja instalado;
6. empacota os arquivos em `ms-playwright/...`;
7. cria o executável com nome `NotaÁgil`;
8. usa `assets\IconNotaAgil.ico`;
9. configura `console=False`, criando um executável gráfico sem console.

No código da automação, `sys.frozen` ativa o uso de `_MEIPASS` e `ms-playwright` como localização dos navegadores.

## `NotaAgil.iss`

Arquivo Inno Setup que gera o instalador.

O programa é instalado em:

```text
%LOCALAPPDATA%\Programs\NotaÁgil
```

O instalador:

- copia `dist\NotaÁgil.exe`;
- cria atalho no menu Iniciar;
- opcionalmente cria atalho na área de trabalho;
- pode abrir o programa ao terminar;
- define o ícone do desinstalador.

O instalador é produzido em `dist\installer\NotaÁgil-Setup.exe`.

---

## 21. Dados retornados

## Produto extraído de XML

Formato principal usado no cadastro:

```python
{
    "codigo": "...",
    "nome": "...",
    "ean": "...",
    "ncm": "...",
    "unidade": "...",
    "valor_unitario": "...",
    "di": [...],
    "impostos": {
        "ICMS": {...},
        "IPI": {...},
        "II": {...},
        "PIS": {...},
        "COFINS": {...},
        "IBSCBS": {...},
    },
    "inf_adicional_produto": "...",
}
```

## Dados completos da nota

```python
{
    "numero_nota": "...",
    "cnpj_emitente": "...",
    "valor_total": "...",
    "produtos": [...],
    "codigo_fiscal": [...],
}
```

## Resultado da consulta

```python
{
    "arquivo": "nota.xml",
    "codigo": "...",
    "nome": "...",
    "existe": True,
    "quantidade_correspondencias": 1,
    "duplicados": 0,
    "texto": "texto exibido na interface",
}
```

---

## 22. Estados e decisões principais

### Produto existente

Há uma correspondência exata pelo nome na lista do GDOOR.

O produto não é enviado para o cadastro.

### Produto ausente

Nenhuma correspondência exata foi encontrada.

O produto entra na lista de cadastro.

### Produto não localizado na nota

O usuário precisa selecionar manualmente no GDOOR.

A automação pausa até clicar em Continuar.

### Cadastro interrompido

O cancelamento é observado entre produtos.

O produto atualmente em execução pode terminar antes da thread sair.

### Consulta indisponível

Quando não encontra o campo de busca, o programa não assume que o produto é inexistente.

Ele interrompe ou exige ação manual para evitar duplicidade.

---

## 23. Tratamento de erros

Os métodos usam principalmente `RuntimeError`, `ValueError`, `KeyError`, `OSError`, `TypeError`, `InterruptedError` e `ExpatError`.

A interface captura erros em cada operação e mostra mensagens ao usuário.

Partes que dependem de elementos externos:

- timeout de elementos Playwright;
- carregamento da página;
- mudança de interface do GDOOR;
- campos desabilitados;
- falta de confirmação de salvamento;
- campos não encontrados.

Essas falhas devem ser exibidas com contexto, não apenas com o nome técnico da exceção.

---

## 24. Segurança e dados sensíveis

O sistema não deve receber XML reais em demonstrações públicas.

Email e senha:

- são informados na interface;
- não são adicionados ao `.env`;
- ficam apenas na memória da sessão.

URLs podem ser definidas no `.env`, mas credenciais não devem ser incluídas nele.

Arquivos XML podem conter dados fiscais de emitente, clientes e produtos.

Por isso, o projeto:

- mantém XMLs somente na pasta local `notasXMLs`;
- não envia XML automaticamente para nenhum terceiro;
- permite remover cópias locais;
- recomenda usar dados fictícios em testes.

---

## 25. Testes automatizados

Executar:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Cada arquivo testa uma área.

| Arquivo | O que cobre |
| --- | --- |
| `test_automation_config.py` | URLs válidas e redirecionamento de atualização do banco. |
| `test_browser_session.py` | abertura maximizada, login e encerramento da sessão. |
| `test_gui_shutdown.py` | encerramento seguro e liberação de esperas. |
| `test_ibscbs.py` | abertura da seção e preenchimento de IBS/CBS. |
| `test_nota_product_lookup.py` | busca e seleção manual de produto na nota. |
| `test_nota_xml_import_selection.py` | seleção e início da importação pelo XML. |
| `test_note_import_cancellation.py` | cancelamento após seleção manual. |
| `test_product_import_fields.py` | unidade, origem, NCM, custo, GTIN e fluxo de cadastro. |
| `test_product_query_progress.py` | progresso da consulta de vários produtos. |
| `test_product_query_snapshot.py` | correspondência exata, duplicatas e cancelamento. |
| `test_product_save_confirmation.py` | confirmação ou falha de salvamento. |
| `test_xml_storage.py` | cópia, nomes duplicados, conteúdo idêntico e remoção. |

A suíte existente cobriu **46 testes**, todos aprovados na validação realizada.
