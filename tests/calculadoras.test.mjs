import assert from "node:assert/strict";
import test from "node:test";
import { aliquotaIOF, aliquotaIR, jurosCompostos, rendaFixaGenerica }
  from "../site/js/calculadoras.js";

test("faixas do IR regressivo, nas bordas", () => {
  assert.equal(aliquotaIR(180), 0.225);
  assert.equal(aliquotaIR(181), 0.20);
  assert.equal(aliquotaIR(360), 0.20);
  assert.equal(aliquotaIR(361), 0.175);
  assert.equal(aliquotaIR(720), 0.175);
  assert.equal(aliquotaIR(721), 0.15);
});

test("IOF de 96% a zero", () => {
  assert.equal(aliquotaIOF(1), 0.96);
  assert.equal(aliquotaIOF(15), 0.50);
  assert.equal(aliquotaIOF(29), 0.03);
  assert.equal(aliquotaIOF(30), 0);
});

test("juros compostos sem aporte", () => {
  const r = jurosCompostos({ inicial: 1000, aporteMensal: 0, taxaAnual: 0.12, meses: 12 });
  assert.ok(Math.abs(r.saldo - 1120) < 0.01);
  assert.equal(r.investido, 1000);
});

test("IOF sai antes do IR e imposto é só sobre o rendimento", () => {
  const r = rendaFixaGenerica({ valor: 10000, taxaAnual: 0.12, dias: 15 });
  assert.ok(Math.abs(r.iof - r.rendimento * 0.5) < 1e-9);
  assert.ok(Math.abs(r.ir - (r.rendimento - r.iof) * 0.225) < 1e-9);
  assert.ok(r.liquido > 10000);
});

test("sem tributação não inventa imposto", () => {
  const r = rendaFixaGenerica({ valor: 10000, taxaAnual: 0.12, dias: 10, tributada: false });
  assert.equal(r.ir + r.iof, 0);
});
