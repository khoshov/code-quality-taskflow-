const STATUS_COLUMNS = ["todo", "in_progress", "review", "done", "blocked"];

const elements = {
  newTaskBtn: document.getElementById("new-task-btn"),
  dialog: document.getElementById("task-dialog"),
  dialogTitle: document.getElementById("dialog-title"),
  dialogCloseBtn: document.getElementById("dialog-close-btn"),
  cancelDialogBtn: document.getElementById("cancel-dialog-btn"),
  deleteTaskBtn: document.getElementById("delete-task-btn"),
  form: document.getElementById("task-form"),
  serverError: document.getElementById("form-server-error"),
  auditSection: document.getElementById("audit-section"),
  auditList: document.getElementById("audit-list"),
  toast: document.getElementById("toast-banner"),
  filterSearch: document.getElementById("filter-search"),
  filterPriority: document.getElementById("filter-priority"),
  filterCategory: document.getElementById("filter-category"),
  filterSort: document.getElementById("filter-sort"),
  fieldId: document.getElementById("field-id"),
  fieldTitle: document.getElementById("field-title"),
  fieldDescription: document.getElementById("field-description"),
  fieldStatus: document.getElementById("field-status"),
  fieldPriority: document.getElementById("field-priority"),
  fieldCategory: document.getElementById("field-category"),
  fieldAssignee: document.getElementById("field-assignee"),
  fieldDueDate: document.getElementById("field-due-date"),
  fieldHours: document.getElementById("field-hours"),
  kpiTotal: document.getElementById("kpi-total"),
  kpiCompletion: document.getElementById("kpi-completion"),
  kpiOverdue: document.getElementById("kpi-overdue"),
  kpiHighRisk: document.getElementById("kpi-high-risk"),
  kpiHealth: document.getElementById("kpi-health"),
};

let toastTimer = null;

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    elements.toast.hidden = true;
  }, 4500);
}

// Accessible live-region announcer + ARIA state sync for :user-invalid
const announcer = document.createElement("div");
announcer.setAttribute("aria-live", "polite");
announcer.classList.add("visually-hidden");
document.body.append(announcer);

function linkError(el, shown) {
  const errorId = el.dataset.error;
  if (!errorId) return;
  const ids = (el.getAttribute("aria-describedby") || "")
    .split(/\s+/)
    .filter((id) => id && id !== errorId);
  if (shown) ids.push(errorId);
  if (ids.length) el.setAttribute("aria-describedby", ids.join(" "));
  else el.removeAttribute("aria-describedby");
}

function syncFieldAria(el, announce = false) {
  if (!el.matches?.("input, select, textarea")) return;
  const supportsUserInvalid = CSS.supports("selector(:user-invalid)");
  const invalid = supportsUserInvalid
    ? el.matches(":user-invalid")
    : el.classList.contains("user-invalid-fallback");
  el.setAttribute("aria-invalid", invalid ? "true" : "false");
  linkError(el, invalid);
  if (invalid && announce && el.dataset.error) {
    const errEl = document.getElementById(el.dataset.error);
    if (errEl) announcer.textContent = errEl.textContent.trim();
  }
}

document.querySelectorAll("#task-form input, #task-form select, #task-form textarea").forEach((el) => {
  syncFieldAria(el);
});
elements.form.addEventListener("blur", (e) => syncFieldAria(e.target, true), true);
elements.form.addEventListener("input", (e) => {
  if (!CSS.supports("selector(:user-invalid)") && e.target.checkValidity) {
    e.target.classList.toggle("user-invalid-fallback", !e.target.validity.valid);
  }
  syncFieldAria(e.target);
});

// Fallback for light-dismiss where HTMLDialogElement.closedBy is unsupported
if (!("closedBy" in HTMLDialogElement.prototype)) {
  const outside = (e, dialog) => {
    const r = dialog.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  let pressedOutside = false;
  elements.dialog.addEventListener("pointerdown", (e) => {
    pressedOutside = outside(e, elements.dialog);
  });
  elements.dialog.addEventListener("pointerup", (e) => {
    if (pressedOutside && outside(e, elements.dialog)) elements.dialog.close();
  });
}

function buildTaskCard(task) {
  const card = document.createElement("article");
  card.className = "task-card";
  card.draggable = true;
  card.tabIndex = 0;
  card.dataset.taskId = String(task.id);

  const top = document.createElement("div");
  top.className = "task-card-top";

  const titleEl = document.createElement("h3");
  titleEl.className = "task-title";
  titleEl.textContent = task.title;

  const scoreEl = document.createElement("span");
  scoreEl.className = `score-pill ${task.urgency_score >= 75 ? "high-risk" : ""}`;
  scoreEl.textContent = `Score ${task.urgency_score}`;

  top.append(titleEl, scoreEl);

  const meta = document.createElement("div");
  meta.className = "task-meta";

  const priorityBadge = document.createElement("span");
  priorityBadge.className = `badge badge-${task.priority}`;
  priorityBadge.textContent = task.priority;

  const categoryBadge = document.createElement("span");
  categoryBadge.className = "badge";
  categoryBadge.textContent = task.category;

  meta.append(priorityBadge, categoryBadge);

  const footer = document.createElement("div");
  footer.className = "task-footer";

  const assigneeEl = document.createElement("span");
  assigneeEl.textContent = task.assignee ? `@${task.assignee}` : "Не назначен";

  const dueEl = document.createElement("span");
  dueEl.textContent = task.due_date || "Без срока";

  footer.append(assigneeEl, dueEl);
  card.append(top, meta, footer);

  card.addEventListener("dragstart", (e) => {
    e.dataTransfer.setData("text/plain", String(task.id));
  });
  card.addEventListener("click", () => openEditDialog(task.id));
  card.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openEditDialog(task.id);
    }
  });

  return card;
}

async function fetchAndRenderBoard() {
  const params = new URLSearchParams();
  if (elements.filterSearch.value.trim()) params.set("search", elements.filterSearch.value.trim());
  if (elements.filterPriority.value) params.set("priority", elements.filterPriority.value);
  if (elements.filterCategory.value) params.set("category", elements.filterCategory.value);
  if (elements.filterSort.value) params.set("sort_by", elements.filterSort.value);

  const [tasksResp, analyticsResp] = await Promise.all([
    fetch(`/tasks?${params.toString()}`),
    fetch("/tasks/analytics/summary"),
  ]);

  if (tasksResp.ok) {
    const tasks = await tasksResp.json();
    renderColumns(tasks);
  }
  if (analyticsResp.ok) {
    const summary = await analyticsResp.json();
    renderAnalytics(summary);
  }
}

function renderColumns(tasks) {
  const counts = Object.fromEntries(STATUS_COLUMNS.map((s) => [s, 0]));
  for (const status of STATUS_COLUMNS) {
    const dropzone = document.querySelector(`[data-dropzone="${status}"]`);
    dropzone.replaceChildren();
  }

  for (const task of tasks) {
    const dropzone = document.querySelector(`[data-dropzone="${task.status}"]`);
    if (!dropzone) continue;
    counts[task.status] = (counts[task.status] || 0) + 1;
    dropzone.appendChild(buildTaskCard(task));
  }

  for (const status of STATUS_COLUMNS) {
    const countEl = document.querySelector(`[data-count="${status}"]`);
    countEl.textContent = String(counts[status] || 0);
    if (!counts[status]) {
      const emptyEl = document.createElement("p");
      emptyEl.className = "empty-column";
      emptyEl.textContent = "Нет карточек";
      document.querySelector(`[data-dropzone="${status}"]`).appendChild(emptyEl);
    }
  }
}

function renderAnalytics(summary) {
  elements.kpiTotal.textContent = String(summary.total_tasks);
  elements.kpiCompletion.textContent = `${summary.completion_rate}%`;
  elements.kpiOverdue.textContent = String(summary.overdue_count);
  elements.kpiHighRisk.textContent = String(summary.high_risk_task_ids.length);
  elements.kpiHealth.textContent = summary.project_health;
  elements.kpiHealth.className = `health-badge health-${summary.project_health}`;
}

function resetDialogState() {
  elements.form.reset();
  elements.serverError.hidden = true;
  elements.serverError.textContent = "";
  elements.auditSection.hidden = true;
  elements.auditList.replaceChildren();
  elements.form.querySelectorAll("input, select, textarea").forEach((el) => {
    el.classList.remove("user-invalid-fallback");
    syncFieldAria(el);
  });
}

function openCreateDialog() {
  resetDialogState();
  elements.fieldId.value = "";
  elements.dialogTitle.textContent = "Новая карточка";
  elements.deleteTaskBtn.hidden = true;
  elements.dialog.showModal();
}

async function openEditDialog(taskId) {
  resetDialogState();
  const resp = await fetch(`/tasks/${taskId}`);
  if (!resp.ok) {
    showToast("Не удалось загрузить карточку");
    return;
  }
  const task = await resp.json();
  elements.fieldId.value = String(task.id);
  elements.fieldTitle.value = task.title;
  elements.fieldDescription.value = task.description || "";
  elements.fieldStatus.value = task.status;
  elements.fieldPriority.value = task.priority;
  elements.fieldCategory.value = task.category;
  elements.fieldAssignee.value = task.assignee || "";
  elements.fieldDueDate.value = task.due_date || "";
  elements.fieldHours.value = String(task.estimated_hours ?? 1);
  elements.dialogTitle.textContent = `Карточка #${task.id}`;
  elements.deleteTaskBtn.hidden = false;

  if (Array.isArray(task.audit_logs) && task.audit_logs.length > 0) {
    elements.auditSection.hidden = false;
    for (const entry of task.audit_logs) {
      const li = document.createElement("li");
      li.textContent = `[${entry.action}] ${entry.details}`;
      elements.auditList.appendChild(li);
    }
  }
  elements.dialog.showModal();
}

function setupDropzones() {
  document.querySelectorAll("[data-dropzone]").forEach((zone) => {
    zone.addEventListener("dragover", (e) => {
      e.preventDefault();
      zone.classList.add("drag-over");
    });
    zone.addEventListener("dragleave", () => zone.classList.remove("drag-over"));
    zone.addEventListener("drop", async (e) => {
      e.preventDefault();
      zone.classList.remove("drag-over");
      const taskId = e.dataTransfer.getData("text/plain");
      const nextStatus = zone.dataset.dropzone;
      if (!taskId || !nextStatus) return;

      const resp = await fetch(`/tasks/${taskId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      if (!resp.ok) {
        const err = await resp.json();
        showToast(err.detail || "Перемещение запрещено правилами доски");
      }
      await fetchAndRenderBoard();
    });
  });
}

elements.newTaskBtn.addEventListener("click", openCreateDialog);
elements.dialogCloseBtn.addEventListener("click", () => elements.dialog.close());
elements.cancelDialogBtn.addEventListener("click", () => elements.dialog.close());

elements.deleteTaskBtn.addEventListener("click", async () => {
  const taskId = elements.fieldId.value;
  if (!taskId) return;
  const resp = await fetch(`/tasks/${taskId}`, { method: "DELETE" });
  if (!resp.ok) {
    elements.serverError.textContent = "Ошибка при удалении карточки";
    elements.serverError.hidden = false;
    return;
  }
  elements.dialog.close();
  await fetchAndRenderBoard();
});

elements.form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!elements.form.checkValidity()) {
    elements.form.querySelectorAll("input, select, textarea").forEach((el) => {
      if (!CSS.supports("selector(:user-invalid)") && el.checkValidity && !el.validity.valid) {
        el.classList.add("user-invalid-fallback");
      }
      syncFieldAria(el);
    });
    const firstInvalid = elements.form.querySelector(":invalid");
    if (firstInvalid) firstInvalid.focus();
    return;
  }

  const payload = {
    title: elements.fieldTitle.value.trim(),
    description: elements.fieldDescription.value.trim(),
    status: elements.fieldStatus.value,
    priority: elements.fieldPriority.value,
    category: elements.fieldCategory.value,
    assignee: elements.fieldAssignee.value.trim(),
    due_date: elements.fieldDueDate.value,
    estimated_hours: Number(elements.fieldHours.value || 0),
  };

  const taskId = elements.fieldId.value;
  const url = taskId ? `/tasks/${taskId}` : "/tasks";
  const method = taskId ? "PUT" : "POST";

  const resp = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) {
    const err = await resp.json();
    elements.serverError.textContent = err.detail || "Ошибка сохранения задачи";
    elements.serverError.hidden = false;
    return;
  }

  elements.dialog.close();
  await fetchAndRenderBoard();
});

[
  elements.filterSearch,
  elements.filterPriority,
  elements.filterCategory,
  elements.filterSort,
].forEach((control) => {
  control.addEventListener("input", fetchAndRenderBoard);
  control.addEventListener("change", fetchAndRenderBoard);
});

setupDropzones();
fetchAndRenderBoard();
