import type { Metadata } from 'next';
import localFont from 'next/font/local';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { lerPortos } from '@/lib/elo/fonte';
import Painel from '../Painel';
import css from '../latam.module.css';
import { IDIOMAS, LOCALE, NOME_IDIOMA, TEXTOS, type Idioma } from '../textos';

export const dynamic = 'force-dynamic';
// Overpass (licença OFL), guardada no projeto para a compilação não depender de rede.
const overpass = localFont({
  src: [
    { path: '../fontes/overpass-latin-400-normal.woff2', weight: '400' },
    { path: '../fontes/overpass-latin-600-normal.woff2', weight: '600' },
    { path: '../fontes/overpass-latin-800-normal.woff2', weight: '800' },
  ],
  display: 'swap',
});
const REPOSITORIO = 'https://github.com/guilherme-machado-ceo/iot-protocol-hubstry';
const METODOLOGIA = `${REPOSITORIO}/blob/main/nautam_elo/README.md`;
const caminho = (i: Idioma) => (i === 'pt' ? '/latam' : `/latam/${i}`);

type Props = { params: Promise<{ idioma?: string[] }> };

async function idiomaDe(params: Props['params']): Promise<Idioma> {
  const partes = (await params).idioma ?? ['pt'];
  const i = IDIOMAS.find((x) => x === partes[0]);
  if (!i || partes.length > 1) notFound();
  return i;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const i = await idiomaDe(params);
  return {
    title: `Nautam LATAM: ${TEXTOS[i].titulo}`, description: TEXTOS[i].intro,
    alternates: { languages: Object.fromEntries(IDIOMAS.map((x) => [LOCALE[x], caminho(x)])) },
  };
}

export default async function Latam({ params }: Props) {
  const idioma = await idiomaDe(params);
  const t = TEXTOS[idioma];
  const portos = await lerPortos();
  return (
    <div lang={LOCALE[idioma]} className={`${css.pagina} ${overpass.className}`}>
      <header className={css.topo}>
        <span className={css.marca}>Nautam LATAM</span>
        <nav className={css.idiomas} aria-label="Idioma / Language">
          {IDIOMAS.map((i) => (
            <a key={i} href={caminho(i)} lang={LOCALE[i]} hrefLang={LOCALE[i]} aria-current={i === idioma ? 'page' : undefined}>{NOME_IDIOMA[i]}</a>
          ))}
        </nav>
      </header>
      <main>
        <div className={css.abertura}>
          <h1>{t.titulo}</h1>
          <p>{t.intro}</p>
        </div>
        {!portos && <p role="alert" className={css.alerta}>{t.semFonte}</p>}
        <Painel idioma={idioma} portos={portos} agoraMs={Date.now()} />
        <section className={css.sobre}>
          <h2>{t.sobre}</h2>
          <p>{t.sobreTexto}</p>
          <p className={css.nota}>{t.sobreUso}</p>
          <p className={css.nota}><a href={METODOLOGIA}>{t.metodologia}</a></p>
        </section>
      </main>
      <footer className={css.rodape}>
        <p>{t.estagio}</p>
        <p>{t.fonte} {t.contornos}</p>
        <p><a href={REPOSITORIO}>{t.codigo}</a> <Link href="/">{t.demo}</Link></p>
      </footer>
    </div>
  );
}
