// Transformada rápida de Fourier (radix 2), no lugar. O tamanho tem de ser potência de 2.
function trocar(v: Float64Array, i: number, j: number): void {
  const x = v[i];
  v[i] = v[j];
  v[j] = x;
}

function inverterBits(re: Float64Array, im: Float64Array): void {
  for (let i = 1, j = 0; i < re.length; i++) {
    let bit = re.length >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { trocar(re, i, j); trocar(im, i, j); }
  }
}

// Combina os pares à distância `meio`; c e s são o cosseno e o seno do fator.
function borboletas(re: Float64Array, im: Float64Array, { meio, k, c, s }: { meio: number; k: number; c: number; s: number }): void {
  for (let a = k; a < re.length; a += 2 * meio) {
    const b = a + meio;
    const xr = re[b] * c - im[b] * s, xi = re[b] * s + im[b] * c;
    re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
  }
}

export function fft(re: Float64Array, im: Float64Array): void {
  inverterBits(re, im);
  for (let meio = 1; meio < re.length; meio *= 2) {
    for (let k = 0; k < meio; k++) {
      const fase = (-Math.PI * k) / meio;
      borboletas(re, im, { meio, k, c: Math.cos(fase), s: Math.sin(fase) });
    }
  }
}

export function espectro(trecho: Float64Array, n: number): Float64Array {
  const re = new Float64Array(n), im = new Float64Array(n);
  const m = trecho.length;
  for (let i = 0; i < m; i++) re[i] = trecho[i] * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (m - 1)));
  fft(re, im);
  return Float64Array.from({ length: n / 2 }, (_, i) => Math.hypot(re[i], im[i]));
}
