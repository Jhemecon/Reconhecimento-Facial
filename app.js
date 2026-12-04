const state = {
  students: [],
  attempts: [],
  stats: null,
  cameraStream: null,
  studentImageUrl: null,
  recognitionImageUrl: null,
  recognitionFile: null,
  faceUpdateCode: null,
  toastTimer: null
};

const pageNames = {
  inicio: "Visão geral",
  cadastro: "Alunos",
  reconhecimento: "Reconhecimento",
  historico: "Histórico",
  configuracoes: "Configurações"
};

const $ = (selector) => document.querySelector(selector);

function showToast(message) {
  const toast = $("#toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("visible");
  window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => toast.classList.remove("visible"), 3500);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

function reasonLabel(reason) {
  return {
    match: "Correspondência",
    no_match: "Similaridade abaixo do limiar",
    no_face: "Rosto não detectado",
    liveness_failure: "Falha de vivacidade (EAR)",
    insufficient_gallery: "Galeria Eigenfaces insuficiente"
  }[reason] || reason || "—";
}

function statusLabel(status) {
  return status === "authorized" ? "Autorizado" : "Bloqueado";
}

function formatTimestamp(value) {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat("pt-BR", {
    dateStyle: "short", timeStyle: "medium"
  }).format(parsed);
}

function formatScore(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${(Number(value) * 100).toFixed(1)}%`;
}

/* ------------------------------------------------------------------ */
/* Navigation                                                         */
/* ------------------------------------------------------------------ */
function navigate(page) {
  const selectedPage = pageNames[page] ? page : "inicio";
  $("#pageContent").innerHTML = window.AppViews[selectedPage]();
  document.querySelectorAll(".nav-link").forEach((link) => {
    const active = link.dataset.page === selectedPage;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  $("#pageTitle").textContent = pageNames[selectedPage];

  const sidebar = $("#sidebar");
  const menuToggle = $("#menuToggle");
  if (sidebar) sidebar.classList.remove("open");
  if (menuToggle) menuToggle.setAttribute("aria-expanded", "false");

  if (selectedPage !== "reconhecimento") {
    stopCamera();
    if (selectedPage !== "configuracoes") clearRecognitionImage();
  }
  if (selectedPage !== "cadastro") clearStudentImage();

  if (window.location.hash !== `#${selectedPage}`) {
    window.history.replaceState(null, "", `#${selectedPage}`);
  }

  if (selectedPage === "inicio") void loadDashboard();
  if (selectedPage === "cadastro") void loadStudents();
  if (selectedPage === "historico") void loadHistory();
  if (selectedPage === "configuracoes") void loadSettings();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function handleNavigation(event) {
  const link = event.target.closest("[data-page]");
  if (!link) return;
  event.preventDefault();
  navigate(link.dataset.page);
}

/* ------------------------------------------------------------------ */
/* Students                                                           */
/* ------------------------------------------------------------------ */
async function loadStudents() {
  try {
    const students = await API.get("/students");
    state.students = students;
    renderStudents();
  } catch (error) {
    // API already reports the failure through a toast.
  }
}

function renderStudents() {
  const list = $("#studentList");
  if (!list) return;

  const count = $("#studentListCount");
  if (count) count.textContent = state.students.length;
  const description = $("#studentListDescription");
  if (description) {
    description.textContent = state.students.length
      ? `${state.students.length} aluno${state.students.length === 1 ? "" : "s"} cadastrado${state.students.length === 1 ? "" : "s"}.`
      : "Nenhum aluno cadastrado.";
  }

  if (!state.students.length) {
    list.innerHTML = '<div class="empty-state compact-empty"><span aria-hidden="true">♙</span><p>Os alunos aparecerão aqui.</p></div>';
    return;
  }

  list.innerHTML = state.students.map((student) => {
    const status = student.biometric_status || "pending";
    const action = status === "registered" ? "Atualizar rosto" : "Cadastrar rosto";
    return `
      <div class="student-row">
        <span class="avatar" aria-hidden="true">${escapeHtml((student.name || "?").trim().charAt(0).toUpperCase())}</span>
        <span class="student-identity">
          <strong>${escapeHtml(student.name)}</strong>
          <small>Matrícula ${escapeHtml(student.code)}${student.class_id ? ` · ${escapeHtml(student.class_id)}` : ""}</small>
        </span>
        <span class="result-pill biometric-${escapeHtml(status)}">${escapeHtml(status)}</span>
        <button class="button button-secondary button-small" type="button" data-face-student="${escapeHtml(student.code)}">${action}</button>
      </div>`;
  }).join("");
}

function setImagePreview(file, preview, kind) {
  if (!file) return;
  if (!["image/jpeg", "image/png"].includes(file.type)) {
    showToast("Escolha uma imagem JPG ou PNG.");
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    showToast("A imagem deve ter no máximo 5 MB.");
    return;
  }

  if (kind === "student") {
    if (state.studentImageUrl) URL.revokeObjectURL(state.studentImageUrl);
    state.studentImageUrl = URL.createObjectURL(file);
    preview.hidden = false;
    preview.innerHTML = `<img src="${state.studentImageUrl}" alt="Pré-visualização da imagem selecionada"><span>${escapeHtml(file.name)}</span><button type="button" id="removeStudentImage">Remover</button>`;
    $("#removeStudentImage").addEventListener("click", () => {
      clearStudentImage();
    });
  } else {
    state.recognitionFile = file;
    if (state.recognitionImageUrl) URL.revokeObjectURL(state.recognitionImageUrl);
    state.recognitionImageUrl = URL.createObjectURL(file);
    stopCamera();
    const image = $("#recognitionImagePreview");
    if (image) {
      image.src = state.recognitionImageUrl;
      image.hidden = false;
    }
    const placeholder = $("#cameraPlaceholder");
    if (placeholder) placeholder.hidden = true;
    const overlay = $("#cameraOverlay");
    if (overlay) overlay.hidden = false;
  }
}

function clearStudentImage() {
  if (state.studentImageUrl) URL.revokeObjectURL(state.studentImageUrl);
  state.studentImageUrl = null;
  const input = $("#studentImage");
  if (input) input.value = "";
  const preview = $("#studentPreview");
  if (preview) {
    preview.hidden = true;
    preview.replaceChildren();
  }
}

function clearRecognitionImage() {
  if (state.recognitionImageUrl) URL.revokeObjectURL(state.recognitionImageUrl);
  state.recognitionImageUrl = null;
  state.recognitionFile = null;
  const input = $("#recognitionImage");
  if (input) input.value = "";
  const preview = $("#recognitionImagePreview");
  if (preview) {
    preview.removeAttribute("src");
    preview.hidden = true;
  }
  const placeholder = $("#cameraPlaceholder");
  if (placeholder) placeholder.hidden = false;
  const overlay = $("#cameraOverlay");
  if (overlay) overlay.hidden = true;
}

async function submitStudentForm(event) {
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);
  const name = String(formData.get("name") || "").trim();
  const code = String(formData.get("code") || "").trim();
  const classId = String(formData.get("class_id") || "").trim();
  const imageInput = $("#studentImage");
  const imageFile = imageInput && imageInput.files ? imageInput.files[0] : null;

  if (!name || !code) {
    showToast("Preencha o nome e a matrícula.");
    return;
  }

  try {
    await API.postJSON("/students", { code, name, class_id: classId });
    if (imageFile) {
      const faceData = new FormData();
      faceData.append("file", imageFile);
      try {
        await API.postForm(`/students/${encodeURIComponent(code)}/face`, faceData);
        showToast("Aluno e rosto cadastrados com sucesso.");
      } catch (error) {
        showToast("Aluno criado, mas o rosto não foi cadastrado.");
      }
    } else {
      showToast("Aluno cadastrado com sucesso.");
    }
    form.reset();
    clearStudentImage();
    await loadStudents();
  } catch (error) {
    // API already reports the failure through a toast.
  }
}

async function updateStudentFace(file) {
  if (!file || !state.faceUpdateCode) return;
  const code = state.faceUpdateCode;
  const faceData = new FormData();
  faceData.append("file", file);
  try {
    await API.postForm(`/students/${encodeURIComponent(code)}/face`, faceData);
    showToast("Rosto atualizado com sucesso.");
    await loadStudents();
  } catch (error) {
    // API already reports the failure through a toast.
  } finally {
    state.faceUpdateCode = null;
    const input = $("#faceUpdateInput");
    if (input) input.value = "";
  }
}

/* ------------------------------------------------------------------ */
/* Camera and recognition                                             */
/* ------------------------------------------------------------------ */
function stopCamera() {
  if (state.cameraStream) {
    state.cameraStream.getTracks().forEach((track) => track.stop());
    state.cameraStream = null;
  }
  const video = $("#cameraVideo");
  if (video) {
    video.srcObject = null;
    video.hidden = true;
  }
  const status = $("#cameraStatus");
  if (status) status.textContent = "Câmera desligada";
  const button = $("#cameraButton");
  if (button) button.innerHTML = '<span aria-hidden="true">◉</span> Ativar câmera';
  const overlay = $("#cameraOverlay");
  if (overlay) overlay.hidden = true;
  const image = $("#recognitionImagePreview");
  const placeholder = $("#cameraPlaceholder");
  if (placeholder) placeholder.hidden = Boolean(image && !image.hidden);
}

async function toggleCamera() {
  if (state.cameraStream) {
    stopCamera();
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showToast("Câmera indisponível. Use localhost/HTTPS ou selecione uma imagem.");
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    state.cameraStream = stream;
    const image = $("#recognitionImagePreview");
    if (image) image.hidden = true;
    const placeholder = $("#cameraPlaceholder");
    if (placeholder) placeholder.hidden = true;
    const video = $("#cameraVideo");
    video.srcObject = stream;
    video.hidden = false;
    const overlay = $("#cameraOverlay");
    if (overlay) overlay.hidden = false;
    const status = $("#cameraStatus");
    if (status) status.textContent = "Câmera ativa";
    const button = $("#cameraButton");
    if (button) button.innerHTML = '<span aria-hidden="true">■</span> Desativar câmera';
  } catch (error) {
    if (error.name === "NotAllowedError" || error.name === "PermissionDeniedError") {
      showToast("Permissão para a câmera negada. Você ainda pode selecionar uma imagem.");
    } else if (error.name === "NotFoundError" || error.name === "DevicesNotFoundError") {
      showToast("Nenhuma câmera encontrada. Você ainda pode selecionar uma imagem.");
    } else {
      showToast("Não foi possível iniciar a câmera. Tente selecionar uma imagem.");
    }
  }
}

function captureVideoFrame() {
  const video = $("#cameraVideo");
  if (!state.cameraStream || !video || !video.videoWidth) return Promise.resolve(null);
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
}

async function getRecognitionBlob() {
  if (state.cameraStream) {
    const snapshot = await captureVideoFrame();
    if (snapshot) return snapshot;
  }
  return state.recognitionFile;
}

function renderRecognitionResult(data) {
  const result = $("#recognitionResult");
  if (!result) return;
  const authorized = data.status === "authorized" || data.match === true;
  result.hidden = false;
  result.classList.toggle("result-fail", !authorized);

  const student = data.student;
  const title = authorized ? "ACESSO AUTORIZADO" : "ACESSO BLOQUEADO";
  const identity = student
    ? `${escapeHtml(student.name)} · matrícula ${escapeHtml(student.code)}`
    : "Pessoa não identificada";
  const lines = [
    `<strong>${title}</strong>`,
    `<p>${identity}</p>`,
    `<p>Motivo: ${escapeHtml(reasonLabel(data.reason))} · Similaridade: ${formatScore(data.similarity_score)}</p>`
  ];

  if (data.liveness) {
    lines.push(`<p>Vivacidade: EAR ${Number(data.liveness.ear).toFixed(3)} · MAR ${Number(data.liveness.mar).toFixed(3)}</p>`);
  }
  if (data.mode) lines.push(`<p>Modo: ${escapeHtml(data.mode)}${data.attendance_marked ? " · presença registrada" : ""}</p>`);
  if (data.math) {
    lines.push(`<details><summary>Detalhes matemáticos</summary><pre>${escapeHtml(JSON.stringify(data.math, null, 2))}</pre></details>`);
  }

  result.innerHTML = lines.join("");
}

async function recognize() {
  const blob = await getRecognitionBlob();
  if (!blob) {
    showToast("Selecione uma imagem ou ative a câmera antes de reconhecer.");
    return;
  }

  const formData = new FormData();
  formData.append("file", blob, "capture.jpg");
  try {
    const data = await API.postForm("/recognize", formData);
    renderRecognitionResult(data);
    showToast(data.status === "authorized" ? "Reconhecimento autorizado." : `Reconhecimento bloqueado: ${reasonLabel(data.reason)}.`);
    if ($("#studentCount")) await loadDashboard();
    if ($("#historyTable")) await loadHistory();
  } catch (error) {
    // API already reports the failure through a toast.
  }
}

async function captureAndRecognize() {
  if (!state.cameraStream) {
    showToast("Ative a câmera para capturar uma foto.");
    return;
  }
  await recognize();
}

/* ------------------------------------------------------------------ */
/* History                                                            */
/* ------------------------------------------------------------------ */
async function loadHistory() {
  try {
    const data = await API.get("/access-attempts?limit=200");
    state.attempts = data.items || [];
    renderHistory();
  } catch (error) {
    // API already reports the failure through a toast.
  }
}

function renderHistory() {
  const table = $("#historyTable");
  const emptyState = $("#historyEmpty");
  if (!table || !emptyState) return;

  const search = $("#historySearch");
  const query = (search ? search.value : "").trim().toLocaleLowerCase("pt-BR");
  const matches = state.attempts.filter((attempt) => {
    const haystack = `${attempt.student_name || ""} ${attempt.student_code || ""}`.toLocaleLowerCase("pt-BR");
    return haystack.includes(query);
  });

  table.innerHTML = matches.map((attempt) => {
    const authorized = attempt.status === "authorized";
    return `
      <tr>
        <td>${escapeHtml(formatTimestamp(attempt.timestamp))}</td>
        <td><strong>${escapeHtml(attempt.student_name || "Desconhecido")}</strong><small>${escapeHtml(attempt.student_code || "—")}</small></td>
        <td><span class="result-pill ${authorized ? "" : "fail"}">${escapeHtml(statusLabel(attempt.status))}</span></td>
        <td>${escapeHtml(reasonLabel(attempt.reason))}</td>
        <td>${escapeHtml(formatScore(attempt.similarity_score))}</td>
        <td>${authorized ? "Presença registrada" : "Sem registro"}</td>
      </tr>`;
  }).join("");

  emptyState.classList.toggle("visible", matches.length === 0);
  const description = $("#historyDescription");
  if (description) {
    description.textContent = matches.length
      ? `${matches.length} registro${matches.length === 1 ? "" : "s"} encontrado${matches.length === 1 ? "" : "s"}.`
      : "Nenhum registro encontrado.";
  }
}

/* ------------------------------------------------------------------ */
/* Dashboard                                                          */
/* ------------------------------------------------------------------ */
async function loadDashboard() {
  try {
    const stats = await API.get("/stats");
    state.stats = stats;
    const studentCount = $("#studentCount");
    if (studentCount) studentCount.textContent = stats.total_students;
    const authorizedCount = $("#authorizedCount");
    if (authorizedCount) authorizedCount.textContent = stats.authorized_today;
    const blockedCount = $("#blockedCount");
    if (blockedCount) blockedCount.textContent = stats.blocked_today;
    const average = $("#avgSimilarity");
    if (average) average.textContent = formatScore(stats.average_similarity_today);
  } catch (error) {
    // API already reports the failure through a toast.
  }
}

/* ------------------------------------------------------------------ */
/* Settings                                                           */
/* ------------------------------------------------------------------ */
async function loadSettings() {
  try {
    const settings = await API.get("/settings");
    const slider = $("#thresholdSlider");
    if (slider) slider.value = settings.similarity_threshold;
    const thresholdValue = $("#thresholdValue");
    if (thresholdValue) thresholdValue.textContent = Number(settings.similarity_threshold).toFixed(2);
    const mode = $("#recognitionMode");
    if (mode) mode.value = settings.recognition_mode;
    const components = $("#componentsInput");
    if (components) components.value = settings.eigenfaces_components;
    const math = $("#showMathDetails");
    if (math) math.checked = Boolean(settings.show_math_details);
  } catch (error) {
    // API already reports the failure through a toast.
  }
}

async function saveSettings() {
  const slider = $("#thresholdSlider");
  const mode = $("#recognitionMode");
  const components = $("#componentsInput");
  const math = $("#showMathDetails");
  const payload = {
    similarity_threshold: Number(slider ? slider.value : 0.6),
    recognition_mode: mode ? mode.value : "sface",
    eigenfaces_components: Number(components ? components.value : 20),
    show_math_details: Boolean(math && math.checked)
  };

  try {
    const settings = await API.putJSON("/settings", payload);
    const status = $("#settingsStatus");
    if (status) status.textContent = "Configurações salvas.";
    const thresholdValue = $("#thresholdValue");
    if (thresholdValue) thresholdValue.textContent = Number(settings.similarity_threshold).toFixed(2);
    showToast("Configurações salvas.");
  } catch (error) {
    const status = $("#settingsStatus");
    if (status) status.textContent = "Não foi possível salvar as configurações.";
  }
}

/* ------------------------------------------------------------------ */
/* Events                                                             */
/* ------------------------------------------------------------------ */
document.addEventListener("click", handleNavigation);
document.addEventListener("click", (event) => {
  const menuToggle = event.target.closest("#menuToggle");
  if (!menuToggle) return;
  const sidebar = $("#sidebar");
  if (!sidebar) return;
  const open = sidebar.classList.toggle("open");
  menuToggle.setAttribute("aria-expanded", String(open));
});
document.addEventListener("click", (event) => {
  if (event.target.closest("#cameraButton")) toggleCamera();
  if (event.target.closest("#recognizeButton")) recognize();
  if (event.target.closest("#captureButton")) captureAndRecognize();
  if (event.target.closest("#saveSettings")) saveSettings();

  const faceButton = event.target.closest("[data-face-student]");
  if (faceButton) {
    state.faceUpdateCode = faceButton.dataset.faceStudent;
    const input = $("#faceUpdateInput");
    if (input) input.click();
  }
});
document.addEventListener("change", (event) => {
  if (event.target.matches("#studentImage")) {
    setImagePreview(event.target.files[0], $("#studentPreview"), "student");
  }
  if (event.target.matches("#recognitionImage")) {
    setImagePreview(event.target.files[0], $("#recognitionImagePreview"), "recognition");
  }
  if (event.target.matches("#faceUpdateInput")) {
    updateStudentFace(event.target.files[0]);
  }
});
document.addEventListener("input", (event) => {
  if (event.target.matches("#historySearch")) renderHistory();
  if (event.target.matches("#thresholdSlider")) {
    const thresholdValue = $("#thresholdValue");
    if (thresholdValue) thresholdValue.textContent = Number(event.target.value).toFixed(2);
  }
});
document.addEventListener("submit", (event) => {
  if (!event.target.matches("#studentForm")) return;
  submitStudentForm(event);
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  const sidebar = $("#sidebar");
  const menuToggle = $("#menuToggle");
  if (sidebar && sidebar.classList.contains("open")) {
    sidebar.classList.remove("open");
    if (menuToggle) menuToggle.setAttribute("aria-expanded", "false");
  }
});
document.addEventListener("click", (event) => {
  if (!event.target.closest("#sidebar") && !event.target.closest("#menuToggle")) {
    const sidebar = $("#sidebar");
    if (sidebar && sidebar.classList.contains("open")) {
      sidebar.classList.remove("open");
      const menuToggle = $("#menuToggle");
      if (menuToggle) menuToggle.setAttribute("aria-expanded", "false");
    }
  }
});

window.addEventListener("hashchange", () => navigate(window.location.hash.slice(1)));
window.addEventListener("beforeunload", () => {
  stopCamera();
  if (state.studentImageUrl) URL.revokeObjectURL(state.studentImageUrl);
  if (state.recognitionImageUrl) URL.revokeObjectURL(state.recognitionImageUrl);
});

navigate(window.location.hash.slice(1) || "inicio");
