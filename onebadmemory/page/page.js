function item(name, small) {
  const li = document.createElement("li");
  const label = document.createElement("span");
  label.className = "name";
  label.textContent = name;
  li.append(label);
  if (small) {
    const note = document.createElement("span");
    note.className = "small";
    note.textContent = small;
    li.append(" ", note);
  }
  return li;
}

function size(bytes) {
  if (bytes < 1024) return bytes === 1 ? "1 byte" : bytes + " bytes";
  return (bytes / 1024).toFixed(1) + " KB";
}

function fill(id, rows) {
  document.getElementById(id).replaceChildren(...rows);
}

async function show() {
  let state;
  try {
    const res = await fetch("/api/state");
    if (!res.ok) throw new Error(res.status);
    state = await res.json();
  } catch (e) {
    const error = document.getElementById("error");
    error.textContent = "The notes did not load. Reload the page.";
    error.hidden = false;
    return;
  }
  const count = state.notes.length;
  document.getElementById("count").textContent =
    count + (count === 1 ? " note in " : " notes in ") + state.folder;
  fill("notes", state.notes.map(n => item(n.name, size(n.size))));
  if (state.skipped.length) {
    document.getElementById("skipped-section").hidden = false;
    fill("skipped", state.skipped.map(s => item(s.name, s.why)));
  }
  if (state.pulled.length) {
    document.getElementById("pulled-section").hidden = false;
    fill("pulled", state.pulled.map(p => item(p.name)));
  }
}

show();
