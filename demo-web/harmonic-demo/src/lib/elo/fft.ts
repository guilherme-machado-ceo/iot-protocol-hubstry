// Transformada rápida de Fourier (radix 2), no lugar. O tamanho tem de ser potência de 2.
export function fft(re: Float64Array, im: Float64Array): void {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; }
  }
  const cos = new Float64Array(n / 2), sen = new Float64Array(n / 2);
  for (let i = 0; i < n / 2; i++) { cos[i] = Math.cos((2 * Math.PI * i) / n); sen[i] = -Math.sin((2 * Math.PI * i) / n); }
  for (let tam = 2; tam <= n; tam *= 2) {
    const meio = tam / 2, passo = n / tam;
    for (let i = 0; i < n; i += tam) {
      for (let k = 0; k < meio; k++) {
        const a = i + k, b = a + meio, c = cos[k * passo], s = sen[k * passo];
        const xr = re[b] * c - im[b] * s, xi = re[b] * s + im[b] * c;
        re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
      }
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
