// Calculadoras genéricas e educativas. Nenhuma escolhe ativo ou instituição
// e nenhuma ordena "melhor": quem digita a taxa é a pessoa, como hipótese.
//
// IR regressivo: Lei nº 11.033/2004, art. 1º (texto compilado no Planalto,
// conferido em 17/12/2026): 22,5% até 180 dias; 20% de 181 a 360; 17,5% de
// 361 a 720; 15% acima de 720. Incide só sobre o rendimento.
// IOF: Decreto nº 6.306/2007, art. 32 e anexo — percentual do rendimento
// nos resgates antes de 30 dias, de 96% no 1º dia a 0% no 30º.
// Aplicações isentas existem e fundos têm regras próprias: a tela avisa.

export const TABELA_IOF = [
  96, 93, 90, 86, 83, 80, 76, 73, 70, 66, 63, 60, 56, 53, 50,
  46, 43, 40, 36, 33, 30, 26, 23, 20, 16, 13, 10, 6, 3, 0,
];

export function aliquotaIR(dias) {
  if (!Number.isFinite(dias) || dias < 1) throw new Error("dias deve ser 1 ou mais");
  if (dias <= 180) return 0.225;
  if (dias <= 360) return 0.20;
  if (dias <= 720) return 0.175;
  return 0.15;
}

export function aliquotaIOF(dias) {
  if (!Number.isFinite(dias) || dias < 1) throw new Error("dias deve ser 1 ou mais");
  return dias >= 30 ? 0 : TABELA_IOF[Math.floor(dias) - 1] / 100;
}

/** Juros compostos com aportes mensais no fim de cada mês. Taxa hipotética e constante. */
export function jurosCompostos({ inicial, aporteMensal, taxaAnual, meses }) {
  for (const [nome, v] of Object.entries({ inicial, aporteMensal, taxaAnual, meses })) {
    if (!Number.isFinite(v) || v < 0) throw new Error(`${nome} inválido`);
  }
  const i = Math.pow(1 + taxaAnual, 1 / 12) - 1;
  let saldo = inicial;
  const serie = [{ mes: 0, saldo, investido: inicial }];
  for (let m = 1; m <= meses; m++) {
    saldo = saldo * (1 + i) + aporteMensal;
    serie.push({ mes: m, saldo, investido: inicial + aporteMensal * m });
  }
  const investido = inicial + aporteMensal * meses;
  return { saldo, investido, juros: saldo - investido, taxaMensal: i, serie };
}

/** Um aporte único, taxa anual hipotética constante, dias corridos.
 *  IOF (se houver) sai primeiro do rendimento; o IR incide sobre o restante. */
export function rendaFixaGenerica({ valor, taxaAnual, dias, tributada = true }) {
  if (!Number.isFinite(valor) || valor <= 0) throw new Error("valor inválido");
  if (!Number.isFinite(taxaAnual) || taxaAnual < 0) throw new Error("taxa inválida");
  const bruto = valor * Math.pow(1 + taxaAnual, dias / 365);
  const rendimento = bruto - valor;
  if (!tributada) {
    return { bruto, rendimento, iof: 0, ir: 0, liquido: bruto,
             aliquotaIR: 0, aliquotaIOF: 0 };
  }
  const aIOF = aliquotaIOF(dias);
  const aIR = aliquotaIR(dias);
  const iof = rendimento * aIOF;
  const ir = (rendimento - iof) * aIR;
  return { bruto, rendimento, iof, ir, liquido: bruto - iof - ir,
           aliquotaIR: aIR, aliquotaIOF: aIOF };
}
