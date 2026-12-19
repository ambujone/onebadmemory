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
let asking = false;
let modelState = "starting";
let pollTimer = null;

function updateAsk() {
  const off = asking || modelState === "starting";
  for (const button of document.querySelectorAll("#ask, .demo-question")) {
    button.disabled = off;
  }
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
  updateAsk();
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
  syncAskElse();
}

function hideResult() {
  document.getElementById("result").hidden = true;
  syncAskElse();
}

function showResult(data, question) {
  const answer = document.getElementById("answer");
  const readCount = document.getElementById("read-count");
  document.getElementById("result").hidden = false;
  document.getElementById("asked").textContent = question;
  document.getElementById("cards").replaceChildren();
  syncAskElse();
  if (!data.notes.length) {
    answer.className = "answer message";
    answer.textContent = data.answer;
    readCount.textContent = "";
    return;
  }
  answer.className = "answer";
  answer.textContent = data.answer;
  const count = data.notes.length;
  readCount.textContent = "It read " + count + (count === 1 ? " note." : " notes.");
  const cards = document.getElementById("cards");
  for (const note of data.notes) {
    const li = el("li", "card");
    li.append(el("h3", "card-name", note.name));
    li.append(el("p", "card-text", note.text));
    if (note.cut) li.append(el("p", "card-cut", "Only the start of this note was read."));
    cards.append(li);
  }
}

async function askQuestion(question) {
  question = question.trim();
  if (!question || asking) return;
  asking = true;
  updateAsk();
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
    updateAsk();
    hideResult();
    showError("The question did not go through. Ask again.");
    return;
  }
  asking = false;
  updateAsk();
  if (!res.ok) {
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

for (const button of document.querySelectorAll(".demo-question")) {
  button.addEventListener("click", () => {
    document.getElementById("question").value = button.textContent;
    askQuestion(button.textContent);
  });
}

refresh();
