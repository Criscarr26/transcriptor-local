// Runs the window planner of transcriptor.html on simulated recordings.
// Usage: node --test
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const html = fs.readFileSync(path.join(__dirname, "..", "transcriptor.html"), "utf8");
const constant = (name) => {
  const found = html.match(new RegExp(`const ${name}\\s*=[^;]+;`));
  assert.ok(found, `${name} not found`);
  return found[0];
};
const planner = html.match(/function planVentana[\s\S]*?\r?\n}/);
assert.ok(planner, "planVentana not found");

const { planVentana, RATE, WINDOW, OVERLAP } = new Function(`
  ${["TASA", "VENTANA_S", "SOLAPE_S", "MUESTRAS_VENTANA", "MUESTRAS_SOLAPE"].map(constant).join("\n")}
  ${planner[0]}
  return { planVentana, RATE: TASA, WINDOW: MUESTRAS_VENTANA, OVERLAP: MUESTRAS_SOLAPE };
`)();

// Feeds `total` samples in deliveries of `chunk` and returns the transcribed intervals.
function simulate(total, chunk) {
  const windows = [];
  let delivered = 0, start = 0, done = 0;
  for (let step = 0; step < 100000; step++) {
    const plan = planVentana(delivered - start, done, delivered < total);
    if (plan.accion === "terminar") return windows;
    if (plan.accion === "esperar") { delivered = Math.min(total, delivered + chunk); continue; }
    windows.push([start, start + plan.n]);
    start += plan.avance;
    done = plan.yaTranscritas;
  }
  throw new Error("The planner never finished");
}

const SECONDS = [0.5, 1, 2, 2.01, 5, 29.99, 30, 30.5, 33.4, 58, 60, 125, 3600];

for (const seconds of SECONDS) {
  test(`${seconds} s of audio is covered once and the loop ends`, () => {
    const total = Math.round(seconds * RATE);
    for (const chunk of [1024, RATE, total]) {
      const windows = simulate(total, chunk);
      assert.equal(windows[0][0], 0);
      assert.equal(windows.at(-1)[1], total);
      for (let i = 1; i < windows.length; i++) {
        assert.equal(windows[i - 1][1] - windows[i][0], OVERLAP);
        assert.ok(windows[i][1] > windows[i - 1][1], "a window brought no new audio");
      }
      assert.ok(windows.length <= Math.ceil(total / (WINDOW - OVERLAP)) + 1);
    }
  });
}

test("an empty recording ends without transcribing", () => {
  assert.deepEqual(simulate(0, 1024), []);
});
