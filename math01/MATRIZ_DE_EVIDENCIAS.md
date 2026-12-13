# MATRIZ DE EVIDÊNCIAS — NAUTAM-MATH-01

Cada linha é uma afirmação usada no `RELATORIO_MATEMATICO.md` com seu
suporte. Tags: [D] demonstração (prova no texto), [E] evidência
computacional (medida reproduzível), [H] hipótese (ver
`HIPOTESES_E_LIMITES.md`). "Reproduzir" indica o caminho exato:
módulo::função e a chave do JSON em `math01/results/`.

| ID | Afirmação | Tag | Valor exato | Reproduzir (módulo::função → JSON) | Teste (pytest) |
|----|-----------|-----|-------------|-------------------------------------|----------------|
| EV-01 | \|H16\| = 159 | [D]+[E] | 2·80−1; soma phi(1..16) = 80 | `m01_fundamentos::cardinalidade_por_formula` → `m01_fundamentos.json::cardinalidade` | `test_cardinalidade_h16_por_enumeracao`, `test_cardinalidade_por_formula_e_soma_phi` |
| EV-02 | \|O16\| = 318, enderecos únicos, simetria r<->1/r | [D]+[E] | 2·159; único fixo: 1/1 | `m01_fundamentos::omnigrid_2d` → `::omnigrid` | `test_omnigrid_318_enderecos_unicos` |
| EV-03 | Espaçamento mínimo 1/240 | [D]+[E] | pares (1/16,1/15), (14/15,15/16) | `m01_fundamentos::espacamento_minimo_hn` → `::razoes_reduzidas` | `test_espacamento_minimo_1_sobre_240` |
| EV-04 | Cadeia de Farey completa: os 158 vizinhos têm bc−ad = 1 | [D]+[E] | distribuição k = {1: 158} | `m01_fundamentos::adjacencias_farey` → `::razoes_reduzidas.adjacencias_farey` | `test_adjacencias_farey_sem_incoerencias` |
| EV-05 | Partição por denominador soma 159; b=16 → phi(16)=8 (e b=1 → 16, não phi) | [D]+[E] | 16,8,11,8,13,5,14,8,11,6,15,5,15,7,9,8 | `m01_fundamentos::contagem_por_denominador` → `::razoes_reduzidas.contagem_por_denominador` | `test_contagem_por_denominador_particao` |
| EV-06 | Prioridade 1/(a+b): ordem HPM; empate 4/3 ≡ 5/2 (1/7) | [E] | ver `::prioridade.hpm_ordem_decrescente` | `m01_fundamentos::analise_prioridade` → `::prioridade` | `test_prioridade_faixa_e_hpm` |
| EV-07 | T_sync = lcm(b)/f0; HPM: 60/16384 = 3,662 ms; 60/6000 = 10,000 ms = quadro; H16: 720720/16384 = 43,989 s; 720720/6000 = 120,12 s | [D]+[E] | idem | `m01_fundamentos::analise_ressincronizacao` → `::ressincronizacao` | `test_periodo_ressincronizacao_hpm`, `test_d48_tsync_igual_duracao_do_quadro` |
| EV-08 | Bins D48 inteiros: 60,120,90,80,75,180,100,105,84,96,150,140 | [D]+[E] | idem | `m02_ortogonalidade::tabela_d48` → `m02_ortogonalidade.json::tabela_canais` | `test_tabela_d48_bins_inteiros_esperados` |
| EV-09 | Ortogonalidade exata float64: máx extra-diagonal 6,31e-15 | [D]+[E] | 6,308218247439839e-15 | `m02_ortogonalidade::gram_tons` → `::teorema.max_extra_diagonal_float64` | `test_tom_amplitude_e_ortogonalidade_exata_float64`, `test_ortogonalidade_com_quaisquer_fases` |
| EV-10 | Piso PCM 16 (sem ruído): 1,27e-4 | [E] | 1,2683010191977644e-4 | `m02_ortogonalidade::gram_pcm` → `::teorema.max_extra_diagonal_pcm16_sem_ruido` | `test_pcm16_sem_ruido_mantem_coerencia` |
| EV-11 | AWGN (12 tons amp 1): 30 dB 1,93e-2; 20 dB 5,58e-2; 10 dB 1,08e-1; 0 dB 1,48e-1 | [E] | idem | `m02_ortogonalidade::gram_awgn` → `::teorema.max_extra_diagonal_awgn` | `test_awgn_degrada_mas_mantem_acima_do_limiar` |
| EV-12 | Schroeder D48: pico 0,5919 (−4,55 dBFS), crista 3,254, clipping 0 | [D]+[E] | idem | `m02_ortogonalidade::quadro_composto` → `::fases_schroeder` | `test_quadro_composto_sem_clipping_e_crista` |
| EV-13 | Nyquist: max 18000 Hz, margem 6000 Hz; menor separação 4 bins (CH4xCH9, CH7xCH10) | [E] | idem | `m02_ortogonalidade::limites_perfil` → `::limites` | `test_limites_perfil_nyquist_e_resolucao` |
| EV-14 | Quadro antigo 2048: 5 canais fora de bin; 0,0065092544 (CH7xCH8, fase zero) reproduz a auditoria 03/11/2026; Schroeder no quadro antigo PIORA (0,012684, CH4xCH5) | [E] | idem | `m02_ortogonalidade::quadro_antigo_2048` → `::quadro_antigo_2048_revisita` | `test_quadro_antigo_reproduz_auditoria` |
| EV-15 | C1 (b\|K) e C2 (Ka/b < N/2) necessárias e suficientes | [D] | prova no relatório §4.1 | `m03_expansao::classificar_razao` | `test_coerencia_c1_divisibilidade`, `test_nyquist_c2_estrito`, `test_classificar_razoes_canonicas` |
| EV-16 | Classificação D48: 61 utilizáveis, 16 alias, 2 alias DC, 2 Nyquist, 78 incoerentes | [E] | idem | `m03_expansao::classificacao_completa` → `m03_expansao.json::perfil_d48` | `test_classificacao_completa_d48` |
| EV-17 | alias DC = {8/1, 16/1}; Nyquist = {4/1, 12/1}; cada um dos 16 alias colide com um utilizável | [E] | idem | `m03_expansao::classificacao_completa` → `::colissoes_de_alias`, `::alias_para_dc` | `test_alias_dc_e_nyquist_sao_os_esperados`, `test_cada_alias_colidem_com_um_utilizavel` |
| EV-18 | Varredura K=60m: 61,69,72,77,61,80,77,69,88,77,80,88 (m=1..60); 139 em m=12012; teto 139 (C2: a/b<4) | [D]+[E] | idem | `m03_expansao::varredura_paracteristica` → `::varredura_K_60m` | `test_varredura_m1_igual_d48_e_maximo_lcm` |
| EV-19 | Nyquist vs f0: 6000 Hz → 139; 3000 Hz → 150; 1500 Hz → 158 | [E] | idem | `m03_expansao::nyquist_sobre_f0` → `::nyquist_variando_f0` | `test_nyquist_sobre_f0` |
| EV-20 | Escala sem clipping 10^(−1/20)/m; 12→61 custa 14,12 dB | [D]+[E] | idem | `m03_expansao::escala_sem_clipping` → `::expansao_12_para_61` | `test_escalas_sem_clipping` |
| EV-21 | 318 identidades/f0; bandas = ceil(M/318) (ou ceil(M/12)) | [E] | idem | `m04_escalabilidade::capacidade_enderecagem` → `m04_escalabilidade.json::constantes` | `test_capacidade_enderecagem` |
| EV-22 | Hash 48 bits: P(159) = 4,46e-11; P(318) = 1,79e-10 | [D] | C(n,2)/2^48 | `m04_escalabilidade::colisao_hash_enderecos` → `::colissoes.hash_enderecos` | `test_colisao_hash_aniversario` |
| EV-23 | Multiplexação 61 canais/10 ms: M=12 → T=1, 100 Hz; 100 → T=2, 50 Hz; 1000 → T=17, 5,882 Hz; 10000 → T=164, 0,610 Hz; 100000 → T=1640, 0,061 Hz; I/Q dobra | [E] | idem | `m04_escalabilidade::modelo_multiplexacao` → `::populacoes` | `test_multiplexacao_12_canais_um_slot`, `test_refresh_igual_inverso_do_superquadro`, `test_100000_dispositivos_1640_slots`, `test_quadratura_dobra_a_capacidade_por_slot` |
| EV-24 | 10 pares colados (1 bin) no conjunto de 61; HPM12 min 4 bins | [E] | idem | `m04_escalabilidade::analise_colissoes` → `::colissoes` | `test_colissoes_estruturais` |
| EV-25 | Ressinc por quadro (10 ms), independente de M; CFO 0,60335 bin = 60,34 Hz | [D]+[E] | sinc(x)=0,5 → x*=0,6033545644016143 | `m04_escalabilidade::analise_sincronizacao` → `::sincronizacao` | `test_sincronizacao_cfo` |
| EV-26 | Quantização: 11,10 bits efetivos; SQNR(A=1) 75,51 dB; 2190 níveis em [0,1;1,0] | [D]+[E] | idem | `m05_reconstrucao::analise_quantizacao` → `m05_reconstrucao.json::quantizacao` | `test_quantizacao_bits_efetivos` |
| EV-27 | Monte Carlo só-quantização (200 it): MAE 6,61e-6 (analítico 6,11e-6); max erro 3,76e-5 | [D]+[E] | idem | `m05_reconstrucao::montecarlo_reconstrucao`, `::erro_quantizacao_analitico` → `::reconstrucao_analitica`, `::reconstrucao_montecarlo[0]` | `test_erro_quantizacao_analitico_coerente`, `test_montecarlo_so_quantizacao_no_piso` |
| EV-28 | Monte Carlo com AWGN: 30 dB 2,38e-3; 20 dB 7,63e-3; 10 dB 2,39e-2; 0 dB 7,55e-2 (pior 0,37) | [E] | idem | `m05_reconstrucao::montecarlo_reconstrucao` → `::reconstrucao_montecarlo` | `test_montecarlo_erro_cresce_com_snr_menor` |
| EV-29 | Sem clipping (12: pico 0,6815; 61: 0,5446); 61 com escala-12 satura (2,77) | [D]+[E] | idem | `m05_reconstrucao::analise_clipping` → `::clipping` | `test_clipping_inexistente_nos_dois_regimes` |
| EV-30 | Resolução escalar: pm25 0,114 µg/m³; pm10 0,196; o3 9,13e-5 ppm; no2 1,83e-4 ppm; carga 50,2 MW; hidr. 36,5; eólica/solar 13,7 MW | [E] | idem | `m05_reconstrucao::resolucao_escalar` → `::resolucao_escalares` | `test_resolucao_escalar_faixas_declaradas` |
| EV-31 | FFT vs Goertzel: crossover 3,71–14,84 bins (K=12 dentro); parede: rfft 9,34 µs vs Goertzel escalar 817,6 µs | [E] | idem | `m05_reconstrucao::complexidade_fft_goertzel` → `::complexidade` | `test_complexidade_crossover` |
| EV-32 | M06: guarda (sem env/cupy → saída 3), dados determinísticos, ops consistentes com rfft (CPU) | [E] | idem | `m06_benchmark::gpu_disponivel`, `::gerar_dados`, `::op_*` | `test_guarda_sem_ambiente`, `test_guarda_com_ambiente_sem_cupy`, `test_gerar_dados_deterministico`, `test_goertzel_igual_a_rfft_nos_bins` |
| EV-DOC-01 | Glossário `docs/specs/nautam-live/requirements.md` escreve "16.384 Hz"; o código usa 16384,0 Hz | [E] (registro) | discrepância não corrigida (fora do escopo) | `hale_core` / `server/src/protocol/h16.ts` vs glossário | — |
| EV-COD-01 | A função de cardinalidade que devolve 80 é a soma dos totientes; decisão D2: 159 é o correto | [E] | idem | `m01_fundamentos::cardinalidade_por_formula` | `test_cardinalidade_por_formula_e_soma_phi` |
| EV-RES-01 | Estimativa prévia de "36 canais utilizáveis" no D48 corrigida para 61 | [E] | idem | `m03_expansao::classificacao_completa` | `test_classificacao_completa_d48` |

## Como auditar

1. `python -m math01.src.m0X_<nome>` regenera o JSON correspondente (sem
   rede, sem GPU, < 1 min para M01–M05);
2. `python -m pytest math01/tests -q` roda os 67 testes (mesma máquina do
   notebook, CPU comum);
3. comparar o JSON gerado com os valores desta tabela — sem diff além de
   variações de última casa de ponto flutuante em grandezas estatísticas
   (Monte Carlo com semente fixa reproduz exatamente).
