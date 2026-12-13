// Séries do Nautam Live. Escolhidas pela qualificação de 03/11/2026
// (deploy/live/qualificar-openaq.sh US): monitores oficiais AirNow, fixos,
// ativos e com licença de domínio público. No Brasil, 0 de 113 estações da
// OpenAQ eram elegíveis; o Brasil entra pelo ONS (energia).
export const SERIES_OPENAQ: { location: number; parameter: string }[] = [
  { location: 162, parameter: 'pm25' },
  { location: 162, parameter: 'o3' },
  { location: 212, parameter: 'pm10' },
  { location: 212, parameter: 'no2' },
  { location: 213, parameter: 'pm25' },
  { location: 215, parameter: 'o3' },
  { location: 216, parameter: 'no2' },
  { location: 217, parameter: 'pm25' },
]

// Balanço de energia horário do ONS, sistema nacional (SIN). Licença CC BY 4.0.
export const SERIES_ONS: { subsistema: string; coluna: string; parameter: string }[] = [
  { subsistema: 'SIN', coluna: 'val_carga', parameter: 'carga' },
  { subsistema: 'SIN', coluna: 'val_gerhidraulica', parameter: 'geracao_hidraulica' },
  { subsistema: 'SIN', coluna: 'val_gereolica', parameter: 'geracao_eolica' },
  { subsistema: 'SIN', coluna: 'val_gersolar', parameter: 'geracao_solar' },
]

export const OPENAQ_BASE = 'https://api.openaq.org/v3'
export const ONS_BUCKET = 'ons-aws-prod-opendata'
export const ONS_PREFIXO = 'dataset/balanco_energia_subsistema_ho'
// Endpoint global; se o S3 responder 301, o adaptador usa a região indicada.
export const ONS_BASE = `https://${ONS_BUCKET}.s3.amazonaws.com/${ONS_PREFIXO}`
export const TIMEOUT_MS = 15_000

// Idade máxima de uma leitura para entrar no quadro e no painel (horas).
// Ar: valores horários; 48 h toleram atrasos da agência. Energia: o ONS publica
// com 1 a 2 dias de defasagem; 72 h toleram fins de semana.
// Mobilidade: 240 s (ver SMTR_IDADE_MAXIMA_S).
export const IDADE_MAXIMA_H: Record<'openaq' | 'ons' | 'smtr', number> = { openaq: 48, ons: 72, smtr: 240 / 3600 }
export function idadeHoras(observedAt: Date, agora: Date): number {
  return (agora.getTime() - observedAt.getTime()) / 3_600_000
}

// ---------------------------------------------------------------------------
// Mobilidade urbana experimental (NAUTAM-DT-02): espelho digital operacional
// (digital shadow) de uma linha de ônibus do Rio. Não é gêmeo digital: não há
// modelo preditivo nem atuação sobre os veículos.
//
// Fonte: API Centralizada de Rastreamento e Localização da Frota da SMTR
// (beta, CC BY 4.0, sem chave). Substituiu https://dados.mobilidade.rio/gps/sppo,
// descontinuado. Ficha: https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f
export const SMTR_BASE = 'https://its.mobilidade.rio/v1/geolocalizacao/veiculos'
export const SMTR_FICHA = 'https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f'
export const LICENCA_SMTR = {
  licenseName: 'CC BY 4.0',
  licenseUrl: 'https://creativecommons.org/licenses/by/4.0/',
  attribution: 'Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ',
}
// Limite HTTP da coleta SMTR (todas as páginas, um único AbortSignal). Não é a
// duração incremental do job: a coleta roda em paralelo com OpenAQ e ONS, e o
// acréscimo total é max(0, SMTR − fontes principais) + quadro + gravação. Com
// 1,5 s sobra margem para o processamento dentro da meta de 2 s (R01).
// Latência medida da SMTR: 0,11 a 0,85 s.
export const SMTR_TIMEOUT_MS = 1_500
export const SMTR_MAX_PAGINAS = 3 // até 3 requisições por execução; o gateway aceita 5/s
// Temporalidade (M04). A API filtra pelo minuto de chegada ao servidor e
// publica até 60 s depois da recepção; o minuto corrente vem incompleto (medido
// em 13/12/2026: 6 registros contra ~90 nos minutos fechados). Consultamos o
// minuto UTC que terminou há pelo menos 60 s: [agora − 2 min, agora − 1 min).
export const SMTR_DEFASAGEM_MIN = 2
// Uma observação recém-chegada tem idade na ingestão entre ~60 s e ~120 s (idade
// do minuto) mais a latência da fonte (p95 medido de 51 s). 240 s aceita esse
// caso com folga e recusa registros represados (máximo medido: 609 s).
export const SMTR_IDADE_MAXIMA_S = 240
// Relógio do AVL adiantado: até 8 s medidos. Acima de 10 s, o registro é futuro e inválido.
export const SMTR_FUTURO_TOLERANCIA_S = 10
// Retângulo do município do Rio com folga de ~1 km. Usado só em memória.
export const BBOX_RIO = { latMin: -23.10, latMax: -22.73, lonMin: -43.81, lonMax: -43.08 } as const
export const RETENCAO_MOBILIDADE_DIAS = 30

// A SMTR não documenta a unidade de "velocidade". A comparação com a velocidade
// derivada das posições (linha 483, 358 pares, 13/12/2026) deu r ≈ 0,87–0,88 e
// erro médio de ~6 km/h; a unidade é tratada como km/h por inferência empírica.
export const UNIDADE_VELOCIDADE = {
  unidade: 'km/h',
  status: 'inferida empiricamente; a fonte não documenta a unidade',
} as const

// Mapa provisório canal → veículo. Fixo, determinístico e versionado; a ausência
// de um veículo deixa o canal vazio e não desloca os demais. Nenhuma identidade
// é atribuída em tempo de execução (nem por distância, velocidade, chegada ou
// disponibilidade). Trocar a frota exige nova versão por PR.
export const MAPA_MOBILIDADE = {
  versao: 'mob-483-v0',
  status: 'experimental, não homologado',
  sistema: 'sppo',
  servico: '483',
  selecao: {
    janela: '2026-12-13T14:25:00Z a 14:35:00Z (10 coletas de 1 min, domingo)',
    regra: 'veículos com mais minutos de observação atual na janela; empate por id; canais em ordem crescente de id',
    script: 'deploy/live/qualificar_smtr.py selecionar',
  },
  veiculos: ['B31001', 'B31003', 'B31004', 'B31016', 'B31024', 'B31029', 'B31032', 'B31037', 'B31040', 'B31046', 'B31047', 'B31048'] as readonly string[],
} as const
