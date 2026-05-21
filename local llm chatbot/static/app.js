console.log("✅ app.js est chargé");
// On appelle l'API sur le même serveur que la page (Option B)
const API_URL = "/chat";

const messagesEl = document.getElementById("messages");
const inputEl = document.getElementById("userInput");
const sendBtn = document.getElementById("sendBtn");


const fileInput = document.getElementById("fileInput");
const attachBtn = document.getElementById("attachBtn");
const attachmentsEl = document.getElementById("attachments")


const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");

const clearBtn = document.getElementById("clearBtn");
const newChatBtn = document.getElementById("newChatBtn");
const autoScrollToggle = document.getElementById("autoScrollToggle");
const compactToggle = document.getElementById("compactToggle");
if (!fileInput || !attachBtn || !attachmentsEl) {
  console.error("❌ fichier/attach/attachments introuvable", { fileInput, attachBtn, attachmentsEl });
}


// On stocke les fichiers ici (car fileInput.files est read-only)
let selectedFiles = [];


// --- UI: afficher les fichiers sélectionnés ---
function renderAttachments() 
{
  attachmentsEl.innerHTML = "";

  selectedFiles.forEach((file, idx) => {
    const chip = document.createElement("div");
    chip.className = "attachment-chip";

    const name = document.createElement("span");
    name.className = "attachment-name";
    name.textContent = `${file.name} (${Math.round(file.size / 1024)} KB)`;

    const removeBtn = document.createElement("button");
    removeBtn.className = "attachment-remove";
    removeBtn.type = "button";
    removeBtn.textContent = "✕";
    removeBtn.title = "Retirer";
    removeBtn.addEventListener("click", () => {
      selectedFiles.splice(idx, 1);
      renderAttachments();
    });

    chip.appendChild(name);
    chip.appendChild(removeBtn);
    attachmentsEl.appendChild(chip);
  });

}


function setStatus(state, text) 
  {
  // state: "ok" | "busy" | "error"
  statusText.textContent = text;
  if (state === "ok") {
    statusDot.style.background = "#22c55e";
    statusDot.style.boxShadow = "0 0 0 4px rgba(34,197,94,0.15)";
  } else if (state === "busy") {
    statusDot.style.background = "#f59e0b";
    statusDot.style.boxShadow = "0 0 0 4px rgba(245,158,11,0.15)";
  } else {
    statusDot.style.background = "#ef4444";
    statusDot.style.boxShadow = "0 0 0 4px rgba(239,68,68,0.15)";
  }
  }

function scrollToBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function addMessage(text, sender) {
  const msg = document.createElement("div");
  msg.className = `msg ${sender}`;

  // avatar côté bot pour le style copilot
  if (sender === "bot") {
    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = "AI";
    msg.appendChild(avatar);
  }

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;

  msg.appendChild(bubble);
  messagesEl.appendChild(msg);

  if (autoScrollToggle.checked) scrollToBottom();
  return msg;
}

async function sendMessage() {
  const message = inputEl.value.trim();
  if (!message && selectedFiles.length === 0) return;

  addMessage(message, "user");
  inputEl.value = "";
  inputEl.focus();

  sendBtn.disabled = true;
  setStatus("busy", "Réflexion…");

  const loaderMsg = addMessage("⏳ L'IA réfléchit…", "bot");

  try {
    let res;

if (selectedFiles.length > 0) {
  // --- Mode fichiers : multipart/form-data ---
  const form = new FormData();
  form.append("message", message);
  selectedFiles.forEach(f => form.append("files", f));

  res = await fetch(API_URL, {
    method: "POST",
    body: form
  });

  // reset après envoi
  selectedFiles = [];
  fileInput.value = "";
} else {
  // --- Mode normal : JSON (comme avant) ---
  res = await fetch(API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message })
  });
}
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const data = await res.json();
    const reply = data.reply ?? "Pas de réponse.";
    loaderMsg.querySelector(".bubble").textContent = reply;

    setStatus("ok", "Prêt");
  } catch (err) {
    loaderMsg.querySelector(".bubble").textContent =
      "❌ Erreur : backend indisponible ou modèle non chargé.";
    setStatus("error", "Erreur");
    console.error(err);
  } finally {
    sendBtn.disabled = false;
    inputEl.focus();
  }
}

/* UX: Enter envoie, Shift+Enter = nouvelle ligne */
inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

sendBtn.addEventListener("click", sendMessage);

clearBtn.addEventListener("click", () => {
  messagesEl.innerHTML = "";
  setStatus("ok", "Prêt");
});

newChatBtn.addEventListener("click", () => {
  messagesEl.innerHTML = "";
  addMessage("Salut 👋 Dis-moi ce que tu veux faire.", "bot");
  setStatus("ok", "Prêt");
});

compactToggle.addEventListener("change", () => {
  document.body.classList.toggle("compact", compactToggle.checked);
});

/* Message d'accueil */
addMessage("Salut 👋 Je suis prêt. Pose ta question !", "bot");
setStatus("ok", "Prêt");



// --- Ouvre le sélecteur de fichiers ---
attachBtn.addEventListener("click", () => fileInput.click());

// Quand l’utilisateur choisit des fichiers
fileInput.addEventListener("change", () => {
  const files = Array.from(fileInput.files || []);
  // On ajoute à la sélection (tu peux aussi remplacer au lieu d'ajouter)
  selectedFiles = selectedFiles.concat(files);

  // On reset fileInput pour pouvoir re-sélectionner le même fichier plus tard
  fileInput.value = "";
  renderAttachments();
});

// --- Drag & drop ---
document.addEventListener("dragover", (e) => {
  e.preventDefault();
  document.body.classList.add("drop-hint");
});
document.addEventListener("dragleave", () => {
  document.body.classList.remove("drop-hint");
});
document.addEventListener("drop", (e) => {
  e.preventDefault();
  document.body.classList.remove("drop-hint");

  const files = Array.from(e.dataTransfer.files || []);
  if (files.length) {
    selectedFiles = selectedFiles.concat(files);
    renderAttachments();
  }
});

