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

function showThinking(question) {
  const result = document.getElementById("result");
  result.hidden = false;
  document.getElementById("asked").textContent = question;
  const answer = document.getElementById("answer");
  answer.className = "answer";
  answer.textContent = "Thinking...";
  document.getElementById("read-count").textContent = "";
  document.getElementById("cards").replaceChildren();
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
  li.append(el("p", "card-text", note.text));
  if (note.cut) li.append(el("p", "card-cut", "Only the start of this note was read."));
  const without = el("p", "without");
  without.hidden = true;
  li.append(without);
  const pull = el("button", "card-pull", "Pull it out");
  pull.type = "button";
  pull.hidden = true;
  pull.addEventListener("click", () => pullNotes([note.id]));
  li.append(pull);
  return li;
}

function showResult(data, question) {
  const answer = document.getElementById("answer");
  const readCount = document.getElementById("read-count");
  document.getElementById("result").hidden = false;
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
    document.getElementById("actions").hidden = true;
    updateButtons();
    document.getElementById("question").focus();
    return;
  }
  current = {ask: data.ask, question: question, notes: data.notes, answer: data.answer};
  answer.className = "answer";
  answer.textContent = data.answer;
  readCount.textContent = "It read " + plural(data.notes.length, "note") + ".";
  const cards = document.getElementById("cards");
  for (const note of data.notes) cards.append(buildCard(note));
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

function showVerdict(event) {
  const verdict = document.getElementById("verdict");
  const weak = document.getElementById("weak");
  const why = document.getElementById("why");
  const cards = [...document.querySelectorAll("#cards .card")];
  for (const card of cards) {
    if (card.dataset.state === "pending") {
      card.dataset.state = "done";
      card.querySelector(".without").hidden = true;
    }
  }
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
      } else if (event.without.length === 1) {
        const card = cardFor(event.without[0]);
        if (card) {
          card.dataset.state = "done";
          setWithoutAnswer(card, event.answer);
        }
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
  answer.className = "answer";
  answer.textContent = text;
  document.getElementById("read-count").textContent = "";
  document.getElementById("actions").hidden = true;
  document.getElementById("verdict").hidden = true;
  document.getElementById("weak").hidden = true;
  document.getElementById("back").hidden = true;
  document.getElementById("back-hint").hidden = true;
  document.getElementById("pull-together").hidden = true;
  if (clearCards) document.getElementById("cards").replaceChildren();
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
  hideError();
  asking = true;
  updateButtons();
  let res, data;
  try {
    res = await fetch("/api/pull", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ask: current.ask, notes: ids}),
    });
    data = await res.json();
  } catch (e) {
    asking = false;
    updateButtons();
    showError("The note did not move. Try again.");
    return;
  }
  if (!res.ok) {
    asking = false;
    updateButtons();
    showError(data.error || "The note did not move.");
    return;
  }
  const question = current.question;
  const oldAnswer = current.answer;
  const pulled = data.pulled;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const leaving = ids.map(cardFor).filter(Boolean);
  for (const card of leaving) card.classList.add("leaving");
  const gone = reduce ? Promise.resolve() : new Promise(done => setTimeout(done, 500));
  showReasking(pulled.length > 1 ? "Asking again without them" : "Asking again without it", false);
  refresh();
  const reply = await askAgain(question);
  await gone;
  for (const card of leaving) card.remove();
  asking = false;
  if (!reply) {
    updateButtons();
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
  } else {
    current = {ask: data.ask, question: question, notes: data.notes, answer: data.answer};
    answer.className = "answer";
    answer.textContent = "Now it says " + withPeriod(data.answer);
    readCount.textContent = "It read " + plural(data.notes.length, "note") + ".";
    const cards = document.getElementById("cards");
    for (const note of data.notes) cards.append(buildCard(note));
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
  lastPulled = [];
  showReasking("Asking again with it", true);
  refresh();
  const data = await askAgain(question);
  asking = false;
  if (!data) {
    updateButtons();
    hideResult();
    showError("The question did not go through. Ask again.");
    return;
  }
  showResult(data, question);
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
    updateButtons();
    hideResult();
    showError("The question did not go through. Ask again.");
    return;
  }
  asking = false;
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
