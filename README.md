# Agente de vagas

Um agente que lê o seu currículo, pergunta o que você procura, busca vagas em vários sites e entrega uma planilha com as melhores primeiro. Se quiser, ele avisa no Telegram quando surge uma vaga muito boa.

Serve para qualquer área: na primeira vez, o Claude faz uma entrevista e monta a busca para você. Foi feito para quem mora no Brasil.

## O que você precisa

- [Claude Code](https://claude.com/claude-code), no aplicativo do Claude ou no terminal
- [Python](https://www.python.org/downloads/) 3.10 ou mais novo
- O seu currículo em PDF ou Word, ou o texto dele

## Como começar

1. Baixe o projeto: botão verde **Code**, depois **Download ZIP**, e extraia numa pasta. Ou use `git clone`.
2. Abra essa pasta no Claude Code.
3. Escreva **configurar**.

O Claude vai perguntar:

1. **O seu currículo**, e se entendeu certo o que você sabe fazer
2. **O ramo de trabalho**: continuar no mesmo, mudar ou os dois
3. **Quais vagas**: cargos que servem, cargos que não servem e o nível
4. **Tipos de vaga**: home office, híbrido ou presencial, cidades, CLT ou PJ, vagas de fora
5. **Salário mínimo** e que tipo de empresa você procura
6. **O que costuma ser pedido e você não tem**, para não receber vaga impossível

Depois ele faz a primeira busca, mostra 10 vagas e pergunta se você se candidataria. Com as respostas, acerta a nota.

## No dia a dia

| Escreva para o Claude | O que acontece |
|---|---|
| busque vagas | Uma rodada completa, de 2 a 10 minutos |
| quero mudar o que busco | Refaz só a parte da entrevista que mudou |
| agende para as 8h e as 18h | Busca sozinho, com o computador ligado e o Claude aberto |
| quero avisos no Telegram | Explica como criar o bot e ligar |

O resultado fica em `VAGAS.xlsx`, na pasta do projeto. Anote o que quiser nas colunas amarelas: o agente não apaga.

## Como a nota funciona

| Parte | Pontos | O que olha |
|---|---|---|
| Aderência | 35 | Requisitos que você tem, área e nível |
| Empresa | 25 | Prêmios de bom empregador, porte, sinais de crise e afinidade com o que você quer |
| Carreira | 15 | Plano de carreira, treinamento, estabilidade |
| Local | 10 | Home office e cidades, na sua ordem |
| Benefícios | 8 | Saúde, alimentação, lucros e outros |
| Salário | 7 | Comparado ao seu piso. Se não for informado, sai da conta |

**Alta** é 75 ou mais, **média** é 60 a 74, **baixa** é menos de 60. A partir de **85**, a vaga é excepcional e chega com destaque no Telegram. Requisito decisivo que falta, salário abaixo do piso ou cidade fora da lista viram ressalva e seguram a nota.

No começo quase nada passa de 70, porque nenhuma empresa foi checada ainda. O Claude checa algumas a cada rodada, e as notas sobem.

## Onde ele busca

- **Brasil:** Gupy, Sólides, freehire (que reúne outros sites) e Indeed, este só com o conector do Indeed ligado no Claude
- **De fora, se você quiser:** Himalayas, Jobgether, Workable, Jobicy, We Work Remotely, GetOnBoard, HireLATAM e Solvo Global
- **Páginas de empresas:** Amazon e as que usam o Greenhouse

O uso é pessoal: poucas buscas por dia, sem republicar os anúncios. Os sites mudam, e às vezes um deles para de responder. O agente avisa e segue com os outros.

## Privacidade

- Currículo, perfil, planilha e anotações ficam no seu computador, e o `.gitignore` impede que vão para o Git. O Claude lê o currículo para montar o perfil, como qualquer arquivo que você abre com ele.
- Aos sites vão só as palavras da busca, como cargo e cidade.
- A chave do Telegram fica fora do projeto. No Windows ela é criptografada; no Mac e no Linux, só o seu usuário lê o arquivo.
- O agente não se candidata nem escreve para empresas. Quem decide e envia é você.

## Limites

- A nota é uma ajuda para escolher o que ler primeiro. Leia o anúncio antes de se candidatar.
- O agente só reconhece os requisitos que estão no seu perfil. Se uma vaga ruim aparecer no topo, diga ao Claude o motivo e ele ajusta.
- Reputação de empresa vem de pesquisa na web e pode estar incompleta ou desatualizada.

## Para quem programa

```
pip install -r requirements.txt
python agente/perfil.py          # confere o perfil e mostra as buscas
python agente/rodar.py           # busca, dá nota e grava a planilha
python agente/testes/todos.py    # testes, sem internet
```

Há três perfis inventados em `agente/exemplos/`. Para experimentar, copie um deles para `agente/perfil.json`.
