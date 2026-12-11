/* EduCore Frontend Application — ES6 Vanilla JS, zero external dependencies */

(() => {
  "use strict";

  const TOKEN_STORAGE_KEY = "educore_access_token";
  const PAGE_SIZE = 8;

  const state = {
    token: localStorage.getItem(TOKEN_STORAGE_KEY) || null,
    user: null,
    loginRole: "admin",
    allCoursesCache: [],
    adminCourses: {
      page: 1,
      search: "",
      sortBy: "course_id",
      sortOrder: "asc",
    },
    adminStudents: {
      page: 1,
      search: "",
      courseId: "",
      sortBy: "student_id",
      sortOrder: "asc",
    },
    studentCatalog: {
      page: 1,
      search: "",
      sortBy: "course_id",
      sortOrder: "asc",
    },
    healthTimerId: null,
  };

  /* ------------------------------------------------------------------
   * Safe DOM Helpers (prevents XSS by avoiding raw innerHTML insertion)
   * ------------------------------------------------------------------ */
  function $(id) {
    return document.getElementById(id);
  }

  function clearNode(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function el(tag, options = {}, children = []) {
    const node = document.createElement(tag);
    if (options.className) node.className = options.className;
    if (options.text !== undefined && options.text !== null) {
      node.textContent = String(options.text);
    }
    if (options.attrs) {
      Object.entries(options.attrs).forEach(([k, v]) => {
        if (v !== undefined && v !== null) {
          node.setAttribute(k, String(v));
        }
      });
    }
    if (options.onClick) {
      node.addEventListener("click", options.onClick);
    }
    const list = Array.isArray(children) ? children : [children];
    list.forEach((child) => {
      if (child instanceof Node) {
        node.appendChild(child);
      }
    });
    return node;
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const parsed = new Date(isoStr);
    if (Number.isNaN(parsed.getTime())) return String(isoStr);
    return parsed.toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }

  function debounce(fn, delayMs = 280) {
    let timer = null;
    return (...args) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => fn(...args), delayMs);
    };
  }

  /* ------------------------------------------------------------------
   * Toast Notification System
   * ------------------------------------------------------------------ */
  function showToast(title, message, type = "info", durationMs = 4500) {
    const container = $("toast-container");
    const toast = el("div", { className: `toast toast-${type}`, attrs: { role: "status" } });

    const body = el("div", {}, [
      el("div", { className: "toast-title", text: title }),
      message ? el("div", { className: "toast-message", text: message }) : null,
    ].filter(Boolean));

    const closeBtn = el("button", {
      className: "toast-close",
      text: "\u00d7",
      attrs: { type: "button", "aria-label": "Dismiss notification" },
      onClick: () => toast.remove(),
    });

    toast.appendChild(body);
    toast.appendChild(closeBtn);
    container.appendChild(toast);

    if (durationMs > 0) {
      window.setTimeout(() => {
        if (toast.parentNode) toast.remove();
      }, durationMs);
    }
  }

  /* ------------------------------------------------------------------
   * HTTP API Client
   * ------------------------------------------------------------------ */
  function extractErrorMessage(payload, fallbackStatus) {
    if (!payload || typeof payload !== "object") {
      return `Request failed with status ${fallbackStatus}.`;
    }
    const err = payload.error || payload;
    let message = err.message || payload.detail || `Request failed (${fallbackStatus}).`;
    if (Array.isArray(err.details) && err.details.length > 0) {
      const detailParts = err.details.map((item) => {
        const field = item.field ? String(item.field).replace(/^body\./, "") : "field";
        return `${field}: ${item.message}`;
      });
      message = `${message} (${detailParts.join("; ")})`;
    }
    return String(message);
  }

  async function apiRequest(path, options = {}) {
    const { method = "GET", body = null, auth = true } = options;
    const headers = {};
    if (body !== null) {
      headers["Content-Type"] = "application/json";
    }
    if (auth && state.token) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }

    const response = await fetch(path, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });

    if (response.status === 204) {
      return null;
    }

    let payload = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      payload = await response.json();
    } else {
      const text = await response.text();
      payload = text ? { message: text } : null;
    }

    if (!response.ok) {
      if (response.status === 401 && auth && state.token) {
        clearSession(false);
        showToast("Session Expired", "Please sign in again to continue.", "error");
      }
      const error = new Error(extractErrorMessage(payload, response.status));
      error.status = response.status;
      error.payload = payload;
      throw error;
    }

    return payload;
  }

  /* ------------------------------------------------------------------
   * Database Health Polling
   * ------------------------------------------------------------------ */
  async function checkHealth() {
    const badge = $("health-badge");
    const label = $("health-label");
    try {
      const data = await apiRequest("/health", { auth: false });
      const connected = data && data.database === "connected";
      badge.className = `health-pill ${connected ? "health-ok" : "health-error"}`;
      label.textContent = connected ? "DB: Connected" : "DB: Degraded";
    } catch {
      badge.className = "health-pill health-error";
      label.textContent = "DB: Offline";
    }
  }

  /* ------------------------------------------------------------------
   * Accessible Modal System
   * ------------------------------------------------------------------ */
  function openModal(title, contentNode) {
    $("modal-title").textContent = title;
    const body = $("modal-body");
    clearNode(body);
    body.appendChild(contentNode);
    $("modal-backdrop").classList.remove("hidden");

    const focusable = body.querySelector("input, select, textarea, button");
    if (focusable) {
      focusable.focus();
    }
  }

  function closeModal() {
    $("modal-backdrop").classList.add("hidden");
    clearNode($("modal-body"));
  }

  function createFormField({ id, label, type = "text", value = "", required = false, placeholder = "", attrs = {} }) {
    const group = el("div", { className: "form-group" });
    const labelNode = el("label", {
      text: required ? `${label} *` : label,
      attrs: { for: id },
    });

    let inputNode;
    if (type === "textarea") {
      inputNode = el("textarea", {
        attrs: { id, name: id, placeholder, ...attrs },
      });
      inputNode.value = value ?? "";
    } else if (type === "select") {
      inputNode = el("select", { attrs: { id, name: id, ...attrs } });
    } else {
      inputNode = el("input", {
        attrs: { id, name: id, type, placeholder, ...attrs },
      });
      inputNode.value = value ?? "";
    }
    if (required) {
      inputNode.required = true;
    }

    group.appendChild(labelNode);
    group.appendChild(inputNode);
    return { group, input: inputNode };
  }

  /* ------------------------------------------------------------------
   * Session & Navigation State
   * ------------------------------------------------------------------ */
  function saveToken(token) {
    state.token = token;
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  }

  function clearSession(showNotice = true) {
    state.token = null;
    state.user = null;
    state.allCoursesCache = [];
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    renderAppView();
    if (showNotice) {
      showToast("Signed Out", "Your EduCore session has ended.", "info");
    }
  }

  function updateHeaderUser() {
    const controls = $("user-session-controls");
    const usernameEl = $("header-username");
    const roleEl = $("header-role-pill");

    if (!state.user) {
      controls.classList.add("hidden");
      usernameEl.textContent = "";
      roleEl.textContent = "";
      return;
    }

    controls.classList.remove("hidden");
    usernameEl.textContent = state.user.username;
    roleEl.textContent = state.user.role;
    roleEl.className = `role-pill ${state.user.role === "admin" ? "role-admin" : "role-student"}`;
  }

  function renderAppView() {
    updateHeaderUser();

    const authView = $("auth-view");
    const adminView = $("admin-view");
    const studentView = $("student-view");

    authView.classList.add("hidden");
    adminView.classList.add("hidden");
    studentView.classList.add("hidden");

    if (!state.user) {
      authView.classList.remove("hidden");
      return;
    }

    if (state.user.role === "admin") {
      adminView.classList.remove("hidden");
      loadAdminWorkspace();
    } else {
      studentView.classList.remove("hidden");
      loadStudentPortal();
    }
  }

  /* ------------------------------------------------------------------
   * Authentication Flows
   * ------------------------------------------------------------------ */
  function switchAuthTab(mode) {
    const isLogin = mode === "signin";
    $("tab-signin").classList.toggle("active", isLogin);
    $("tab-register").classList.toggle("active", !isLogin);
    $("tab-signin").setAttribute("aria-selected", String(isLogin));
    $("tab-register").setAttribute("aria-selected", String(!isLogin));

    $("login-form").classList.toggle("hidden", !isLogin);
    $("register-form").classList.toggle("hidden", isLogin);
  }

  function switchLoginRole(role) {
    state.loginRole = role === "student" ? "student" : "admin";
    const isAdmin = state.loginRole === "admin";

    $("role-btn-admin").classList.toggle("active", isAdmin);
    $("role-btn-student").classList.toggle("active", !isAdmin);
    $("role-btn-admin").setAttribute("aria-pressed", String(isAdmin));
    $("role-btn-student").setAttribute("aria-pressed", String(!isAdmin));

    const identifierInput = $("login-identifier");
    const hintBox = $("login-role-hint");
    if (isAdmin) {
      identifierInput.placeholder = "e.g. admin or admin@educore.example.com";
      hintBox.textContent =
        "Administrator access: manage courses, register students, reassign courses, and view enrollment statistics.";
    } else {
      identifierInput.placeholder = "e.g. aarav.sharma or priya.nair@educore.example.com";
      hintBox.textContent =
        "Student portal access: view your personal profile, assigned course details, and course catalog.";
    }
  }

  async function handleLoginSubmit(event) {
    event.preventDefault();
    const identifier = $("login-identifier").value.trim();
    const password = $("login-password").value;
    if (!identifier || !password) {
      showToast("Missing Credentials", "Enter both username/email and password.", "error");
      return;
    }

    const submitBtn = $("login-submit-btn");
    submitBtn.disabled = true;
    submitBtn.textContent = "Signing in...";
    try {
      const result = await apiRequest("/api/v1/auth/login", {
        method: "POST",
        auth: false,
        body: { username: identifier, password },
      });
      if (result.user.role !== state.loginRole) {
        const expectedLabel = result.user.role === "admin" ? "Admin Login" : "Student Login";
        showToast(
          "Wrong Login Portal Selected",
          `This account has role '${result.user.role}'. Switch to '${expectedLabel}' above to sign in.`,
          "error",
          6000
        );
        return;
      }
      saveToken(result.access_token);
      state.user = result.user;
      $("login-form").reset();
      showToast("Welcome Back", `Signed in as ${result.user.username} (${result.user.role}).`, "success");
      renderAppView();
    } catch (err) {
      showToast("Sign In Failed", err.message, "error");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Sign In to EduCore";
    }
  }

  async function handleRegisterSubmit(event) {
    event.preventDefault();
    const courseIdNum = Number($("reg-course-id").value);
    if (!Number.isInteger(courseIdNum) || courseIdNum < 1) {
      showToast("Invalid Course ID", "Please provide a positive integer Course ID.", "error");
      return;
    }

    const payload = {
      username: $("reg-username").value.trim(),
      email: $("reg-email").value.trim(),
      password: $("reg-password").value,
      full_name: $("reg-full-name").value.trim(),
      phone: $("reg-phone").value.trim(),
      course_id: courseIdNum,
      date_of_birth: $("reg-dob").value || null,
      address: $("reg-address").value.trim() || null,
    };

    const submitBtn = $("register-submit-btn");
    submitBtn.disabled = true;
    submitBtn.textContent = "Creating Account...";
    try {
      const created = await apiRequest("/api/v1/auth/register", {
        method: "POST",
        auth: false,
        body: payload,
      });
      showToast("Account Created", `Registered ${created.username}. You can now sign in.`, "success");
      $("register-form").reset();
      $("reg-course-id").value = "1";
      $("login-identifier").value = created.username;
      switchLoginRole("student");
      switchAuthTab("signin");
    } catch (err) {
      showToast("Registration Failed", err.message, "error");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Create Student Account";
    }
  }

  /* ------------------------------------------------------------------
   * Admin Workspace
   * ------------------------------------------------------------------ */
  async function loadAdminWorkspace() {
    await Promise.all([
      loadAllCoursesForDropdowns(),
      loadEnrollmentStats(),
      loadAdminCourses(),
      loadAdminStudents(),
    ]);
  }

  async function loadAllCoursesForDropdowns() {
    try {
      const data = await apiRequest("/api/v1/courses?page=1&size=100&sort_by=course_name&sort_order=asc");
      state.allCoursesCache = data.items || [];
      populateStudentCourseFilter();
    } catch (err) {
      showToast("Courses Sync Failed", err.message, "error");
    }
  }

  function populateStudentCourseFilter() {
    const select = $("students-course-filter");
    const previous = select.value;
    clearNode(select);
    select.appendChild(el("option", { text: "All Courses", attrs: { value: "" } }));
    state.allCoursesCache.forEach((course) => {
      select.appendChild(
        el("option", {
          text: `${course.course_code} — ${course.course_name}`,
          attrs: { value: course.course_id },
        })
      );
    });
    if (previous && state.allCoursesCache.some((c) => String(c.course_id) === String(previous))) {
      select.value = previous;
    } else {
      select.value = "";
      state.adminStudents.courseId = "";
    }
  }

  async function loadEnrollmentStats() {
    try {
      const stats = await apiRequest("/api/v1/courses/stats/enrollment");
      const totalCourses = stats.total_courses || 0;
      const totalStudents = stats.total_students || 0;
      const avg = totalCourses > 0 ? (totalStudents / totalCourses).toFixed(1) : "0.0";

      $("stat-total-courses").textContent = String(totalCourses);
      $("stat-total-students").textContent = String(totalStudents);
      $("stat-avg-enrollment").textContent = avg;
      $("chart-total-badge").textContent = `${totalCourses} ${totalCourses === 1 ? "course" : "courses"}`;

      renderEnrollmentChart(stats.courses || [], totalStudents);
    } catch (err) {
      showToast("Analytics Error", err.message, "error");
    }
  }

  function renderEnrollmentChart(courses, totalStudents) {
    const container = $("enrollment-chart");
    clearNode(container);

    if (!courses.length) {
      container.appendChild(
        el("div", { className: "empty-state", text: "No courses created yet. Create a course to view enrollment distribution." })
      );
      return;
    }

    const maxCount = Math.max(1, ...courses.map((c) => c.enrolled_students_count || 0));

    courses.forEach((course) => {
      const count = course.enrolled_students_count || 0;
      const widthPct = Math.round((count / maxCount) * 100);
      const sharePct = totalStudents > 0 ? Math.round((count / totalStudents) * 100) : 0;

      const labelCol = el("div", { className: "chart-label" }, [
        el("span", { className: "chart-code", text: course.course_code }),
        el("span", { className: "chart-name", text: course.course_name, attrs: { title: course.course_name } }),
      ]);

      const fill = el("div", { className: "chart-fill" });
      fill.style.width = `${count === 0 ? 0 : Math.max(4, widthPct)}%`;

      const trackCol = el("div", { className: "chart-track" }, [fill]);
      const valueCol = el("div", {
        className: "chart-value",
        text: `${count} (${sharePct}%)`,
      });

      container.appendChild(el("div", { className: "chart-row" }, [labelCol, trackCol, valueCol]));
    });
  }

  /* Admin Courses Table */
  async function loadAdminCourses() {
    const { page, search, sortBy, sortOrder } = state.adminCourses;
    const params = new URLSearchParams({
      page: String(page),
      size: String(PAGE_SIZE),
      sort_by: sortBy,
      sort_order: sortOrder,
    });
    if (search.trim()) params.set("search", search.trim());

    try {
      const data = await apiRequest(`/api/v1/courses?${params.toString()}`);
      renderCoursesTable(data.items || [], data.pagination);
    } catch (err) {
      showToast("Failed to Load Courses", err.message, "error");
    }
  }

  function renderCoursesTable(items, pagination) {
    const tbody = $("courses-tbody");
    clearNode(tbody);

    if (!items.length) {
      const emptyCell = el("td", {
        className: "empty-state",
        text: "No courses match the current filter.",
        attrs: { colspan: "6" },
      });
      tbody.appendChild(el("tr", {}, [emptyCell]));
    } else {
      items.forEach((course) => {
        const descPreview = course.description
          ? course.description.slice(0, 72) + (course.description.length > 72 ? "..." : "")
          : "No description";

        const tr = el("tr", {}, [
          el("td", { text: `#${course.course_id}` }),
          el("td", {}, [el("span", { className: "code-badge", text: course.course_code })]),
          el("td", {}, [
            el("div", { className: "cell-primary", text: course.course_name }),
            el("div", { className: "cell-secondary", text: descPreview }),
          ]),
          el("td", { text: `${course.course_duration} ${course.duration_unit}` }),
          el("td", {}, [
            el("span", {
              className: `badge ${course.enrolled_students_count > 0 ? "badge-success" : "badge-neutral"}`,
              text: `${course.enrolled_students_count} enrolled`,
            }),
          ]),
          el("td", { className: "text-right" }, [
            el("div", { className: "action-group" }, [
              el("button", {
                className: "btn btn-secondary btn-sm",
                text: "Students",
                attrs: { type: "button" },
                onClick: () => openCourseStudentsModal(course),
              }),
              el("button", {
                className: "btn btn-secondary btn-sm",
                text: "Edit",
                attrs: { type: "button" },
                onClick: () => openCourseFormModal(course),
              }),
              el("button", {
                className: "btn btn-danger-outline btn-sm",
                text: "Delete",
                attrs: { type: "button" },
                onClick: () => openDeleteCourseModal(course),
              }),
            ]),
          ]),
        ]);
        tbody.appendChild(tr);
      });
    }

    updatePaginationUI(
      "courses",
      pagination,
      (nextPage) => {
        state.adminCourses.page = nextPage;
        loadAdminCourses();
      }
    );
  }

  /* Admin Students Table */
  async function loadAdminStudents() {
    const { page, search, courseId, sortBy, sortOrder } = state.adminStudents;
    const params = new URLSearchParams({
      page: String(page),
      size: String(PAGE_SIZE),
      sort_by: sortBy,
      sort_order: sortOrder,
    });
    if (search.trim()) params.set("search", search.trim());
    if (courseId) params.set("course_id", String(courseId));

    try {
      const data = await apiRequest(`/api/v1/students?${params.toString()}`);
      renderStudentsTable(data.items || [], data.pagination);
    } catch (err) {
      showToast("Failed to Load Students", err.message, "error");
    }
  }

  function renderStudentsTable(items, pagination) {
    const tbody = $("students-tbody");
    clearNode(tbody);

    if (!items.length) {
      const emptyCell = el("td", {
        className: "empty-state",
        text: "No students match the current search or course filter.",
        attrs: { colspan: "6" },
      });
      tbody.appendChild(el("tr", {}, [emptyCell]));
    } else {
      items.forEach((student) => {
        const dobText = student.date_of_birth ? `DOB: ${student.date_of_birth}` : "DOB: —";
        const addrText = student.address ? student.address : "No address";

        const tr = el("tr", {}, [
          el("td", { text: `#${student.student_id}` }),
          el("td", {}, [
            el("div", { className: "cell-primary", text: student.full_name }),
            el("div", { className: "cell-secondary", text: student.email }),
          ]),
          el("td", { text: student.phone }),
          el("td", {}, [
            el("span", { className: "code-badge", text: student.course.course_code }),
            el("div", { className: "cell-secondary", text: student.course.course_name }),
          ]),
          el("td", {}, [
            el("div", { className: "cell-secondary", text: dobText }),
            el("div", { className: "cell-secondary", text: addrText }),
          ]),
          el("td", { className: "text-right" }, [
            el("div", { className: "action-group" }, [
              el("button", {
                className: "btn btn-secondary btn-sm",
                text: "Edit",
                attrs: { type: "button" },
                onClick: () => openEditStudentModal(student),
              }),
              el("button", {
                className: "btn btn-secondary btn-sm",
                text: "Reassign",
                attrs: { type: "button" },
                onClick: () => openReassignCourseModal(student),
              }),
              el("button", {
                className: "btn btn-danger-outline btn-sm",
                text: "Delete",
                attrs: { type: "button" },
                onClick: () => openDeleteStudentModal(student),
              }),
            ]),
          ]),
        ]);
        tbody.appendChild(tr);
      });
    }

    updatePaginationUI(
      "students",
      pagination,
      (nextPage) => {
        state.adminStudents.page = nextPage;
        loadAdminStudents();
      }
    );
  }

  function updatePaginationUI(prefix, pagination, onNavigate) {
    const info = $(`${prefix}-pagination-info`);
    const prevBtn = $(`${prefix}-prev-btn`);
    const nextBtn = $(`${prefix}-next-btn`);

    const totalItems = pagination ? pagination.total_items : 0;
    const totalPages = pagination ? Math.max(1, pagination.total_pages) : 1;
    const currentPage = pagination ? pagination.page : 1;

    info.textContent = `Page ${currentPage} of ${totalPages} (${totalItems} total)`;
    prevBtn.disabled = !pagination || !pagination.has_prev;
    nextBtn.disabled = !pagination || !pagination.has_next;

    prevBtn.onclick = () => onNavigate(Math.max(1, currentPage - 1));
    nextBtn.onclick = () => onNavigate(currentPage + 1);
  }

  /* ------------------------------------------------------------------
   * Admin Modals: Courses
   * ------------------------------------------------------------------ */
  function openCourseFormModal(course = null) {
    const isEdit = Boolean(course);
    const form = el("form", { className: "modal-form", attrs: { novalidate: "true" } });

    const nameField = createFormField({
      id: "modal-course-name",
      label: "Course Name",
      value: course ? course.course_name : "",
      required: true,
      placeholder: "e.g. Backend Engineering with FastAPI",
    });

    const codeField = createFormField({
      id: "modal-course-code",
      label: "Course Code",
      value: course ? course.course_code : "",
      required: true,
      placeholder: "e.g. CS-BE-101",
    });

    const durationField = createFormField({
      id: "modal-course-duration",
      label: "Duration",
      type: "number",
      value: course ? String(course.course_duration) : "6",
      required: true,
      attrs: { min: "1", max: "120", step: "1" },
    });

    const unitField = createFormField({
      id: "modal-course-unit",
      label: "Duration Unit",
      type: "select",
      required: true,
    });
    ["months", "weeks"].forEach((unit) => {
      unitField.input.appendChild(el("option", { text: unit, attrs: { value: unit } }));
    });
    unitField.input.value = course ? course.duration_unit : "months";

    const descField = createFormField({
      id: "modal-course-desc",
      label: "Description",
      type: "textarea",
      value: course && course.description ? course.description : "",
      placeholder: "Optional course syllabus or overview",
    });

    const gridRow = el("div", { className: "form-grid-2" }, [durationField.group, unitField.group]);
    const submitBtn = el("button", {
      className: "btn btn-primary",
      text: isEdit ? "Save Course Changes" : "Create Course",
      attrs: { type: "submit" },
    });
    const cancelBtn = el("button", {
      className: "btn btn-secondary",
      text: "Cancel",
      attrs: { type: "button" },
      onClick: closeModal,
    });

    form.appendChild(nameField.group);
    form.appendChild(codeField.group);
    form.appendChild(gridRow);
    form.appendChild(descField.group);
    form.appendChild(el("div", { className: "modal-footer" }, [cancelBtn, submitBtn]));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        course_name: nameField.input.value.trim(),
        course_code: codeField.input.value.trim(),
        course_duration: Number(durationField.input.value),
        duration_unit: unitField.input.value,
        description: descField.input.value.trim() || null,
      };
      submitBtn.disabled = true;
      try {
        if (isEdit) {
          await apiRequest(`/api/v1/courses/${course.course_id}`, { method: "PUT", body: payload });
          showToast("Course Updated", `${payload.course_code} was updated.`, "success");
        } else {
          await apiRequest("/api/v1/courses", { method: "POST", body: payload });
          showToast("Course Created", `${payload.course_code} was added to the catalog.`, "success");
        }
        closeModal();
        await loadAdminWorkspace();
      } catch (err) {
        showToast("Course Save Failed", err.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    openModal(isEdit ? `Edit Course (${course.course_code})` : "Create New Course", form);
  }

  async function openCourseStudentsModal(course) {
    const wrapper = el("div", {}, [
      el("div", { className: "empty-state", text: "Loading enrolled students..." }),
    ]);
    openModal(`Enrolled Students — ${course.course_code}`, wrapper);

    try {
      const data = await apiRequest(`/api/v1/courses/${course.course_id}/students`);
      clearNode(wrapper);

      const headerInfo = el("p", {
        className: "page-subtitle",
        text: `${data.course_name} • ${data.students.length} enrolled student(s)`,
      });
      headerInfo.style.marginBottom = "14px";
      wrapper.appendChild(headerInfo);

      if (!data.students.length) {
        wrapper.appendChild(
          el("div", { className: "empty-state", text: "No students are currently enrolled in this course." })
        );
      } else {
        const table = el("table", { className: "data-table" });
        table.appendChild(
          el("thead", {}, [
            el("tr", {}, [
              el("th", { text: "ID" }),
              el("th", { text: "Full Name" }),
              el("th", { text: "Email" }),
              el("th", { text: "Phone" }),
            ]),
          ])
        );
        const tbody = el("tbody");
        data.students.forEach((st) => {
          tbody.appendChild(
            el("tr", {}, [
              el("td", { text: `#${st.student_id}` }),
              el("td", { className: "cell-primary", text: st.full_name }),
              el("td", { text: st.email }),
              el("td", { text: st.phone }),
            ])
          );
        });
        table.appendChild(tbody);
        wrapper.appendChild(el("div", { className: "table-responsive" }, [table]));
      }

      const closeFooterBtn = el("button", {
        className: "btn btn-secondary",
        text: "Close",
        attrs: { type: "button" },
        onClick: closeModal,
      });
      wrapper.appendChild(el("div", { className: "modal-footer" }, [closeFooterBtn]));
    } catch (err) {
      closeModal();
      showToast("Unable to Load Students", err.message, "error");
    }
  }

  function openDeleteCourseModal(course) {
    const content = el("div");
    content.appendChild(
      el("div", {
        className: "danger-callout",
        text: `You are about to delete "${course.course_name}" (${course.course_code}). Courses with active enrolled students are protected and will return a 409 Conflict error.`,
      })
    );

    const confirmBtn = el("button", {
      className: "btn btn-danger",
      text: "Delete Course",
      attrs: { type: "button" },
    });
    const cancelBtn = el("button", {
      className: "btn btn-secondary",
      text: "Cancel",
      attrs: { type: "button" },
      onClick: closeModal,
    });

    confirmBtn.addEventListener("click", async () => {
      confirmBtn.disabled = true;
      try {
        await apiRequest(`/api/v1/courses/${course.course_id}`, { method: "DELETE" });
        closeModal();
        showToast("Course Deleted", `${course.course_code} has been removed.`, "success");
        await loadAdminWorkspace();
      } catch (err) {
        closeModal();
        const title = err.status === 409 ? "Safe Delete Blocked (409)" : "Delete Failed";
        showToast(title, err.message, "error", 6500);
      }
    });

    content.appendChild(el("div", { className: "modal-footer" }, [cancelBtn, confirmBtn]));
    openModal("Confirm Course Deletion", content);
  }

  /* ------------------------------------------------------------------
   * Admin Modals: Students
   * ------------------------------------------------------------------ */
  function openCreateStudentModal() {
    if (!state.allCoursesCache.length) {
      showToast("No Courses Available", "Create a course before registering a student.", "error");
      return;
    }

    const form = el("form", { className: "modal-form", attrs: { novalidate: "true" } });
    const nameField = createFormField({
      id: "modal-stu-name",
      label: "Full Name",
      required: true,
      placeholder: "Aarav Sharma",
    });
    const emailField = createFormField({
      id: "modal-stu-email",
      label: "Email",
      type: "email",
      required: true,
      placeholder: "aarav.sharma@educore.example.com",
    });
    const phoneField = createFormField({
      id: "modal-stu-phone",
      label: "Phone",
      type: "tel",
      required: true,
      placeholder: "+919876543210",
    });
    const courseField = createFormField({
      id: "modal-stu-course",
      label: "Assigned Course",
      type: "select",
      required: true,
    });
    state.allCoursesCache.forEach((course) => {
      courseField.input.appendChild(
        el("option", {
          text: `${course.course_code} — ${course.course_name}`,
          attrs: { value: course.course_id },
        })
      );
    });

    const dobField = createFormField({
      id: "modal-stu-dob",
      label: "Date of Birth (Optional)",
      type: "date",
    });
    const addrField = createFormField({
      id: "modal-stu-addr",
      label: "Address (Optional)",
      placeholder: "City, State",
    });

    const divider = el("div", {
      className: "form-section-divider",
      text: "Optional Student Login Credentials (leave blank to register profile only)",
    });

    const usernameField = createFormField({
      id: "modal-stu-username",
      label: "Username (Optional)",
      placeholder: "aarav.sharma",
    });
    const passwordField = createFormField({
      id: "modal-stu-password",
      label: "Password (Optional)",
      type: "password",
      placeholder: "Min 8 chars, letter + digit",
    });

    const submitBtn = el("button", {
      className: "btn btn-primary",
      text: "Register Student",
      attrs: { type: "submit" },
    });
    const cancelBtn = el("button", {
      className: "btn btn-secondary",
      text: "Cancel",
      attrs: { type: "button" },
      onClick: closeModal,
    });

    form.appendChild(el("div", { className: "form-grid-2" }, [nameField.group, emailField.group]));
    form.appendChild(el("div", { className: "form-grid-2" }, [phoneField.group, courseField.group]));
    form.appendChild(el("div", { className: "form-grid-2" }, [dobField.group, addrField.group]));
    form.appendChild(divider);
    form.appendChild(el("div", { className: "form-grid-2" }, [usernameField.group, passwordField.group]));
    form.appendChild(el("div", { className: "modal-footer" }, [cancelBtn, submitBtn]));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const uname = usernameField.input.value.trim();
      const pwd = passwordField.input.value;

      const payload = {
        full_name: nameField.input.value.trim(),
        email: emailField.input.value.trim(),
        phone: phoneField.input.value.trim(),
        course_id: Number(courseField.input.value),
        date_of_birth: dobField.input.value || null,
        address: addrField.input.value.trim() || null,
      };
      if (uname) payload.username = uname;
      if (pwd) payload.password = pwd;

      submitBtn.disabled = true;
      try {
        const created = await apiRequest("/api/v1/students", { method: "POST", body: payload });
        closeModal();
        showToast("Student Registered", `${created.full_name} enrolled in ${created.course.course_code}.`, "success");
        await loadAdminWorkspace();
      } catch (err) {
        showToast("Registration Failed", err.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    openModal("Register New Student", form);
  }

  function openEditStudentModal(student) {
    const form = el("form", { className: "modal-form", attrs: { novalidate: "true" } });
    const nameField = createFormField({
      id: "edit-stu-name",
      label: "Full Name",
      value: student.full_name,
      required: true,
    });
    const emailField = createFormField({
      id: "edit-stu-email",
      label: "Email",
      type: "email",
      value: student.email,
      required: true,
    });
    const phoneField = createFormField({
      id: "edit-stu-phone",
      label: "Phone",
      type: "tel",
      value: student.phone,
      required: true,
    });
    const dobField = createFormField({
      id: "edit-stu-dob",
      label: "Date of Birth",
      type: "date",
      value: student.date_of_birth || "",
    });
    const addrField = createFormField({
      id: "edit-stu-addr",
      label: "Address",
      value: student.address || "",
    });

    const submitBtn = el("button", {
      className: "btn btn-primary",
      text: "Save Profile",
      attrs: { type: "submit" },
    });
    const cancelBtn = el("button", {
      className: "btn btn-secondary",
      text: "Cancel",
      attrs: { type: "button" },
      onClick: closeModal,
    });

    form.appendChild(nameField.group);
    form.appendChild(el("div", { className: "form-grid-2" }, [emailField.group, phoneField.group]));
    form.appendChild(el("div", { className: "form-grid-2" }, [dobField.group, addrField.group]));
    form.appendChild(el("div", { className: "modal-footer" }, [cancelBtn, submitBtn]));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        full_name: nameField.input.value.trim(),
        email: emailField.input.value.trim(),
        phone: phoneField.input.value.trim(),
        date_of_birth: dobField.input.value || null,
        address: addrField.input.value.trim() || null,
      };
      submitBtn.disabled = true;
      try {
        await apiRequest(`/api/v1/students/${student.student_id}`, { method: "PUT", body: payload });
        closeModal();
        showToast("Student Updated", `${payload.full_name}'s profile was saved.`, "success");
        await loadAdminWorkspace();
      } catch (err) {
        showToast("Update Failed", err.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    openModal(`Edit Student #${student.student_id}`, form);
  }

  function openReassignCourseModal(student) {
    const form = el("form", { className: "modal-form" });
    const summary = el("p", {
      className: "page-subtitle",
      text: `Current course for ${student.full_name}: ${student.course.course_code} — ${student.course.course_name}`,
    });

    const courseField = createFormField({
      id: "reassign-course-select",
      label: "Target Course",
      type: "select",
      required: true,
    });
    state.allCoursesCache.forEach((course) => {
      courseField.input.appendChild(
        el("option", {
          text: `${course.course_code} — ${course.course_name}`,
          attrs: { value: course.course_id },
        })
      );
    });
    courseField.input.value = String(student.course_id);

    const submitBtn = el("button", {
      className: "btn btn-primary",
      text: "Reassign Course",
      attrs: { type: "submit" },
    });
    const cancelBtn = el("button", {
      className: "btn btn-secondary",
      text: "Cancel",
      attrs: { type: "button" },
      onClick: closeModal,
    });

    form.appendChild(summary);
    form.appendChild(courseField.group);
    form.appendChild(el("div", { className: "modal-footer" }, [cancelBtn, submitBtn]));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      submitBtn.disabled = true;
      try {
        const updated = await apiRequest(`/api/v1/students/${student.student_id}/course`, {
          method: "PATCH",
          body: { course_id: Number(courseField.input.value) },
        });
        closeModal();
        showToast(
          "Course Reassigned",
          `${updated.full_name} is now enrolled in ${updated.course.course_code}.`,
          "success"
        );
        await loadAdminWorkspace();
      } catch (err) {
        showToast("Reassignment Failed", err.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    openModal(`Reassign Course — ${student.full_name}`, form);
  }

  function openDeleteStudentModal(student) {
    const content = el("div");
    content.appendChild(
      el("div", {
        className: "danger-callout",
        text: `Remove "${student.full_name}" (${student.email})? By default, this safely deletes the student record and linked login credentials without affecting course ${student.course.course_code}.`,
      })
    );

    const restrictCheckbox = el("input", {
      attrs: { type: "checkbox", id: "restrict-enrolled-delete" },
    });
    const restrictLabel = el("label", { className: "checkbox-row", attrs: { for: "restrict-enrolled-delete" } }, [
      restrictCheckbox,
      el("span", {
        text: "Restrict deletion if student is associated with a course (returns HTTP 409 Conflict)",
      }),
    ]);
    content.appendChild(restrictLabel);

    const confirmBtn = el("button", {
      className: "btn btn-danger",
      text: "Delete Student",
      attrs: { type: "button" },
    });
    const cancelBtn = el("button", {
      className: "btn btn-secondary",
      text: "Cancel",
      attrs: { type: "button" },
      onClick: closeModal,
    });

    confirmBtn.addEventListener("click", async () => {
      confirmBtn.disabled = true;
      const restrict = restrictCheckbox.checked;
      const query = restrict ? "?restrict_if_enrolled=true" : "";
      try {
        await apiRequest(`/api/v1/students/${student.student_id}${query}`, { method: "DELETE" });
        closeModal();
        showToast("Student Deleted", `${student.full_name} was removed.`, "success");
        await loadAdminWorkspace();
      } catch (err) {
        closeModal();
        const title = err.status === 409 ? "Deletion Restricted (409)" : "Delete Failed";
        showToast(title, err.message, "error", 6500);
      }
    });

    content.appendChild(el("div", { className: "modal-footer" }, [cancelBtn, confirmBtn]));
    openModal("Confirm Student Deletion", content);
  }

  /* ------------------------------------------------------------------
   * Student Portal
   * ------------------------------------------------------------------ */
  async function loadStudentPortal() {
    try {
      const me = await apiRequest("/api/v1/auth/me");
      state.user = me;
      updateHeaderUser();
      renderStudentProfileAndCourse(me);
    } catch (err) {
      showToast("Profile Load Failed", err.message, "error");
    }
    await loadStudentCatalog();
  }

  function renderStudentProfileAndCourse(me) {
    const student = me.student;
    const initials = (student ? student.full_name : me.username)
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part.charAt(0).toUpperCase())
      .join("") || "ST";

    $("student-avatar").textContent = initials;
    $("student-profile-name").textContent = student ? student.full_name : me.username;
    $("student-profile-username").textContent = `@${me.username}`;
    $("student-profile-status").textContent = me.is_active ? "Active" : "Inactive";

    const profileList = $("student-profile-details");
    clearNode(profileList);
    const profilePairs = [
      ["Student ID", student ? `#${student.student_id}` : "—"],
      ["Email", student ? student.email : me.email],
      ["Phone", student ? student.phone : "—"],
      ["Date of Birth", student && student.date_of_birth ? student.date_of_birth : "Not specified"],
      ["Address", student && student.address ? student.address : "Not specified"],
      ["Member Since", formatDate(me.created_at)],
    ];
    profilePairs.forEach(([dtText, ddText]) => {
      profileList.appendChild(el("dt", { text: dtText }));
      profileList.appendChild(el("dd", { text: ddText }));
    });

    const course = student ? student.course : null;
    $("assigned-course-name").textContent = course ? course.course_name : "No course assigned";
    $("assigned-course-code").textContent = course ? course.course_code : "N/A";
    $("assigned-course-description").textContent =
      course && course.description ? course.description : "No syllabus description provided for this course.";

    const courseList = $("assigned-course-details");
    clearNode(courseList);
    const coursePairs = course
      ? [
          ["Course ID", `#${course.course_id}`],
          ["Duration", `${course.course_duration} ${course.duration_unit}`],
          ["Enrolled On", student ? formatDate(student.created_at) : "—"],
        ]
      : [];
    coursePairs.forEach(([dtText, ddText]) => {
      courseList.appendChild(el("dt", { text: dtText }));
      courseList.appendChild(el("dd", { text: ddText }));
    });
  }

  async function loadStudentCatalog() {
    const { page, search, sortBy, sortOrder } = state.studentCatalog;
    const params = new URLSearchParams({
      page: String(page),
      size: String(PAGE_SIZE),
      sort_by: sortBy,
      sort_order: sortOrder,
    });
    if (search.trim()) params.set("search", search.trim());

    try {
      const data = await apiRequest(`/api/v1/courses?${params.toString()}`);
      renderStudentCatalogTable(data.items || [], data.pagination);
    } catch (err) {
      showToast("Catalog Error", err.message, "error");
    }
  }

  function renderStudentCatalogTable(items, pagination) {
    const tbody = $("catalog-tbody");
    clearNode(tbody);

    if (!items.length) {
      tbody.appendChild(
        el("tr", {}, [
          el("td", { className: "empty-state", text: "No courses found.", attrs: { colspan: "5" } }),
        ])
      );
    } else {
      items.forEach((course) => {
        tbody.appendChild(
          el("tr", {}, [
            el("td", {}, [el("span", { className: "code-badge", text: course.course_code })]),
            el("td", { className: "cell-primary", text: course.course_name }),
            el("td", { text: `${course.course_duration} ${course.duration_unit}` }),
            el("td", {}, [
              el("span", { className: "badge badge-neutral", text: `${course.enrolled_students_count} students` }),
            ]),
            el("td", { className: "cell-secondary", text: course.description || "—" }),
          ])
        );
      });
    }

    updatePaginationUI(
      "catalog",
      pagination,
      (nextPage) => {
        state.studentCatalog.page = nextPage;
        loadStudentCatalog();
      }
    );
  }

  /* ------------------------------------------------------------------
   * Admin Workspace Tab Switching & Event Wiring
   * ------------------------------------------------------------------ */
  function switchAdminTab(tabName) {
    const isCourses = tabName === "courses";
    $("admin-tab-courses").classList.toggle("active", isCourses);
    $("admin-tab-students").classList.toggle("active", !isCourses);
    $("admin-tab-courses").setAttribute("aria-selected", String(isCourses));
    $("admin-tab-students").setAttribute("aria-selected", String(!isCourses));

    $("admin-panel-courses").classList.toggle("hidden", !isCourses);
    $("admin-panel-students").classList.toggle("hidden", isCourses);
  }

  function wireEvents() {
    $("health-badge").addEventListener("click", checkHealth);
    $("logout-btn").addEventListener("click", () => clearSession(true));

    $("tab-signin").addEventListener("click", () => switchAuthTab("signin"));
    $("tab-register").addEventListener("click", () => switchAuthTab("register"));
    $("role-btn-admin").addEventListener("click", () => switchLoginRole("admin"));
    $("role-btn-student").addEventListener("click", () => switchLoginRole("student"));
    $("login-form").addEventListener("submit", handleLoginSubmit);
    $("register-form").addEventListener("submit", handleRegisterSubmit);

    document.querySelectorAll(".toggle-password-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = $(btn.getAttribute("data-target"));
        if (!input) return;
        const showing = input.type === "text";
        input.type = showing ? "password" : "text";
        btn.textContent = showing ? "Show" : "Hide";
      });
    });

    // Admin Tabs & Refresh
    $("admin-tab-courses").addEventListener("click", () => switchAdminTab("courses"));
    $("admin-tab-students").addEventListener("click", () => switchAdminTab("students"));
    $("admin-refresh-btn").addEventListener("click", loadAdminWorkspace);

    // Admin Courses Controls
    $("open-create-course-btn").addEventListener("click", () => openCourseFormModal(null));
    $("courses-search").addEventListener(
      "input",
      debounce((e) => {
        state.adminCourses.search = e.target.value;
        state.adminCourses.page = 1;
        loadAdminCourses();
      })
    );
    $("courses-sort-by").addEventListener("change", (e) => {
      state.adminCourses.sortBy = e.target.value;
      state.adminCourses.page = 1;
      loadAdminCourses();
    });
    $("courses-sort-order").addEventListener("change", (e) => {
      state.adminCourses.sortOrder = e.target.value;
      state.adminCourses.page = 1;
      loadAdminCourses();
    });

    // Admin Students Controls
    $("open-create-student-btn").addEventListener("click", openCreateStudentModal);
    $("students-search").addEventListener(
      "input",
      debounce((e) => {
        state.adminStudents.search = e.target.value;
        state.adminStudents.page = 1;
        loadAdminStudents();
      })
    );
    $("students-course-filter").addEventListener("change", (e) => {
      state.adminStudents.courseId = e.target.value;
      state.adminStudents.page = 1;
      loadAdminStudents();
    });
    $("students-sort-by").addEventListener("change", (e) => {
      state.adminStudents.sortBy = e.target.value;
      state.adminStudents.page = 1;
      loadAdminStudents();
    });
    $("students-sort-order").addEventListener("change", (e) => {
      state.adminStudents.sortOrder = e.target.value;
      state.adminStudents.page = 1;
      loadAdminStudents();
    });

    // Student Portal Controls
    $("student-refresh-btn").addEventListener("click", loadStudentPortal);
    $("catalog-search").addEventListener(
      "input",
      debounce((e) => {
        state.studentCatalog.search = e.target.value;
        state.studentCatalog.page = 1;
        loadStudentCatalog();
      })
    );
    $("catalog-sort-by").addEventListener("change", (e) => {
      state.studentCatalog.sortBy = e.target.value;
      state.studentCatalog.page = 1;
      loadStudentCatalog();
    });

    // Modal Dismiss
    $("modal-close-btn").addEventListener("click", closeModal);
    $("modal-backdrop").addEventListener("click", (e) => {
      if (e.target === $("modal-backdrop")) closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !$("modal-backdrop").classList.contains("hidden")) {
        closeModal();
      }
    });
  }

  /* ------------------------------------------------------------------
   * Initialization
   * ------------------------------------------------------------------ */
  async function bootstrap() {
    wireEvents();
    checkHealth();
    state.healthTimerId = window.setInterval(checkHealth, 30000);

    if (state.token) {
      try {
        state.user = await apiRequest("/api/v1/auth/me");
      } catch {
        state.token = null;
        state.user = null;
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    }
    renderAppView();
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
