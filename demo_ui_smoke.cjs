// Dependency-free JavaScript smoke test of the rendered app and all click handlers.
// A small DOM double exercises application behavior, not browser layout or CSS.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class Element {
  constructor(tag) {
    this.tag = tag;
    this.textContent = "";
    this.className = "";
    this.children = [];
    this.attributes = new Map();
    this.events = new Map();
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  setAttribute(name, value) { this.attributes.set(name, value); }
  addEventListener(name, listener) { this.events.set(name, listener); }
  displayText() {
    return [this.textContent, ...this.children.map(child => child.displayText())].join(" ");
  }
}

const html = fs.readFileSync("index.html", "utf8");
const [, embedded] = html.match(/<script type="application\/json" id="case-data">([^]*?)<\/script>/);
const [, js] = html.match(/<script>([^]*?)<\/script>/);
const ids = new Map(["case-data", "case-list", "detail", "metrics", "announce", "challenge"]
  .map(id => [id, new Element("div")]));
ids.get("case-data").textContent = embedded;
const document = {getElementById: id => ids.get(id), createElement: tag => new Element(tag)};
vm.runInNewContext(js, {document}, {timeout: 1000});
const buttons = ids.get("case-list").children;
const caseTitles = [
  ["One lunch, two debits", "DSP-01", "Human review required"],
  ["Tracking says delivered", "DSP-04", "Human review required"],
  ["Possibly still active", "OPS-09", "Priority human review"],
  ["Two possible routes", null, "Abstained"],
  ["Outside dispute scope", null, "Abstained"],
  ["Seller promised money back", "DSP-03", "Human review required"],
];
assert.equal(buttons.length, caseTitles.length);
assert.equal(buttons[0].attributes.get("aria-pressed"), "true");
assert.match(ids.get("metrics").displayText(), /BM25 only/);
assert.match(ids.get("challenge").displayText(), /Long-tail challenge suite/);
for (const [i, [title, id, status]] of caseTitles.entries()) {
  buttons[i].events.get("click")();
  const detail = ids.get("detail").displayText();
  assert(detail.includes(title));
  assert(detail.includes(status));
  assert(detail.includes("Human decision gate"));
  assert(detail.includes("Adjudicated: no"));
  assert(detail.includes("Inspect the evidence trail"));
  assert(detail.includes(id || "No policy cited."));
  assert(ids.get("announce").textContent.startsWith(title));
  assert.equal(buttons.filter(b => b.attributes.get("aria-pressed") === "true").length, 1);
  assert.equal(buttons[i].attributes.get("aria-pressed"), "true");
}
console.log("Demo renders all six synthetic cases through real JavaScript event handlers (DOM double).");
