# Dashboard Streamlit do Nautam

O `dashboard.py` é uma prova de conceito digital do framework HALE + HPG.
Ele executa o pipeline matemático implementado nos módulos Python do
repositório: endereçamento harmônico, Omnigrid, composição de sinal,
transformada rápida de Fourier (FFT) e verificações espectrais.

A seção de sinal usa leituras públicas reais do ONS (energia) e da SMTR (ônibus
do Rio de Janeiro). Se a fonte falhar, o painel avisa e não exibe valor
substituto. O canal é emulado em software; não há rádio nem outro hardware. O estágio de
maturidade é TRL 3: prova de conceito analítica e experimental em software.

## Escopo

O dashboard permite explorar parâmetros e observar resultados do modelo sem
representar uma implementação física do protocolo. Ele é diferente do
**Nautam Live**, painel servido separadamente em `/live` pela API do projeto.
O Nautam Live grava o histórico das fontes; o Streamlit é uma bancada interativa
para o pipeline matemático da prova de conceito.

## Componentes

| Componente | Função no dashboard |
| --- | --- |
| `hale_core/` | Pipeline de endereçamento HALE e funções psi |
| `hpg_core/` | Omnigrid, canais, sinais, FFT e verificação espectral |
| `dashboard.py` | Interface Streamlit |
| `dados_reais.py` | Leitura das fontes públicas, sem chave |
| `requirements.txt` | Dependências Python |
| `Dockerfile.dashboard` | Imagem local do dashboard na porta 8501 |

## Executar localmente

Na raiz do repositório:

```bash
pip install -r requirements.txt
streamlit run dashboard.py
```

A interface local fica em <http://localhost:8501>. O endpoint de integridade é
`GET /_stcore/health` no mesmo endereço.

### Executar com Docker

```bash
docker build -f Dockerfile.dashboard -t nautam-dashboard .
docker run --rm -p 8501:8501 nautam-dashboard
```

## Seções

| Seção | Conteúdo |
| --- | --- |
| Visão geral | Métricas da POC, camadas e tabela de canais |
| HALE Pipeline | Cálculo interativo com seleção da função psi |
| Omnigrid 2D | Visualização da grade bidimensional |
| Sinal com dados reais | Leituras ONS e SMTR no perfil HPM-D48 |

## Publicação documentada

O repositório registra a URL
[nautam-iot-protocol.streamlit.app](https://nautam-iot-protocol.streamlit.app/)
para o Streamlit Community Cloud. O aplicativo foi configurado para ler
`dashboard.py` na branch `master`.

A branch `main` é a fonte da verdade. O workflow
`.github/workflows/espelho-master.yml` mantém `master` como espelho somente
leitura de `main`, por avanço rápido e sem sobrescrita forçada. A URL e essa
configuração documentam o destino previsto; não constituem verificação de que
um deploy esteja ativo ou atualizado no momento da leitura.

Uma implantação em AWS permanece planejada e depende de aprovação de custo.
