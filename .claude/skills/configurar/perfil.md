# Campos de agente/perfil.json

Há três perfis inventados e completos em `agente/exemplos/`: enfermagem, marketing e desenvolvimento.

## Obrigatórios

| Campo | O que é |
|---|---|
| `areas` | Lista de áreas. Cada uma tem os campos da tabela seguinte |
| `niveis` | `{"de": "junior", "ate": "pleno"}`. Valores: `estagio`, `assistente`, `junior`, `pleno`, `senior`, `especialista`, `lideranca`, `gerencia` |
| `habilidades` | `{"Nome": {"tenho": 0 a 1, "termos": [...], "decisiva": true}}` |

### Cada área

| Campo | O que é |
|---|---|
| `nome` | Aparece na planilha. Com duas áreas ou mais, cada uma ganha uma aba |
| `pontos` | De 0 a 10, quanto a pessoa quer esta área. A preferida fica com 9 ou 10 |
| `palavras_chave` | Opcional. Cargos que a pessoa escolheu, como ela digitaria: `["analista fiscal", "analista tributário"]`. Cada um é buscado nos sites **e** basta no título para a vaga entrar; não repita em `titulos` nem em `buscas`. Sem `*`, sem `&` e sem nível. `[]` quer dizer que ela preferiu só o currículo |
| `titulos` | Palavras que, no título da vaga, bastam para ela entrar. Com `palavras_chave`, servem para as variações: `desenvolvedora python`, `escrita fiscal` |
| `titulos_se_combinar` | Títulos amplos demais, como "analista" ou "desenvolvedor*". Só entram se o texto citar ao menos 3 habilidades que a pessoa tem |
| `evitar_titulos` | Palavras que tiram a vaga da área, mesmo com o título certo |
| `buscas` | O que mais digitar nos sites brasileiros. Sem `palavras_chave`, de 2 a 5 por área; com elas, pode ficar vazio. Escreva como a pessoa digitaria, sem `*` e sem `&` |
| `buscas_em_ingles` | O mesmo para os sites de fora. Só é usado com `vagas_de_fora` |
| `nivel_ate` | Só se o limite desta área for diferente do geral. Ex.: pleno na área nova, sênior na atual |

### Como os termos funcionam

- Não diferenciam acento nem maiúsculas: `gestao de equipe` acha "Gestão de Equipe".
- Casam com a palavra inteira: `java` não acha "javascript".
- `*` vale por qualquer final: `enfermeir*` acha "enfermeiro", "enfermeira" e "enfermeiros".
- Sigla de até 3 letras **em maiúsculas** só casa em maiúsculas. Use nas que se confundem com palavras: `IA`, `TI`, `UTI`. As outras escreva em minúsculas: `sql`, `aws`.
- Cuidado com termo que aparece em outro sentido: `noturno` também acha "adicional noturno". Prefira `plantao noturno`.

### Habilidades

- `tenho`: 1 = domina; 0.7 = usa bem; 0.5 = conhece; 0.3 = noções; 0 = não tem.
- Inclua de 20 a 50, **também as que faltam**. O agente só percebe um requisito que esteja nesta lista: sem as lacunas, uma vaga impossível recebe nota alta.
- `decisiva: true`: sem isso a pessoa nem seria chamada. Se `tenho` for até 0.2 e o anúncio exigir, a vaga ganha a ressalva "Exige ..." e não passa de prioridade média.
- Junte sinônimos em uma habilidade só: `["trafego pago", "google ads", "meta ads"]`.
- Idiomas não entram aqui; use `idiomas`.

## Opcionais

| Campo | Padrão | O que é |
|---|---|---|
| `resumo` | | Uma frase sobre a busca, sem dados pessoais |
| `anos_de_experiencia` | 0 | Anos no ramo buscado, e não na vida toda |
| `idiomas` | `{}` | `{"ingles": 1, "espanhol": 0.5}`. A partir de 0.5, vaga nesse idioma não recebe ressalva. Aceita `ingles`, `espanhol`, `frances`, `alemao`, `italiano`, `japones`, `mandarim` |
| `contratos` | `["CLT"]` | Entre `CLT`, `PJ`, `temporário`, `estágio`, `trainee`, `aprendiz`, `freelance` |
| `pj_em_moeda_estrangeira` | `false` | Aceita PJ só quando a vaga paga em moeda de fora |
| `home_office` | aceita, 10 pontos | `{"aceita": true, "pontos": 10, "piso": 3500}` |
| `locais` | `[]` | Ver abaixo |
| `vagas_de_fora` | `false` | Busca em sites internacionais, só vagas remotas que aceitam o Brasil |
| `pcd` | `false` | `true` faz as vagas exclusivas para pessoas com deficiência entrarem sem ressalva |
| `evitar_titulos` | `[]` | Vale para todas as áreas |
| `preferencias` | `{}` | `{"quero": {"escala 12x36": ["12x36"]}, "evito": {"viagens": ["disponibilidade para viagens"]}}`. Cada item querido soma 1 ponto, até 3; cada item evitado tira 2, até 4 |
| `empresa_ideal` | | Frase usada para dar os pontos de afinidade na checagem das empresas |
| `idade_maxima_dias` | 60 | Vaga mais velha sai, a não ser que o prazo de inscrição esteja aberto |
| `max_alertas_por_busca` | 5 | Limite de mensagens no Telegram |
| `nota` | 85, 75 e 60 | Cortes: `{"excepcional": 85, "alta": 75, "media": 60}` |
| `copia` | `null` | `{"pasta": "C:/Users/.../Vagas", "a_partir_das": 17, "guardar_dias": 10}` |
| `sites` | `{}` | Buscas extras: `greenhouse` (nome da empresa em boards.greenhouse.io/NOME), `weworkremotely` (categoria do site, como `remote-programming-jobs`), `amazon` (termos), `freehire` (consulta pronta) e `outros` (sites que a pessoa acrescentou, ver abaixo) |

### Locais

```json
{"cidades": ["Recife", "Olinda"], "uf": "PE", "pontos": {"presencial": 9, "híbrido": 10}, "piso": 4000, "mudanca": false}
```

- Sem `cidades`, vale o estado inteiro.
- `pontos` vai de 0 a 10. Use `null` para a modalidade que a pessoa não aceita ali.
- `mudanca: true` faz a planilha lembrar que é preciso mudar de cidade.

### Outros sites

```json
"sites": {"outros": [
  {"nome": "Site do ramo", "enderecos": ["https://www.exemplo.com.br/vagas-de-{busca}"], "automatico": true},
  {"nome": "LinkedIn", "enderecos": ["https://www.linkedin.com/jobs/search/?keywords={busca}&location=Brasil"], "automatico": false}
]}
```

- `{busca}` vira cada palavra-chave e cada item de `buscas`. Com `"em_ingles": true`, vira cada item de `buscas_em_ingles`. Sem `{busca}`, a página é aberta uma vez por rodada.
- `automatico: true` só depois que `python agente/coleta_extra.py testar "ENDEREÇO" "cargo"` disser que dá. Lê a primeira página de resultados e abre até 6 anúncios novos por busca e 24 por site, com 3 segundos entre páginas; os outros ficam para a rodada seguinte. Se o site recusar, o agente para na hora e só volta na próxima rodada. Prefira até 3 sites assim.
- `automatico: false`, ou sem o campo: o agente não entra no site. Os links prontos saem na aba "Fontes" da planilha e no fim da rodada.
- `nome` não pode repetir um site que o agente já usa.

## Quantidade de buscas

`python agente/perfil.py` mostra o total. Fique abaixo de 150 por rodada: muitas buscas seguidas fazem os sites bloquearem. Cada palavra-chave é buscada em cada cidade e estado; se passar do limite, mostre à pessoa as mais parecidas entre si e pergunte qual tirar.
