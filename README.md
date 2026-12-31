<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/imagens/abertura-escura.png">
    <img src="docs/imagens/abertura-clara.png" alt="Agente de vagas. Lê o seu currículo, procura em vários sites e marca as vagas que valem o seu tempo." width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/rtdiogo/agente-de-vagas/actions/workflows/testes.yml"><img src="https://github.com/rtdiogo/agente-de-vagas/actions/workflows/testes.yml/badge.svg" alt="Situação dos testes"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-1F3A4D" alt="Python 3.10 ou mais novo">
  <img src="https://img.shields.io/badge/Windows%20%7C%20Mac%20%7C%20Linux-1F3A4D" alt="Funciona em Windows, Mac e Linux">
</p>

<p align="center">
  <a href="#como-funciona">Como funciona</a> &nbsp;|&nbsp;
  <a href="#como-começar">Como começar</a> &nbsp;|&nbsp;
  <a href="#como-a-nota-é-calculada">A nota</a> &nbsp;|&nbsp;
  <a href="#onde-ele-busca">Onde busca</a> &nbsp;|&nbsp;
  <a href="#privacidade">Privacidade</a> &nbsp;|&nbsp;
  <a href="#perguntas-comuns">Perguntas</a>
</p>

Procurar emprego é abrir vários sites, todo dia, e ler dezenas de anúncios que não servem. Este agente faz essa parte por você, dentro do [Claude Code](https://claude.com/claude-code).

Ele serve para **qualquer área**: na primeira vez, o Claude conversa com você, lê o seu currículo e monta a busca. Foi feito para quem mora no Brasil.

## O que você recebe

**Uma planilha com as melhores vagas primeiro.** Cada vaga vem com nota de 0 a 100, link, motivo e o que pode atrapalhar. As colunas amarelas são suas: o agente não apaga o que você anotar.

<p align="center">
  <img src="docs/imagens/planilha.png" alt="Planilha com seis vagas de enfermagem, da nota 96 à mais baixa, com prioridade, andamento, anotações, ressalva e salário" width="100%">
  <br><sub>Algumas colunas da planilha, com vagas e empresas inventadas.</sub>
</p>

**Um aviso no Telegram quando surge uma vaga muito boa.** É opcional, e [leva poucos passos](#avisos-no-telegram). A partir de 85 pontos, ela chega com destaque e fica fixada na conversa.

<p align="center">
  <img src="docs/imagens/alerta.png" alt="Mensagem no Telegram: vaga excepcional, 96 pontos, Enfermeiro(a) de UTI Adulto, em Recife, com salário e motivo" width="420">
</p>

## Como funciona

```mermaid
flowchart TD
    A["<b>Conversa</b><br/>currículo, ramo, cargos, cidades e salário"] --> B["<b>Seu perfil</b><br/>guardado no seu computador"]
    B --> C["<b>Busca</b><br/>vários sites de uma vez"]
    C --> D["<b>Limpeza</b><br/>tira repetidas, vencidas e de outra área"]
    D --> E["<b>Nota</b><br/>0 a 100, conforme o que você quer"]
    E --> F["<b>Planilha</b><br/>todas as vagas que servem"]
    E --> G["<b>Telegram</b><br/>só as de 75 pontos ou mais"]
    F -. "você diz de quais gostou" .-> B
```

1. **Conversa.** O Claude pergunta uma coisa de cada vez e confirma o que entendeu do seu currículo.
2. **Busca.** O agente monta as palavras de busca para cada site, com os seus cargos e as suas cidades.
3. **Limpeza.** O que não serve vai para uma aba separada, com o motivo, para você conferir.
4. **Nota.** Cada anúncio é comparado com o que você sabe, onde quer trabalhar e quanto quer ganhar.
5. **Empresas.** O Claude pesquisa a reputação das empresas mais promissoras e guarda as fontes.
6. **Ajuste.** Você diz se se candidataria às primeiras vagas, e a nota passa a refletir o seu gosto.

## Como começar

Você precisa do [Claude Code](https://claude.com/claude-code), no aplicativo ou no terminal, do [Python](https://www.python.org/downloads/) 3.10 ou mais novo e do seu currículo.

1. **Baixe o projeto.** Clique no botão verde **Code**, depois em **Download ZIP**, e extraia numa pasta.
2. **Abra essa pasta** no Claude Code.
3. **Escreva `configurar`** e responda às perguntas.

O Claude vai perguntar:

| Assunto | Exemplo do que ele quer saber |
|---|---|
| **Currículo** | O arquivo em PDF ou Word, ou o texto. "Falta algo que não está nele?" |
| **Ramo de trabalho** | Continuar no mesmo, mudar ou os dois? |
| **Palavras-chave** | Quer buscar por títulos, como "analista fiscal" e "desenvolvedor python", ou só pelo currículo? Ele sugere alguns para você aceitar |
| **Quais vagas** | Cargos que não servem e o nível |
| **Tipos de vaga** | Home office ou presencial, cidades, CLT ou PJ, vagas de fora do Brasil |
| **Outros sites** | Quer acrescentar um site do seu ramo ou a página de vagas de uma empresa? |
| **Salário e empresa** | O mínimo que aceita e o tipo de empresa que procura |
| **O que falta** | "As vagas costumam pedir CNH. Você tem?" |

No fim, ele faz a primeira busca, mostra 10 vagas e ajusta a nota com a sua opinião.

### No dia a dia

| Escreva para o Claude | O que acontece |
|---|---|
| `busque vagas` | Uma busca completa, de 2 a 10 minutos |
| `quero mudar o que busco` | Refaz só a parte da conversa que mudou |
| `acrescente a palavra-chave analista fiscal` | Passa a buscar esse título também |
| `acrescente este site: (link)` | Testa o site e passa a buscar nele, ou deixa o link pronto para você abrir |
| `agende para as 8h e as 18h` | Busca sozinho, com o computador ligado e o Claude aberto |
| `quero avisos no Telegram` | Explica como criar o bot e ligar, como na seção abaixo |

### Avisos no Telegram

É opcional. Você cria o seu próprio bot, de graça, e só você recebe os avisos dele. Faça isto depois da conversa inicial:

1. No Telegram, abra o [@BotFather](https://t.me/BotFather), que é o bot oficial para criar bots, toque em **Iniciar** e envie `/newbot`.
2. Escolha um nome e um usuário terminado em `bot`, como `vagas_da_ana_bot`.
3. O BotFather manda uma chave. Copie e não mostre a ninguém, nem ao Claude: quem tem a chave controla o bot.
4. Abra o terminal na pasta do projeto. No Windows 11, clique com o botão direito dentro da pasta e escolha **Abrir no Terminal**.
5. Rode o comando abaixo. No Mac e no Linux, troque `python` por `python3`.

   ```
   python agente/avisar.py configurar
   ```

6. No Windows, aperte Enter, e ele pega a chave que você copiou. No Mac e no Linux, cole a chave e aperte Enter; ela não aparece na tela.
7. Abra o link que ele mostrar e toque em **Iniciar**, em até 5 minutos. Quando chegar a mensagem "Pronto!", está ligado.

O bot só envia avisos, não responde a mensagens. Chegam as vagas de 75 pontos ou mais, até 5 por busca, então é normal ele ficar quieto nos primeiros dias. Para desligar, rode `python agente/avisar.py esquecer`.

## Como a nota é calculada

| Parte | Pontos | O que olha |
|---|:---:|---|
| **Aderência** | 35 | Requisitos que você tem, área e nível |
| **Empresa** | 25 | Prêmios de bom empregador, porte, sinais de crise e afinidade com o que você quer |
| **Carreira** | 15 | Plano de carreira, treinamento e estabilidade |
| **Local** | 10 | Home office e cidades, na sua ordem |
| **Benefícios** | 8 | Saúde, alimentação, participação nos lucros e outros |
| **Salário** | 7 | Comparado ao seu mínimo. Se não for informado, sai da conta |

| Nota | Prioridade |
|:---:|---|
| 85 ou mais | Excepcional, com destaque no Telegram |
| 75 a 84 | Alta |
| 60 a 74 | Média |
| Menos de 60 | Baixa |

Requisito decisivo que falta, salário abaixo do mínimo ou cidade fora da sua lista viram **ressalva** e impedem a vaga de chegar à prioridade alta.

> **As notas começam baixas.** No começo, quase nada passa de 70, porque nenhuma empresa foi checada. O Claude checa algumas a cada busca, e as notas sobem.

## Onde ele busca

| Onde | Sites |
|---|---|
| **Brasil** | Gupy, Sólides, freehire (que reúne outros sites) e Indeed* |
| **Fora do Brasil**, se você quiser | Himalayas, Jobgether, Workable, Jobicy, We Work Remotely, GetOnBoard, HireLATAM e Solvo Global |
| **Páginas de empresas** | Amazon e as que usam o Greenhouse |
| **Os seus** | Sites que você acrescentar. Se o site não aceitar robôs, como o LinkedIn, o link da busca fica pronto na planilha |

\* Só com o conector do Indeed ligado no Claude.

O uso é pessoal: poucas buscas por dia, sem republicar anúncios. Às vezes um site para de responder; o agente avisa e segue com os outros.

## O que ele não faz

- **Não se candidata** nem escreve para empresas. Quem decide e envia é você.
- **Não entra** nas suas contas dos sites de vagas.
- **Não esconde** o que descartou. Fica na aba "Fora da lista", com o motivo.
- **Não substitui a leitura do anúncio.** A nota ajuda a escolher o que ler primeiro, e a reputação das empresas vem de pesquisa na web, que pode estar incompleta.

## Privacidade

- **No seu computador:** perfil, planilha e anotações. O `.gitignore` impede que esses arquivos, e o currículo em PDF ou Word, vão para o Git.
- **Para o Claude:** o currículo, o perfil e as suas respostas, como em qualquer conversa com ele.
- **Para os sites de vagas:** só as palavras da busca, como cargo e cidade.
- **Chave do Telegram:** fica fora do projeto. No Windows ela é criptografada; no Mac e no Linux, só o seu usuário lê o arquivo.

## Perguntas comuns

<details>
<summary><b>Preciso saber programar?</b></summary>
<br>

Não. Você conversa com o Claude em português. Ele roda os programas e explica o que fez.
</details>

<details>
<summary><b>É de graça?</b></summary>
<br>

O agente é. O Claude Code precisa de uma conta com acesso a ele, e cada busca usa uma parte do limite do seu plano.
</details>

<details>
<summary><b>Quero mudar de área. Funciona?</b></summary>
<br>

Sim. Conte isso na conversa inicial. Dá para buscar em mais de uma área ao mesmo tempo, com um peso e um nível para cada uma. Cada área ganha a sua aba na planilha.
</details>

<details>
<summary><b>Apareceu uma vaga ruim no topo. E agora?</b></summary>
<br>

Diga ao Claude qual foi e por quê. O agente só reconhece os requisitos que estão no seu perfil, então quase sempre basta acrescentar o que faltava.
</details>

<details>
<summary><b>O computador precisa ficar ligado?</b></summary>
<br>

Só para as buscas agendadas, com o aplicativo do Claude aberto. Se preferir, peça uma busca quando quiser.
</details>

## Para quem programa

<details>
<summary><b>Comandos e organização das pastas</b></summary>
<br>

```
pip install -r requirements.txt
python agente/perfil.py          # confere o perfil e mostra as buscas
python agente/rodar.py           # busca, dá nota e grava a planilha
python agente/testes/todos.py    # testes, sem internet
```

| Pasta ou arquivo | O que tem |
|---|---|
| `CLAUDE.md` | O que o Claude lê primeiro ao abrir a pasta |
| `.claude/skills/configurar` | O roteiro da conversa e a explicação do perfil |
| `.claude/skills/buscar` | Os passos de uma busca completa |
| `agente/` | Os programas: coleta, nota, planilha e avisos |
| `agente/exemplos/` | Três perfis inventados: enfermagem, marketing e desenvolvimento |
| `agente/testes/` | Testes, que rodam em Windows, Mac e Linux a cada mudança |

Para experimentar sem a conversa, copie um dos exemplos para `agente/perfil.json`. A única biblioteca usada é a `openpyxl`, que grava a planilha.
</details>

Achou um erro ou tem uma ideia? [Abra uma issue](https://github.com/rtdiogo/agente-de-vagas/issues). Não coloque nela o seu currículo, o seu perfil nem a chave do Telegram.
