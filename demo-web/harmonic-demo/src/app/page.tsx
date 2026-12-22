import Link from 'next/link';
import { energia, onibus, SMTR_LINHA, type Fonte } from '@/lib/fontes';
import { transmitir, type Canal } from '@/lib/quadro';

export const dynamic = 'force-dynamic';

const REPOSITORIO = 'https://github.com/guilherme-machado-ceo/iot-protocol-hubstry';
const numero = (v: number) => v.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
const erro = (v: number) => (v > 0 && v < 0.001 ? '< 0,001' : v.toLocaleString('pt-BR', { maximumFractionDigits: 3 }));
const horario = (iso: string) => new Date(iso).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', dateStyle: 'short', timeStyle: 'medium' });

function LinhaCanal({ c }: { c: Canal }) {
  return (
    <li>
      <div className="flex justify-between gap-3 text-sm">
        <span className="text-white">{c.nome}</span>
        <span className="text-white font-mono whitespace-nowrap">{numero(c.valor)} {c.unidade}</span>
      </div>
      <div className="h-2 mt-1 rounded bg-white/10" aria-hidden="true">
        <div className="h-2 rounded bg-purple-400" style={{ width: `${c.amplitude * 100}%` }} />
      </div>
      <p className="text-purple-300 text-xs mt-1">
        Recuperado: {numero(c.recuperado)} {c.unidade} · erro absoluto: {erro(c.erro)} {c.unidade}
      </p>
      <p className="text-purple-300 text-xs">
        Canal {c.canal} ({c.razao}, {numero(c.frequenciaHz)} Hz) · {horario(c.observadoEm)}
      </p>
      {c.saturada && (
        <p className="text-amber-200 text-xs mt-1">
          Acima da faixa de transmissão (máximo {numero(c.maximo)} {c.unidade}). O excesso não foi transmitido.
        </p>
      )}
    </li>
  );
}

function Painel({ titulo, descricao, fonte, atribuicao, link }: { titulo: string; descricao: string; fonte: Fonte; atribuicao: string; link: string }) {
  const quadro = fonte.ok ? transmitir(fonte.leituras) : null;
  const pico = quadro ? Math.max(...quadro.sinal.map(Math.abs), 1e-9) : 1;
  return (
    <section className="bg-black/30 rounded-xl border border-purple-500/20 p-5 md:p-6">
      <h2 className="text-xl font-bold text-white">{titulo}</h2>
      <p className="text-purple-200 text-sm mt-1 mb-5">{descricao}</p>
      {quadro ? (
        <>
          <ul className="space-y-3">
            {quadro.canais.map((c) => <LinhaCanal key={c.nome} c={c} />)}
          </ul>
          <h3 className="text-white text-sm font-medium mt-6 mb-2">Sinal digital de 10 ms gerado com essas leituras</h3>
          <svg viewBox="0 0 480 100" preserveAspectRatio="none" className="w-full h-24 rounded bg-black/50" role="img" aria-label="Forma de onda do sinal digital">
            <polyline fill="none" stroke="#c084fc" strokeWidth="1" vectorEffect="non-scaling-stroke"
              points={quadro.sinal.map((v, i) => `${i},${(50 - (v / pico) * 46).toFixed(2)}`).join(' ')} />
          </svg>
        </>
      ) : (
        <p className="text-amber-200 bg-amber-500/10 border border-amber-500/30 rounded-lg p-4 text-sm">
          {!fonte.ok && fonte.erro} Nenhum valor substituto é exibido.
        </p>
      )}
      <p className="text-purple-300 text-xs mt-4">Fonte: <a className="underline" href={link}>{atribuicao}</a>, CC BY 4.0.</p>
    </section>
  );
}

export default async function Home() {
  const [ons, smtr] = await Promise.all([energia(), onibus()]);
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900">
      <header className="border-b border-purple-500/20 bg-black/20">
        <div className="container mx-auto px-5 py-5">
          <h1 className="text-2xl font-bold text-white">Nautam IoT Protocol</h1>
          <p className="text-purple-300 text-sm">Hubstry Deep Tech</p>
        </div>
      </header>
      <main className="container mx-auto px-5 py-8">
        <p className="text-white max-w-3xl mb-8">
          Leituras públicas reais, organizadas em canais harmônicos. Cada valor vira a intensidade de um tom; os tons são somados
          em um único sinal digital, e o receptor recupera cada valor. O canal é emulado em software, sem ruído.
        </p>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
          <Painel titulo="Energia no Brasil" fonte={ons}
            descricao="Carga e geração do Sistema Interligado Nacional. O ONS costuma publicar com 1 a 2 dias de defasagem."
            atribuicao="Operador Nacional do Sistema Elétrico (ONS)" link="https://dados.ons.org.br/" />
          <Painel titulo={`Ônibus do Rio, linha ${SMTR_LINHA}`} fonte={smtr}
            descricao="Velocidade informada pelo GPS de até 12 ônibus, no último minuto publicado. A unidade km/h é inferida."
            atribuicao="Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ"
            link="https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f" />
        </div>
        <p className="text-purple-200 text-sm max-w-3xl mt-8">
          <strong>Estágio experimental — TRL 3.</strong> Esta demonstração apresenta a codificação e recuperação de dados públicos
          reais por meio de canais harmônicos emulados em software. A validação física, a avaliação de desempenho e os estudos
          comparativos com tecnologias existentes integram as próximas etapas de pesquisa e desenvolvimento.
        </p>
      </main>
      <footer className="border-t border-purple-500/20 bg-black/20 mt-10">
        <div className="container mx-auto px-5 py-6 flex flex-wrap gap-x-6 gap-y-2 text-sm text-purple-300">
          <Link className="underline" href="/latam">Nautam LATAM: clima de 12 portos em áudio</Link>
          <a className="underline" href={REPOSITORIO}>Código e documentação</a>
          <a className="underline" href="mailto:guilhermemachado.ceo@hubstry.dev">Contato</a>
        </div>
      </footer>
    </div>
  );
}
