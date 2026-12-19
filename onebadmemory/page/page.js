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
let pollTimer = null;
let current = null;

function updateButtons() {
  const busy = asking || testing || modelState === "starting";
  for (const button of document.querySelectorAll("#ask, .demo-question")) {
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
    summary.textContent = count + (count === 1 ? " demo note of " : " demo notes of ")
      + "Nell Ashby, a made-up designer";
    summary.title = state.folder;
  } else {
    summary.textContent = count + (count === 1 ? " note in " : " notes in ") + state.folder;
  }
  fill("notes", state.notes.map(n => listItem(n.name, size(n.size))));
  if (state.skipped.length) {
    document.getElementById("skipped-section").hidden = false;
    fill("skipped", state.skipped.map(s => listItem(s.name, s.why)));
  }
  if (state.pulled.length) {
    document.getElementById("pulled-section").hidden = false;
    fill("pulled", state.pulled.map(p => listItem(p.name)));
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
    showError("The notes did not load. Reload the page.");
    return;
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

function showResult(data, question) {
  const answer = document.getElementById("answer");
  const readCount = document.getElementById("read-count");
  document.getElementById("result").hidden = false;
  document.getElementById("asked").textContent = question;
  document.getElementById("cards").replaceChildren();
  resetWhy();
  syncAskElse();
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
  const count = data.notes.length;
  readCount.textContent = "It read " + count + (count === 1 ? " note." : " notes.");
  const cards = document.getElementById("cards");
  for (const note of data.notes) {
    const li = el("li", "card");
    li.dataset.id = note.id;
    const label = el("p", "card-label");
    label.hidden = true;
    li.append(label);
    li.append(el("h3", "card-name", note.name));
    li.append(el("p", "card-text", note.text));
    if (note.cut) li.append(el("p", "card-cut", "Only the start of this note was read."));
    const without = el("div", "without");
    without.hidden = true;
    without.append(el("p", "without-label"));
    without.append(el("p", "without-text"));
    li.append(without);
    cards.append(li);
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

function setWithout(card, label, text) {
  const box = card.querySelector(".without");
  box.hidden = false;
  box.querySelector(".without-label").textContent = label;
  const line = box.querySelector(".without-text");
  line.textContent = text;
  line.hidden = !text;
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
    verdict.hidden = true;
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
        label.textContent = "This note made it say that. Is it out of date?";
        label.hidden = false;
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
    focusNext();
    return;
  }
  verdict.textContent = VERDICT_TEXT[event.verdict] || VERDICT_TEXT.unclear;
  verdict.hidden = false;
  focusNext();
}

async function runWhy() {
  if (!current || testing || !current.ask) return;
  testing = true;
  updateButtons();
  hideError();
  for (const card of document.querySelectorAll("#cards .card")) {
    card.dataset.state = "pending";
    setWithout(card, "Asking without this note...", "");
  }
  let res;
  try {
    res = await fetch("/api/why", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ask: current.ask}),
    });
  } catch (e) {
    testing = false;
    updateButtons();
    showError("The test did not go through. Ask again.");
    return;
  }
  if (!res.ok) {
    testing = false;
    updateButtons();
    showError("Ask again.");
    return;
  }
  let verdict = null;
  const take = (line) => {
    const event = JSON.parse(line);
    if (event.verdict) {
      verdict = event;
    } else if (event.without.length === 1) {
      const card = cardFor(event.without[0]);
      if (card) {
        card.dataset.state = "done";
        setWithout(card, "Without this note", event.answer);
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
  testing = false;
  showVerdict(verdict || {verdict: "unfinished", notes: [], weak: false});
  updateButtons();
}

async function askQuestion(question) {
  question = question.trim();
  if (!question || asking || testing) return;
  asking = true;
  updateButtons();
  hideError();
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

for (const button of document.querySelectorAll(".demo-question")) {
  button.addEventListener("click", () => {
    document.getElementById("question").value = button.textContent;
    askQuestion(button.textContent);
  });
}

refresh();
