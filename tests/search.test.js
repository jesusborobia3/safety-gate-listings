// node --test tests/  (Node 18+)
const test = require("node:test");
const assert = require("node:assert");
const S = require("../sgl/assets/search.js");

const data = {
  date_from: "2026-05-27", date_to: "2026-11-26",
  alerts: {
    "1": { d: "2026-11-01", b: "Acme", n: "Magnetic building blocks", m: "X1", pr: "Toy", l: [], me: [], e: [] },
    "2": { d: "2026-10-01", b: "Volt", n: "USB charger", m: "C-20", pr: "Charger", l: [], me: [], e: [] },
    "3": { d: "2026-09-01", b: "Acme", n: "Slime kit", m: "", pr: "Toy", l: [], me: [], e: [] },
  },
  keys: { "b0abcdef12": ["1"], "1005009946201968": ["2"], "04250525376548": ["3"], "601100825958247": ["1"] },
};

test("gtin14 pads EAN-8, UPC-A and EAN-13", () => {
  assert.strictEqual(S.gtin14("4250525376548"), "04250525376548");
  assert.strictEqual(S.gtin14("012345678905"), "00012345678905");
  assert.strictEqual(S.gtin14("96385074"), "00000096385074");
  assert.strictEqual(S.gtin14("12345"), null);
});

test("tokens from marketplace URLs", () => {
  assert.deepStrictEqual(S.tokensOf("https://www.amazon.de/Some-Toy/dp/B0ABCDEF12/ref=sr_1_1?x=1"), ["b0abcdef12"]);
  assert.deepStrictEqual(S.tokensOf("https://www.amazon.es/gp/aw/d/B0ABCDEF12"), ["b0abcdef12"]);
  assert.deepStrictEqual(S.tokensOf("https://es.aliexpress.com/item/1005009946201968.html?spm=a2g0o"), ["1005009946201968"]);
  assert.deepStrictEqual(S.tokensOf("https://www.ebay.de/itm/128024381362?hash=x"), ["128024381362"]);
  assert.deepStrictEqual(S.tokensOf("https://www.temu.com/es/toy-g-601100825958247.html?refer=1"), ["601100825958247"]);
  assert.deepStrictEqual(S.tokensOf("https://www.temu.com/goods.html?goods_id=601100825958247"), ["601100825958247"]);
  assert.deepStrictEqual(S.tokensOf("https://allegro.pl/oferta/zabawka-18603212899"), ["18603212899"]);
});

test("tokens from bare IDs and barcodes", () => {
  assert.deepStrictEqual(S.tokensOf(" B0ABCDEF12 "), ["b0abcdef12"]);
  assert.deepStrictEqual(S.tokensOf("4250525376548"), ["04250525376548", "4250525376548"]);
  assert.deepStrictEqual(S.tokensOf("1005009307938451-12000048692422249"),
    ["1005009307938451-12000048692422249", "1005009307938451"]);
  assert.deepStrictEqual(S.tokensOf("abc"), []);
});

test("search by URL, ID and barcode", () => {
  assert.deepStrictEqual(S.search(data, "https://www.amazon.fr/dp/B0ABCDEF12").ids, ["1"]);
  assert.deepStrictEqual(S.search(data, "1005009946201968").ids, ["2"]);
  assert.deepStrictEqual(S.search(data, "4250525376548").ids, ["3"]);
  assert.strictEqual(S.search(data, "4250525376548").mode, "id");
});

test("text fallback only when no ID matches, newest first", () => {
  const r = S.search(data, "acme");
  assert.strictEqual(r.mode, "text");
  assert.deepStrictEqual(r.ids, ["1", "3"]);
  assert.deepStrictEqual(S.search(data, "acme slime").ids, ["3"]);
});

test("unknown URL gives no text matches", () => {
  const r = S.search(data, "https://www.amazon.de/dp/B0ZZZZZZZZ");
  assert.strictEqual(r.mode, "none");
  assert.deepStrictEqual(r.ids, []);
});


// Public URL shapes: Safety Gate alert 10098905 (Kaufland), and actual
// Fruugo UK and Cdiscount product pages. These assert extraction only,
// not whether the products are recalled.
test("Kaufland, Fruugo and Cdiscount listing URLs", () => {
  assert.deepStrictEqual(S.tokensOf("https://www.kaufland.de/product/533488828/"), ["533488828"]);
  const fruugo = "https://www.fruugo.co.uk/p-5-p-pyridoxal-5-phosphate-coenzymated-vitamin-bphosphate-coenzymated-vitamin-b-620-mg-60-capsules/p-54525107-110600754";
  assert.deepStrictEqual(S.tokensOf(fruugo), ["54525107-110600754", "p-54525107-110600754"]);
  const cdiscount = "https://www.cdiscount.com/maison/lampes/lettre-lumineuse-f-nosheir/f-1170244-aacyx34178.html";
  assert.deepStrictEqual(S.tokensOf(cdiscount), ["aacyx34178"]);
  assert.deepStrictEqual(S.tokensOf(cdiscount + "?id=123456789"), ["aacyx34178"]);
  assert.deepStrictEqual(S.tokensOf("https://www.fruugo.co.uk/?id=123456789"), []);
  assert.deepStrictEqual(S.tokensOf("https://example.test/product/533488828/"), []);

  // Synthetic index: verify both ID conventions found in the report data.
  const fixtures = { alerts: data.alerts, keys: { "54525107-110600754": ["1"], "p-54525107-110600754": ["2"], "110600754": ["3"] } };
  assert.deepStrictEqual(S.search(fixtures, fruugo).ids, ["1", "2"]);
});
