# nautam_kit

Demonstração em Python, só com software, de dispositivos virtuais de uma loja
que se autenticam e trocam mensagens rastreáveis.

**Tudo aqui é virtual.** Não há aparelho, pessoa nem dado real: as leituras são
valores de exemplo, escritos em `cenario.json`. A maturidade é TRL 3 (nível de
maturidade tecnológica 3, numa escala de 1 a 9: prova de conceito). Nada foi
analisado por terceiros.

## O que é

Uma loja virtual com um hub (o ponto central) e dez dispositivos em duas
estações de atendimento. O cenário padrão percorre cinco passos:

1. o sensor de pele envia uma leitura;
2. uma recomendação chega de fora, como dado externo, e o hub a repassa à estação;
3. a balança pesa o recipiente;
4. o dispenser recebe o pedido e informa a dose;
5. o misturador recebe o pedido e informa a mistura.

O kit junta peças que já existem no repositório e acrescenta o que faltava entre elas:

| Peça | O que faz | Arquivo |
| --- | --- | --- |
| Plano de endereços | Cada dispositivo é uma razão do H16 (as 159 razões a/b com a e b de 1 a 16, em termos mínimos). O hub fica em 1/1. Cada papel é um galho da árvore de razões de `nautam_elo/arvore.py`. O endereço sozinho diz o papel e a estação. | `plano.json`, `enderecos.py` |
| Autenticação | Usa `Hub`, `Dispositivo` e `Sessao` de `security`, sem alterá-los. Toda mensagem passa por `selar` e `abrir`. O hub só troca de sessão quando o dispositivo confirma, com um "pronto", que está na nova. | `loja.py` |
| Meio | Transporte em memória, atrás de duas operações (`enviar` e `receber`). Outro meio é outra classe com as mesmas duas operações. | `meio.py` |
| Trilha de auditoria | Um registro por evento, preso ao anterior por SHA-256 (função que dá a um dado uma impressão digital), e um compromisso final autenticado por HMAC (código de autenticação de mensagem com chave). | `trilha.py` |
| Saída SenML | As medidas em SenML (listas de medições de sensores), no formato JSON (texto estruturado para troca de dados) da RFC 8428 (RFC é o nome das normas técnicas da internet). | `senml.py` |
| Ataques | Seis tentativas que precisam ser recusadas. | `ataques.py` |
| Capacidade | Quantos endereços cabem (contagem) e quanto tempo esta máquina leva (medida), em blocos separados. | `medida.py` |

## Como rodar em menos de 10 minutos

Precisa só de Python 3.10 ou superior. Não há nada a instalar.

```bash
git clone https://github.com/guilherme-machado-ceo/iot-protocol-hubstry.git
cd iot-protocol-hubstry
python3 -m nautam_kit                      # cenário padrão
python3 -m nautam_kit --ataques            # seis ataques recusados
python3 -m nautam_kit --dispositivos 50    # capacidade matemática e tempo medido
python3 -m nautam_kit --senml              # só as medidas, em SenML
python3 -m unittest discover -s tests/python -p 'test_kit*.py'  # os testes do kit
```

Para gravar a trilha e conferi-la depois:

```bash
python3 -m nautam_kit --saida saida
python3 -m nautam_kit verificar saida/trilha.jsonl saida/compromisso.json --chave saida/chave-do-compromisso.txt
python3 -m nautam_kit verificar saida/trilha.jsonl      # sem compromisso: verificação parcial
```

O comando `verificar` termina com código 0 se a trilha está íntegra e a
verificação foi completa, 2 se foi parcial e 1 se achou adulteração.

## O que se repete e o que muda

| Parte | De onde vem | Entre duas execuções |
| --- | --- | --- |
| Endereços, leituras, ordem dos eventos, instantes | `plano.json`, `cenario.json` e um relógio virtual | idêntica |
| Chaves, desafios, sessões, etiquetas, pseudônimo do perfil | módulo `secrets` do Python | sempre diferente |

Não há semente fixa. O perfil atendido é um pseudônimo aleatório
(`perfil-` e doze caracteres), sem ligação com pessoa alguma.

## Uso como biblioteca

```python
from nautam_kit import Loja, identificar, rodar_cenario, verificar

print(identificar("5/7"))                  # ('balanca', '1/4'): papel e estação, só pelo endereço

loja = Loja()                              # plano padrão, meio em memória, relógio virtual
loja.autenticar("3/5")                     # desafio, resposta e confirmação
medida = {"nome": "hidratacao", "unidade": "/", "valor": 0.41}     # valor virtual
lido = loja.do_dispositivo("3/5", "leitura_pele", {"medidas": [medida]})
print(lido["evento"], lido["medidas"])     # o que o hub abriu depois de conferir a etiqueta

r = rodar_cenario()                        # o cenário inteiro
print(r.senml[0])                          # primeiro registro SenML
laudo = verificar(r.loja.trilha.registros, r.compromisso, r.chave_compromisso)
print(laudo.texto())
```

## Plano de endereços

| Papel | Raiz do galho | Endereços utilizáveis |
| --- | --- | --- |
| hub | 1/1 | 1 (fixo) |
| estacao | 1/3 | 39 |
| sensor_pele | 3/5 | 12 |
| balanca | 3/4 | 18 |
| dispenser | 4/3 | 26 |
| misturador | 5/3 | 12 |

São 107 endereços de dispositivo, contados um a um. Nove estações têm endereço
em todos os papéis. O caminho que leva da raiz do papel ao dispositivo é o mesmo
que leva da raiz de `estacao` à estação dele: por isso `identificar("5/7")`
responde sem consultar tabela. No galho da balança há 26 razões, mas 8 delas
apontam para uma estação que não existe no H16 e são recusadas.

São recusados: razão fora do H16, razão fora dos termos mínimos, endereço
repetido, papel fora do intervalo, papel desconhecido e dispositivo de estação
ausente do plano.

Esses 107 são uma contagem de endereços. Não dizem quantos aparelhos funcionariam
juntos num meio físico.

## Trilha de auditoria: o que ela acusa e o que não acusa

Com trilha, compromisso e chave, `verificar` acusa registro alterado, removido
no começo, no meio ou no fim, acrescentado ou trocado de ordem.

Sem compromisso, a verificação é **parcial**. A corrente de resumos, sozinha,
não percebe a retirada dos últimos registros, nem um registro posto no fim, nem
uma trilha refeita por inteiro: qualquer pessoa pode recalcular os resumos.

O que continua sem proteção, mesmo com compromisso:

- quem tem a chave do compromisso pode refazer trilha e compromisso, e nada acusa;
- quem troca trilha e compromisso juntos, por um par antigo e verdadeiro, não é percebido;
- um evento que nunca foi registrado não deixa rastro;
- a trilha é escrita pelo mesmo programa que faz o papel de hub: ela prova
  coerência, e não que os fatos ocorreram;
- o compromisso só existe ao encerrar. Se o programa parar antes, fica só a
  corrente, e a verificação é parcial;
- nesta demonstração, a chave do compromisso é gravada na mesma pasta da trilha,
  para o exemplo caber em um comando. Num uso de verdade ela teria de ficar com
  outra pessoa ou em outro lugar.

## Saída SenML

Cada medida vira um registro, com o endereço Nautam no nome:

```json
{"bn": "https://hubstry.dev/nautam/virtual/h16/", "bt": 1798286400, "n": "3/5/hidratacao", "u": "/", "v": 0.41, "t": 5}
```

O nome completo é o nome base (`bn`) seguido do nome (`n`). O instante é o
instante base (`bt`) somado a `t`. Foram conferidos na RFC 8428: os caracteres
aceitos em nomes (seção 4.5.1), as unidades registradas (seção 12.1; por isso
massa em `kg` e proporção em `/`, já que `g` e `%` não são recomendadas para
quem produz) e os campos base (seção 4). O nome é um identificador: não se
afirma que o endereço abra uma página.

## Limites

- **Sem aparelho e sem rede.** O transporte é a memória do programa. Nenhum
  resultado daqui vale para rádio, áudio, cabo ou operação em loja.
- **Tempos medidos são desta máquina.** `--dispositivos N` mede uma execução,
  num processo só. Não é previsão de desempenho.
- **Mensagens autênticas, não secretas.** `security` não cifra o conteúdo: quem
  escuta o meio lê as medidas.
- **Estado só em memória.** Chaves, sessões, revogações e trilha somem quando o
  programa termina. `security` permite guardar rotações e revogações; esta
  demonstração não usa esse recurso, porque cada execução cria uma loja nova.
- **O endereço é o identificador de segurança.** A chave fica presa ao endereço.
  Revogar um dispositivo inutiliza o endereço dele enquanto o hub estiver em execução.
- **A recomendação é dado externo.** O kit a recebe pronta e não a calcula nem
  avalia. Não é orientação de saúde.
- **Cabeçalho da mensagem.** Para pôr sessão, contador e etiqueta na trilha, o
  kit lê o formato do cabeçalho em `security.hsl_auth._CABECALHO`, um nome
  interno. Se o formato mudar lá, `loja.cabecalho` precisa acompanhar.
- **Sem análise independente** de segurança, e sem medida de consumo, alcance ou
  comportamento com muitos aparelhos num meio físico.
