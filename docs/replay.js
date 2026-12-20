/* Answers the page from recording.json. It replaces fetch for the five API paths,
   streams the lines of /api/why with the recorded times between them and keeps the
   pulled out notes in this page only, so a reload starts fresh. Nothing here is
   made up: what was not recorded gets a plain sentence. */
"use strict";
(function () {
  const UNKNOWN_QUESTION = "This page is a recording. It knows only the questions below.";
  const UNKNOWN_STATE = "This page is a recording. It does not have that answer. Reload the page to start over.";
  const NOT_RECORDED = "This page is a recording. That was not recorded. Reload the page to start over.";
  const NO_RECORDING = "This page could not load its recording. Reload the page.";

  const PREFIX = "pulled-out/";
  const scope = typeof globalThis !== "undefined" ? globalThis : this;
  const realFetch = scope.fetch;

  const loaded = realFetch("recording.json").then((res) => {
    if (!res.ok) throw new Error("recording.json " + res.status);
    return res.json();
  });
  loaded.catch(sayBroken);

  const pulled = [];        // ids of the pulled out notes, like "pulled-out/a.txt", sorted
  let nextAsk = 1;
  const asks = new Map();   // ask number -> step of the recording

  function sayBroken() {
    if (typeof document === "undefined" || !document.getElementById) return;
    const count = document.getElementById("count");
    if (count) {
      count.textContent = NO_RECORDING;
      count.hidden = false;
    }
  }

  function original(id) {
    return id.slice(PREFIX.length);
  }

  function outNow() {
    return pulled.map(original);
  }

  function involved(steps) {
    const ids = new Set();
    for (const step of steps) {
      for (const note of step.ask.notes) ids.add(note.id);
      for (const id of step.pulled) ids.add(id);
    }
    return ids;
  }

  function matter(steps) {
    const ids = involved(steps);
    return outNow().filter((id) => ids.has(id)).sort();
  }

  function sameList(a, b) {
    return a.length === b.length && a.every((value, i) => value === b[i]);
  }

  function normalizeQuestion(text) {
    return text
      .toLowerCase()
      .trim()
      .replace(/\s+/g, " ")
      .replace(/[.?!]+$/, "")
      .trim();
  }

  function findStep(recording, question) {
    const wanted = normalizeQuestion(question);
    const steps = recording.steps.filter((step) => normalizeQuestion(step.question) === wanted);
    if (!steps.length) return {questionKnown: false, step: null};
    const out = matter(steps);
    for (const step of steps) {
      if (sameList(step.pulled, out)) return {questionKnown: true, step: step};
    }
    return {questionKnown: true, step: null};
  }

  function reply(status, value) {
    return Promise.resolve({
      ok: status >= 200 && status < 300,
      status: status,
      json: () => Promise.resolve(value),
    });
  }

  function stateReply(recording) {
    const gone = new Set(outNow());
    return reply(200, {
      folder: recording.state.folder,
      notes: recording.state.notes.filter((note) => !gone.has(note.id)),
      pulled: pulled.map((id) => ({id: id, name: original(id)})),
      skipped: recording.state.skipped,
      model: recording.state.model,
    });
  }

  function askReply(recording, body) {
    const question = typeof body.question === "string" ? body.question.trim() : "";
    if (!question) return reply(400, {error: "Ask a question."});
    const found = findStep(recording, question);
    if (!found.questionKnown) {
      return reply(200, {ask: 0, answer: UNKNOWN_QUESTION, notes: [], seconds: 0});
    }
    if (!found.step) {
      return reply(200, {ask: 0, answer: UNKNOWN_STATE, notes: [], seconds: 0});
    }
    const number = nextAsk;
    nextAsk += 1;
    asks.set(number, found.step);
    const ask = found.step.ask;
    return reply(200, {ask: number, answer: ask.answer, notes: ask.notes, seconds: ask.seconds});
  }

  function whyReply(step) {
    const lines = step.why;
    const encoder = new TextEncoder();
    let body;
    if (typeof ReadableStream === "function") {
      body = new ReadableStream({
        start(controller) {
          let at = 0;
          for (const line of lines) {
            const wait = Math.max(0, line.time - at);
            at = line.time;
            setTimeout(() => {
              controller.enqueue(encoder.encode(JSON.stringify(line.event) + "\n"));
            }, wait * 1000);
          }
          setTimeout(() => controller.close(), Math.max(0, at) * 1000 + 10);
        },
      });
    } else {
      let index = 0;
      let at = 0;
      body = {
        getReader: () => ({
          read: () => new Promise((resolve) => {
            if (index >= lines.length) return resolve({done: true});
            const line = lines[index];
            const wait = Math.max(0, line.time - at);
            at = line.time;
            setTimeout(() => {
              index += 1;
              resolve({done: false, value: encoder.encode(JSON.stringify(line.event) + "\n")});
            }, wait * 1000);
          }),
        }),
      };
    }
    return Promise.resolve({ok: true, status: 200, body: body});
  }

  function pullReply(recording, body) {
    const step = asks.get(body.ask);
    if (!step) return reply(404, {error: "Ask again."});
    const ids = body.notes;
    if (!Array.isArray(ids) || !ids.length || new Set(ids).size !== ids.length
        || ids.some((id) => typeof id !== "string")) {
      return reply(400, {error: "Bad request."});
    }
    const read = step.ask.notes.map((note) => note.id);
    if (ids.some((id) => read.indexOf(id) < 0)) {
      return reply(400, {error: "That note is not one of the notes it read."});
    }
    if (ids.some((id) => outNow().indexOf(id) >= 0)) {
      return reply(409, {error: "This note changed. Ask again."});
    }
    const steps = recording.steps.filter((other) => other.question === step.question);
    const matters = involved(steps);
    const target = Array.from(new Set(outNow().concat(ids))).filter((id) => matters.has(id)).sort();
    const next = steps.find((other) => sameList(other.pulled, target));
    if (!next) return reply(409, {error: NOT_RECORDED});
    for (const id of ids) pulled.push(PREFIX + id);
    pulled.sort();
    return reply(200, {pulled: ids.map((id) => ({id: PREFIX + id, name: id}))});
  }

  function backReply(body) {
    const ids = body.notes;
    if (!Array.isArray(ids) || !ids.length || new Set(ids).size !== ids.length
        || ids.some((id) => typeof id !== "string")) {
      return reply(400, {error: "Bad request."});
    }
    if (ids.some((id) => pulled.indexOf(id) < 0)) {
      return reply(400, {error: "That note is not in the pulled out notes."});
    }
    for (const id of ids) pulled.splice(pulled.indexOf(id), 1);
    return reply(200, {notes: ids.map((id) => ({id: original(id), name: original(id)}))});
  }

  function handle(url, options) {
    const path = String(url).split("?")[0];
    const method = options && options.method ? options.method : "GET";
    let body = {};
    if (options && options.body) {
      try {
        body = JSON.parse(options.body);
      } catch (error) {
        body = {};
      }
      if (!body || typeof body !== "object") body = {};
    }
    return loaded.then((recording) => {
      if (path === "/api/state") return stateReply(recording);
      if (path === "/api/ask" && method === "POST") return askReply(recording, body);
      if (path === "/api/why" && method === "POST") {
        const step = asks.get(body.ask);
        if (!step) return reply(404, {error: "Ask again."});
        return whyReply(step);
      }
      if (path === "/api/pull" && method === "POST") return pullReply(recording, body);
      if (path === "/api/back" && method === "POST") return backReply(body);
      return realFetch(url, options);
    }, () => Promise.reject(new Error(NO_RECORDING)));
  }

  scope.fetch = handle;
})();
