function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function size(bytes) {
  if (bytes < 1024) return bytes === 1 ? "1 byte" : bytes + " bytes";
  return (bytes / 1024).toFixed(1) + " KB";
}

function fill(id, rows) {
  document.getElementById(id).replaceChildren(...rows);
}

function listItem(name, small) {
  const li = el("li");
  li.append(el("span", "name", name));
  if (small) li.append(" ", el("span", "small", small));
  return li;
}

function withPeriod(text) {
  if (!text || text.endsWith(".") || text.endsWith("?") || text.endsWith("!")) return text;
  return text + ".";
}

function plural(count, word) {
  return count + " " + word + (count === 1 ? "" : "s");
}

const DEMO = document.body.dataset.demo === "1";
const VERDICT_TEXT = {
  several: "The answer needs more than one note.",
  together: "More than one note says this.",
  not_notes: "It says this even without your notes.",
  unclear: "I could not find out which note it was.",
  unknown: "It found no answer in these notes.",
  unfinished: "The test did not finish",
};
let asking = false;
let testing = false;
let modelState = "starting";
let stateError = false;
let pollTimer = null;
let current = null;
let lastPulled = [];
let lastQuestion = "";
let togetherIds = [];
let flow = 0;

const LIMIT = 12;
const THREAD_DEFAULT = 0.85;
const THREAD_DIM = 0.06;
const THREAD_ACCENT = "201, 218, 247";
const THREAD_RED = "242, 85, 90";

function threadStrength(drop, weak, marked) {
  if (marked) return 1;
  if (weak || drop === null || drop === undefined) return THREAD_DEFAULT;
  if (drop <= 0) return 0.08;
  if (drop >= LIMIT) return 1;
  return 0.08 + 0.92 * (drop / LIMIT);
}

const threads = {
  notes: new Map(),
  tear: null,
  frozen: null,
  frame: null,
  canvas: null,
  ctx: null,
};

function now() {
  return typeof performance !== "undefined" && performance.now ? performance.now() : Date.now();
}

function prefersReduced() {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function canvasReady() {
  if (!threads.canvas) threads.canvas = document.getElementById("threads");
  const canvas = threads.canvas;
  if (!canvas || typeof canvas.getContext !== "function") return null;
  if (typeof window === "undefined" || !document.documentElement) return null;
  if (!threads.ctx) threads.ctx = canvas.getContext("2d");
  return threads.ctx ? canvas : null;
}

function threadTarget(id, value) {
  const entry = threads.notes.get(id);
  if (!entry) return;
  entry.target = value;
  if (prefersReduced() || typeof requestAnimationFrame !== "function") {
    entry.shown = value;
    entry.anim = null;
    drawThreads();
    return;
  }
  entry.anim = {from: entry.shown, to: value, start: now(), duration: 200};
  kick();
}

function threadsReset(notes) {
  threads.notes = new Map();
  for (const note of notes) {
    threads.notes.set(note.id, {
      shown: THREAD_DEFAULT, target: THREAD_DEFAULT, marked: false, testing: false,
      drop: null, weak: false, anim: null,
    });
  }
  threads.tear = null;
  threads.frozen = null;
  drawThreads();
}

function threadsClear() {
  threads.notes = new Map();
  threads.tear = null;
  threads.frozen = null;
  drawThreads();
}

function threadsMark(ids) {
  for (const [id, entry] of threads.notes) {
    entry.marked = ids.includes(id);
    if (entry.marked) threadTarget(id, 1);
  }
}

function threadsTest(id, on) {
  const entry = threads.notes.get(id);
  if (!entry) return;
  entry.testing = on;
  threadTarget(id, on ? THREAD_DIM : (entry.marked ? 1 : threadStrength(entry.drop, entry.weak, false)));
  drawThreads();
}

function threadsTear(ids, reverse) {
  if (!threads.notes.size) return;
  if (prefersReduced() || typeof requestAnimationFrame !== "function") {
    threads.tear = null;
    threads.frozen = null;
    drawThreads();
    return;
  }
  const frozen = new Map();
  const geometry = threadGeometry();
  if (geometry) {
    for (const item of geometry) frozen.set(item.id, item.points);
  }
  threads.frozen = frozen;
  threads.tear = {ids: new Set(ids), start: now(), duration: 500, reverse: !!reverse};
  kick();
}

function threadsCancelTear() {
  threads.tear = null;
  threads.frozen = null;
  drawThreads();
}

function step() {
  let active = false;
  const t = now();
  for (const entry of threads.notes.values()) {
    if (!entry.anim) continue;
    const k = Math.min(1, (t - entry.anim.start) / entry.anim.duration);
    entry.shown = entry.anim.from + (entry.anim.to - entry.anim.from) * k;
    if (k >= 1) {
      entry.shown = entry.anim.to;
      entry.anim = null;
    } else {
      active = true;
    }
  }
  if (threads.tear) {
    if ((t - threads.tear.start) / threads.tear.duration >= 1) threads.tear = null;
    else active = true;
  }
  drawThreads();
  return active;
}

function kick() {
  if (threads.frame !== null) return;
  if (typeof requestAnimationFrame !== "function") {
    step();
    return;
  }
  threads.frame = requestAnimationFrame(tick);
}

function tick() {
  threads.frame = null;
  if (step()) kick();
}

function answerTextRect(answer, ox, oy) {
  let rect = null;
  if (typeof document.createRange === "function") {
    const range = document.createRange();
    range.selectNodeContents(answer);
    const found = range.getBoundingClientRect();
    if (found && (found.width || found.height)) rect = found;
  }
  if (!rect) rect = answer.getBoundingClientRect();
  return {
    left: rect.left + ox, right: rect.right + ox,
    top: rect.top + oy, bottom: rect.bottom + oy,
    width: rect.width, height: rect.height,
  };
}

function contentRect(node, ox, oy) {
  if (!node || node.hidden) return null;
  let rect;
  if (node.tagName !== "BUTTON" && typeof document.createRange === "function"
      && node.children && node.children.length === 0) {
    const range = document.createRange();
    range.selectNodeContents(node);
    rect = range.getBoundingClientRect();
  } else {
    rect = node.getBoundingClientRect();
  }
  if (!rect || (!rect.width && !rect.height)) return null;
  return {left: rect.left + ox, right: rect.right + ox, top: rect.top + oy, bottom: rect.bottom + oy};
}

function pushCubic(points, p0, p1, p2, p3, steps) {
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    const u = 1 - t;
    points.push({
      x: u * u * u * p0.x + 3 * u * u * t * p1.x + 3 * u * t * t * p2.x + t * t * t * p3.x,
      y: u * u * u * p0.y + 3 * u * u * t * p1.y + 3 * u * t * t * p2.y + t * t * t * p3.y,
    });
  }
}

function pushQuad(points, p0, p1, p2, steps) {
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    const u = 1 - t;
    points.push({
      x: u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
      y: u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
    });
  }
}

function threadLanes(left, right, leftCount, rightCount, width) {
  const leftLanes = [];
  const rightLanes = [];
  for (let i = 0; i < leftCount; i++) leftLanes.push(Math.max(8, left - 24 - i * 14));
  for (let i = 0; i < rightCount; i++) rightLanes.push(Math.min(width - 8, right + 24 + i * 14));
  return {left: leftLanes, right: rightLanes};
}

function threadPoints(sx, sy, ex, ey, narrow, gx, bx) {
  const points = [{x: sx, y: sy}];
  if (narrow) {
    pushCubic(points, {x: sx, y: sy}, {x: sx - 4, y: sy + 8}, {x: gx, y: sy + 2}, {x: gx, y: sy + 24}, 8);
    points.push({x: gx, y: ey - 8});
    pushQuad(points, {x: gx, y: ey - 8}, {x: gx, y: ey}, {x: gx + 8, y: ey}, 6);
    points.push({x: ex, y: ey});
  } else {
    pushCubic(points, {x: sx, y: sy}, {x: sx, y: sy + 4}, {x: bx, y: sy + 4}, {x: bx, y: sy + 24}, 8);
    points.push({x: bx, y: ey - 30});
    pushCubic(points, {x: bx, y: ey - 30}, {x: bx, y: ey - 10}, {x: ex, y: ey - 26}, {x: ex, y: ey}, 8);
  }
  return points;
}

function strokeThread(ctx, points, from) {
  const last = points.length - 1;
  const start = Math.max(0, Math.min(last, Math.round(from * last)));
  ctx.moveTo(points[start].x, points[start].y);
  for (let i = start + 1; i < points.length; i++) ctx.lineTo(points[i].x, points[i].y);
}

function threadGeometry() {
  const answer = document.getElementById("answer");
  if (!answer || typeof answer.getBoundingClientRect !== "function") return null;
  const a = answer.getBoundingClientRect();
  if (!a.width && !a.height) return null;
  const ox = window.scrollX || 0;
  const oy = window.scrollY || 0;
  const text = answerTextRect(answer, ox, oy);
  const narrow = (window.innerWidth || 0) < 900;
  const width = Math.max(document.documentElement.clientWidth || window.innerWidth || 1, 1);
  const ids = [...threads.notes.keys()];
  const items = [];
  for (const id of ids) {
    const entry = threads.notes.get(id);
    const card = cardFor(id);
    if (!entry || !card || typeof card.getBoundingClientRect !== "function") continue;
    const r = card.getBoundingClientRect();
    if (!r.width && !r.height) continue;
    items.push({
      id: id, entry: entry,
      left: r.left + ox, right: r.right + ox,
      top: r.top + oy, width: r.width, height: r.height,
    });
  }
  let centralLeft = text.left;
  let centralRight = text.right;
  if (!narrow) {
    for (const id of ["read-count", "why", "back", "pull-together", "verdict", "weak", "before", "back-hint"]) {
      const r = contentRect(document.getElementById(id), ox, oy);
      if (r) {
        centralLeft = Math.min(centralLeft, r.left);
        centralRight = Math.max(centralRight, r.right);
      }
    }
  }
  const center = (centralLeft + centralRight) / 2;
  const sides = items.map((item, index) => {
    if (narrow) return "left";
    const ex = item.left + item.width / 2;
    if (Math.abs(ex - center) < 1) return index % 2 ? "right" : "left";
    return ex < center ? "left" : "right";
  });
  const leftItems = items.filter((item, index) => sides[index] === "left");
  const rightItems = items.filter((item, index) => sides[index] === "right");
  const lanes = threadLanes(centralLeft, centralRight, leftItems.length, rightItems.length, width);
  const fractionFor = (side, item) => {
    const group = side === "left" ? leftItems : rightItems;
    const j = group.indexOf(item);
    const lo = side === "left" ? 0.22 : 0.56;
    const hi = side === "left" ? 0.44 : 0.78;
    return lo + (hi - lo) * ((j + 1) / (group.length + 1));
  };
  return items.map((item, index) => {
    let sx, sy, ex, ey, gx, bx;
    if (narrow) {
      gx = 8;
      ex = item.left;
      ey = item.top + item.height / 2;
      sx = text.left;
      sy = text.bottom;
    } else {
      ex = item.left + item.width / 2;
      ey = item.top;
      const side = sides[index];
      const group = side === "left" ? leftItems : rightItems;
      bx = (side === "left" ? lanes.left : lanes.right)[group.indexOf(item)];
      sx = text.left + text.width * fractionFor(side, item);
      sy = text.bottom;
    }
    return {id: item.id, entry: item.entry, points: threadPoints(sx, sy, ex, ey, narrow, gx, bx)};
  });
}

function drawThreads() {
  const canvas = canvasReady();
  if (!canvas) return;
  const ctx = threads.ctx;
  const doc = document.documentElement;
  const width = Math.max(doc.clientWidth || window.innerWidth || 1, 1);
  const height = Math.max(doc.scrollHeight || 0, window.innerHeight || 0, 1);
  const dpr = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  if (!threads.notes.size) return;
  const geometry = threadGeometry();
  if (!geometry) return;
  const t = now();
  for (const item of geometry) {
    const entry = item.entry;
    const red = entry.marked;
    const strength = entry.testing ? THREAD_DIM : entry.shown;
    const rgb = red ? THREAD_RED : THREAD_ACCENT;
    const alpha = red ? 0.95 : Math.max(0.05, Math.min(1, strength));
    const lineWidth = red ? 2.6 : 1 + 1.8 * strength;
    const frozen = threads.frozen && threads.frozen.get(item.id);
    let from = 0;
    if (threads.tear && threads.tear.ids.has(item.id)) {
      const p = Math.min(1, Math.max(0, (t - threads.tear.start) / threads.tear.duration));
      from = threads.tear.reverse ? 1 - p : p;
    }
    ctx.beginPath();
    strokeThread(ctx, frozen || item.points, from);
    ctx.strokeStyle = "rgba(" + rgb + ", " + alpha.toFixed(3) + ")";
    ctx.lineWidth = lineWidth;
    ctx.lineCap = "round";
    ctx.stroke();
  }
}

if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
  window.addEventListener("resize", drawThreads);
  window.addEventListener("load", drawThreads);
}
if (typeof ResizeObserver === "function" && document.body) {
  new ResizeObserver(drawThreads).observe(document.body);
}

function updateButtons() {
  const busy = asking || testing || modelState === "starting";
  for (const button of document.querySelectorAll(
    "#ask, .demo-question, .card-pull, #pull-together, #back, .pulled-back"
  )) {
    button.disabled = busy;
  }
  document.getElementById("why").disabled = busy || !current;
}

function showError(text) {
  const error = document.getElementById("error");
  error.textContent = text;
  error.hidden = false;
}

function hideError() {
  document.getElementById("error").hidden = true;
}

function syncAskElse() {
  const shown = !document.getElementById("result").hidden;
  document.getElementById("ask-else").hidden = !(DEMO && shown);
}

function fillNotes(state) {
  const count = state.notes.length;
  const summary = document.getElementById("count");
  if (DEMO) {
    summary.textContent = plural(count, "demo note") + " of Nell Ashby, a made-up designer";
    summary.title = state.folder;
  } else {
    summary.textContent = plural(count, "note") + " in " + state.folder;
  }
  fill("notes", state.notes.map(n => listItem(n.name, size(n.size))));
  if (state.skipped.length) {
    document.getElementById("skipped-section").hidden = false;
    fill("skipped", state.skipped.map(s => listItem(s.name, s.why)));
  }
  if (state.pulled.length) {
    document.getElementById("pulled-section").hidden = false;
    fill("pulled", state.pulled.map(p => {
      const li = el("li");
      li.append(el("span", "name", p.name));
      const button = el("button", "pulled-back", "Put it back");
      button.type = "button";
      button.addEventListener("click", () => putBackOne(p.id));
      li.append(button);
      return li;
    }));
  } else {
    document.getElementById("pulled-section").hidden = true;
    fill("pulled", []);
  }
}

function showModel(model) {
  const status = document.getElementById("ai-status");
  if (model.state === "ready") {
    status.hidden = true;
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    return;
  }
  status.replaceChildren();
  if (model.state === "starting") {
    status.append(el("span", "", "The AI is starting"));
    if (model.line) status.append(el("span", "model-line", model.line));
  } else {
    status.append(el("span", "", "The AI did not answer. Ask again."));
  }
  status.hidden = false;
  if (!pollTimer) pollTimer = setTimeout(refresh, 1000);
}

async function refresh() {
  pollTimer = null;
  let state;
  try {
    const res = await fetch("/api/state");
    if (!res.ok) throw new Error(res.status);
    state = await res.json();
  } catch (e) {
    stateError = true;
    showError("The notes did not load. Reload the page.");
    pollTimer = setTimeout(refresh, 2000);
    return;
  }
  if (stateError) {
    stateError = false;
    hideError();
  }
  fillNotes(state);
  modelState = state.model.state;
  showModel(state.model);
  updateButtons();
}

function resetWhy() {
  const verdict = document.getElementById("verdict");
  verdict.hidden = true;
  verdict.textContent = "";
  document.getElementById("weak").hidden = true;
  document.getElementById("before").hidden = true;
  document.getElementById("back").hidden = true;
  document.getElementById("back-hint").hidden = true;
  document.getElementById("pull-together").hidden = true;
  const why = document.getElementById("why");
  why.hidden = false;
  document.getElementById("actions").hidden = false;
}

function releaseAnswer() {
  const answer = document.getElementById("answer");
  if (answer.style) {
    answer.style.height = "";
    answer.style.overflow = "";
  }
  document.getElementById("result").classList.remove("reasking");
}

function showThinking(question) {
  const result = document.getElementById("result");
  result.hidden = false;
  releaseAnswer();
  document.getElementById("asked").textContent = question;
  const answer = document.getElementById("answer");
  answer.className = "answer";
  answer.textContent = "Thinking...";
  document.getElementById("read-count").textContent = "";
  document.getElementById("cards").replaceChildren();
  document.getElementById("thread-hint").hidden = true;
  threadsClear();
  document.getElementById("actions").hidden = true;
  document.getElementById("verdict").hidden = true;
  document.getElementById("weak").hidden = true;
  document.getElementById("before").hidden = true;
  document.getElementById("back").hidden = true;
  document.getElementById("back-hint").hidden = true;
  document.getElementById("pull-together").hidden = true;
  current = null;
  lastPulled = [];
  syncAskElse();
}

function hideResult() {
  document.getElementById("result").hidden = true;
  releaseAnswer();
  syncAskElse();
}

function focusNext() {
  for (const button of document.querySelectorAll("#cards .card-pull, #pull-together, #back, #why")) {
    if (!button.hidden && !button.disabled) {
      button.focus();
      return;
    }
  }
  document.getElementById("question").focus();
}

function buildCard(note) {
  const li = el("li", "card");
  li.dataset.id = note.id;
  const label = el("p", "card-label");
  label.hidden = true;
  li.append(label);
  li.append(el("h3", "card-name", note.name));
  const shown = (note.before ? "...\n" : "") + note.text + (note.after ? "\n..." : "");
  li.append(el("p", "card-text", shown));
  if (note.cut) li.append(el("p", "card-cut", "The AI read only this part of the note."));
  const without = el("p", "without");
  without.hidden = true;
  li.append(without);
  const only = el("p", "only");
  only.hidden = true;
  li.append(only);
  const pull = el("button", "card-pull", "Pull it out");
  pull.type = "button";
  pull.hidden = true;
  pull.addEventListener("click", () => pullNotes([note.id]));
  li.append(pull);
  return li;
}

function showAnswer(text) {
  const answer = document.getElementById("answer");
  answer.className = "answer" + (text.length <= 18 ? " short" : "");
  answer.textContent = text;
}

function fillCards(notes) {
  const cards = document.getElementById("cards");
  cards.dataset.count = String(notes.length);
  for (const note of notes) cards.append(buildCard(note));
}

function showResult(data, question, returning) {
  const answer = document.getElementById("answer");
  const readCount = document.getElementById("read-count");
  document.getElementById("result").hidden = false;
  releaseAnswer();
  document.getElementById("asked").textContent = question;
  document.getElementById("cards").replaceChildren();
  resetWhy();
  syncAskElse();
  lastPulled = [];
  lastQuestion = question;
  if (!data.notes.length) {
    current = null;
    answer.className = "answer message";
    answer.textContent = data.answer;
    readCount.textContent = "";
    document.getElementById("thread-hint").hidden = true;
    threadsClear();
    document.getElementById("actions").hidden = true;
    updateButtons();
    document.getElementById("question").focus();
    return;
  }
  current = {ask: data.ask, question: question, notes: data.notes, answer: data.answer};
  showAnswer(data.answer);
  readCount.textContent = "It read " + plural(data.notes.length, "note") + ".";
  fillCards(data.notes);
  document.getElementById("thread-hint").hidden = true;
  threadsReset(data.notes);
  if (returning && returning.length) {
    const ids = data.notes.filter(n => returning.includes(n.name)).map(n => n.id);
    if (ids.length) threadsTear(ids, true);
  }
  updateButtons();
  document.getElementById("why").focus();
}

function cardFor(id) {
  for (const card of document.querySelectorAll("#cards .card")) {
    if (card.dataset.id === id) return card;
  }
  return null;
}

function setPending(card) {
  const box = card.querySelector(".without");
  box.hidden = false;
  box.replaceChildren("Asking without this note...");
}

function setWithoutAnswer(card, answer) {
  const box = card.querySelector(".without");
  box.hidden = false;
  box.replaceChildren("Without this note it says: ", el("strong", "", answer));
}

function setOnlyAnswer(card, answer) {
  const box = card.querySelector(".only");
  if (!box) return;
  box.hidden = false;
  box.replaceChildren("With only this note it says: ", el("strong", "", answer));
}

function showVerdict(event) {
  const verdict = document.getElementById("verdict");
  const weak = document.getElementById("weak");
  const why = document.getElementById("why");
  const cards = [...document.querySelectorAll("#cards .card")];
  for (const card of cards) {
    card.classList.remove("testing");
    if (card.dataset.state === "pending") {
      card.dataset.state = "done";
      card.querySelector(".without").hidden = true;
    }
  }
  for (const [id, entry] of threads.notes) {
    if (entry.testing) threadsTest(id, false);
  }
  document.getElementById("thread-hint").hidden = cards.length <= 1 || event.verdict === "unknown";
  why.hidden = true;
  document.getElementById("actions").hidden = false;
  weak.hidden = !event.weak;
  if (event.verdict === "one" || event.verdict === "several") {
    const several = event.verdict === "several";
    verdict.hidden = !several;
    if (several) verdict.textContent = VERDICT_TEXT.several;
    document.getElementById("actions").hidden = !several;
    const marked = event.notes;
    const ordered = [];
    for (const id of marked) {
      const card = cardFor(id);
      if (card) ordered.push(card);
    }
    for (const card of cards) {
      if (!ordered.includes(card)) ordered.push(card);
    }
    for (const card of ordered) document.getElementById("cards").append(card);
    for (const card of cards) {
      if (marked.includes(card.dataset.id)) {
        card.classList.add("culprit");
        const label = card.querySelector(".card-label");
        label.textContent = several
          ? "The answer needs this note."
          : "This note made it say that. Is it out of date?";
        label.hidden = false;
        card.querySelector(".card-pull").hidden = false;
      } else {
        card.classList.add("faded");
      }
    }
    threadsMark(marked);
    focusNext();
    return;
  }
  if (event.verdict === "together") {
    verdict.textContent = VERDICT_TEXT.together;
    verdict.hidden = false;
    togetherIds = event.notes.slice();
    document.getElementById("pull-together").hidden = false;
    const marked = event.notes;
    const ordered = [];
    for (const id of marked) {
      const card = cardFor(id);
      if (card) ordered.push(card);
    }
    for (const card of cards) {
      if (!ordered.includes(card)) ordered.push(card);
    }
    for (const card of ordered) document.getElementById("cards").append(card);
    for (const card of cards) {
      card.classList.add(marked.includes(card.dataset.id) ? "culprit" : "faded");
    }
    threadsMark(marked);
    updateButtons();
    focusNext();
    return;
  }
  verdict.textContent = VERDICT_TEXT[event.verdict] || VERDICT_TEXT.unclear;
  verdict.hidden = false;
  focusNext();
}

async function runWhy() {
  if (!current || asking || testing || !current.ask) return;
  testing = true;
  updateButtons();
  hideError();
  for (const card of document.querySelectorAll("#cards .card")) {
    card.dataset.state = "pending";
    setPending(card);
  }
  const order = current.notes.map(n => n.id).reverse();
  const tested = new Set();
  const startTest = (id) => {
    const card = cardFor(id);
    if (card) card.classList.add("testing");
    threadsTest(id, true);
  };
  if (order.length) startTest(order[0]);
  const endTest = (id, event) => {
    tested.add(id);
    const card = cardFor(id);
    if (card) {
      card.dataset.state = "done";
      card.classList.remove("testing");
      setWithoutAnswer(card, event.answer);
    }
    const entry = threads.notes.get(id);
    if (entry) {
      entry.drop = event.drop;
      entry.weak = event.drop === null || event.drop === undefined;
    }
    threadsTest(id, false);
    const next = order.find(other => !tested.has(other));
    if (next) startTest(next);
  };
  let verdict = null;
  try {
    let res;
    try {
      res = await fetch("/api/why", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ask: current.ask}),
      });
    } catch (e) {
      showError("The test did not go through. Ask again.");
      return;
    }
    if (!res.ok) {
      showError("Ask again.");
      return;
    }
    const take = (line) => {
      const event = JSON.parse(line);
      if (event.verdict) {
        verdict = event;
      } else if (event.only && event.only.length === 1) {
        const card = cardFor(event.only[0]);
        if (card) setOnlyAnswer(card, event.answer);
      } else if (event.without.length === 1) {
        endTest(event.without[0], event);
      }
    };
    try {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        buffer += decoder.decode(chunk.value, {stream: true});
        let index;
        while ((index = buffer.indexOf("\n")) >= 0) {
          const line = buffer.slice(0, index).trim();
          buffer = buffer.slice(index + 1);
          if (line) take(line);
        }
      }
      if (buffer.trim()) take(buffer.trim());
    } catch (e) {
      verdict = null;
    }
  } finally {
    testing = false;
    updateButtons();
  }
  showVerdict(verdict || {verdict: "unfinished", notes: [], weak: false});
}

function showReasking(text, clearCards) {
  const result = document.getElementById("result");
  result.hidden = false;
  document.getElementById("before").hidden = true;
  const answer = document.getElementById("answer");
  const keepHeight = !clearCards && typeof answer.getBoundingClientRect === "function"
    ? answer.getBoundingClientRect().height : 0;
  answer.className = "answer";
  answer.textContent = text;
  if (answer.style) {
    answer.style.height = keepHeight ? keepHeight + "px" : "";
    answer.style.overflow = keepHeight ? "visible" : "";
  }
  document.getElementById("back").hidden = true;
  document.getElementById("back-hint").hidden = true;
  if (clearCards) {
    releaseAnswer();
    document.getElementById("read-count").textContent = "";
    document.getElementById("actions").hidden = true;
    document.getElementById("verdict").hidden = true;
    document.getElementById("weak").hidden = true;
    document.getElementById("pull-together").hidden = true;
    document.getElementById("cards").replaceChildren();
    threadsClear();
  } else {
    result.classList.add("reasking");
  }
  document.getElementById("thread-hint").hidden = true;
  current = null;
  updateButtons();
  syncAskElse();
}

async function askAgain(question) {
  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: question}),
    });
    const data = await res.json();
    return res.ok ? data : null;
  } catch (e) {
    return null;
  }
}

async function pullNotes(ids) {
  if (!current || asking || testing || !ids.length) return;
  const my = ++flow;
  hideError();
  asking = true;
  updateButtons();
  const leaving = ids.map(cardFor).filter(Boolean);
  for (const card of leaving) card.classList.add("leaving");
  threadsTear(ids, false);
  let res, data;
  try {
    res = await fetch("/api/pull", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ask: current.ask, notes: ids}),
    });
    data = await res.json();
  } catch (e) {
    for (const card of leaving) card.classList.remove("leaving");
    threadsCancelTear();
    asking = false;
    updateButtons();
    showError("The note did not move. Try again.");
    return;
  }
  if (!res.ok) {
    for (const card of leaving) card.classList.remove("leaving");
    threadsCancelTear();
    asking = false;
    updateButtons();
    showError(data.error || "The note did not move.");
    return;
  }
  const question = current.question;
  const oldAnswer = current.answer;
  const pulled = data.pulled;
  const reduce = prefersReduced();
  const gone = reduce ? Promise.resolve() : new Promise(done => setTimeout(done, 500));
  showReasking(pulled.length > 1 ? "Asking again without them" : "Asking again without it", false);
  refresh();
  const reply = await askAgain(question);
  asking = false;
  updateButtons();
  await gone;
  if (flow !== my) return;
  for (const card of leaving) card.remove();
  if (!reply) {
    hideResult();
    showError("The question did not go through. Ask again.");
    return;
  }
  showAfterPull(question, oldAnswer, reply, pulled);
  refresh();
}

function showAfterPull(question, oldAnswer, data, pulled) {
  const result = document.getElementById("result");
  result.hidden = false;
  releaseAnswer();
  document.getElementById("asked").textContent = question;
  const before = document.getElementById("before");
  before.textContent = "Before: " + oldAnswer;
  before.hidden = false;
  const answer = document.getElementById("answer");
  const readCount = document.getElementById("read-count");
  document.getElementById("cards").replaceChildren();
  document.getElementById("why").hidden = true;
  document.getElementById("verdict").hidden = true;
  document.getElementById("weak").hidden = true;
  document.getElementById("pull-together").hidden = true;
  const actions = document.getElementById("actions");
  actions.hidden = false;
  const back = document.getElementById("back");
  back.hidden = false;
  document.getElementById("back-hint").hidden = false;
  lastPulled = pulled.slice();
  lastQuestion = question;
  if (!data.notes.length) {
    current = null;
    answer.className = "answer";
    answer.textContent = data.answer;
    readCount.textContent = "";
    document.getElementById("thread-hint").hidden = true;
    threadsClear();
  } else {
    current = {ask: data.ask, question: question, notes: data.notes, answer: data.answer};
    showAnswer("Now it says " + withPeriod(data.answer));
    readCount.textContent = "It read " + plural(data.notes.length, "note") + ".";
    fillCards(data.notes);
    document.getElementById("thread-hint").hidden = true;
    threadsReset(data.notes);
  }
  syncAskElse();
  updateButtons();
  back.focus();
}

async function postBack(ids) {
  try {
    const res = await fetch("/api/back", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({notes: ids}),
    });
    const data = await res.json();
    return {ok: res.ok, data: data};
  } catch (e) {
    return {ok: false, data: {}};
  }
}

async function putBack() {
  if (asking || testing || !lastPulled.length) return;
  const my = ++flow;
  hideError();
  const ids = lastPulled.map(p => p.id);
  const question = lastQuestion;
  asking = true;
  updateButtons();
  const reply = await postBack(ids);
  if (!reply.ok) {
    asking = false;
    updateButtons();
    showError(reply.data.error || "The note did not move.");
    return;
  }
  const returning = lastPulled.map(p => p.name);
  lastPulled = [];
  showReasking("Asking again with it", true);
  refresh();
  const data = await askAgain(question);
  asking = false;
  if (flow !== my) return;
  if (!data) {
    updateButtons();
    hideResult();
    showError("The question did not go through. Ask again.");
    return;
  }
  showResult(data, question, returning);
  refresh();
}

async function putBackOne(id) {
  if (asking || testing) return;
  hideError();
  asking = true;
  updateButtons();
  const reply = await postBack([id]);
  asking = false;
  updateButtons();
  if (!reply.ok) {
    showError(reply.data.error || "The note did not move.");
    return;
  }
  lastPulled = lastPulled.filter(p => p.id !== id);
  if (!lastPulled.length && !document.getElementById("back").hidden) {
    document.getElementById("back").hidden = true;
    document.getElementById("back-hint").hidden = true;
  }
  refresh();
}

function markAsked(question) {
  for (const button of document.querySelectorAll(".demo-question")) {
    button.hidden = button.textContent === question;
  }
}

async function askQuestion(question) {
  question = question.trim();
  if (!question || asking || testing) return;
  const my = ++flow;
  asking = true;
  updateButtons();
  hideError();
  markAsked(question);
  showThinking(question);
  let res, data;
  try {
    res = await fetch("/api/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: question}),
    });
    data = await res.json();
  } catch (e) {
    asking = false;
    if (flow !== my) return;
    updateButtons();
    hideResult();
    showError("The question did not go through. Ask again.");
    return;
  }
  asking = false;
  if (flow !== my) return;
  if (!res.ok) {
    updateButtons();
    hideResult();
    showError(data.error || "Ask a question.");
    return;
  }
  showResult(data, question);
  refresh();
}

document.getElementById("ask-form").addEventListener("submit", (e) => {
  e.preventDefault();
  askQuestion(document.getElementById("question").value);
});

document.getElementById("why").addEventListener("click", runWhy);
document.getElementById("pull-together").addEventListener("click", () => pullNotes(togetherIds));
document.getElementById("back").addEventListener("click", putBack);

for (const button of document.querySelectorAll(".demo-question")) {
  button.addEventListener("click", () => {
    document.getElementById("question").value = button.textContent;
    askQuestion(button.textContent);
  });
}

refresh();
