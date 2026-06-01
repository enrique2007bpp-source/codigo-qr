(function () {
  "use strict";

  const api = window.InventoryApi;
  const app = document.getElementById("app");
  let state = { authenticated: false, route: "dashboard", currentRecord: null };
  let scanner = null;

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([key, value]) => {
      if (value === null || value === undefined) return;
      if (key === "className") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on") && typeof value === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else {
        node.setAttribute(key, value);
      }
    });
    children.forEach((child) => {
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    });
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function showToast(message, type = "info") {
    const toast = el("div", { className: `toast toast-${type}`, role: "status", text: message });
    document.body.appendChild(toast);
    window.setTimeout(() => toast.remove(), 4000);
  }

  function parseRoute() {
    const path = window.location.pathname.replace(/^\/+|\/+$/g, "");
    if (path && !["login", "dashboard", "search", "scanner", "add"].includes(path)) {
      return { route: "detail", id: decodeURIComponent(path).toUpperCase() };
    }
    return { route: path || "dashboard" };
  }

  function navigate(path) {
    history.pushState({}, "", path);
    render();
  }

  function stopScanner() {
    if (scanner) {
      scanner.stop().catch(() => undefined);
      scanner = null;
    }
  }

  function shell(content) {
    stopScanner();
    clear(app);
    const header = el("header", { className: "topbar" }, [
      el("button", {
        className: "brand-button",
        type: "button",
        text: "IT Inventory",
        onClick: () => navigate("/")
      }),
      el("nav", { className: "nav", "aria-label": "Main" }, [
        navButton("Search", "/search"),
        navButton("Add", "/add"),
        navButton("Scan", "/scanner"),
        el("button", { type: "button", text: "Logout", onClick: logout })
      ])
    ]);
    app.append(header, content);
  }

  function navButton(label, path) {
    return el("button", { type: "button", text: label, onClick: () => navigate(path) });
  }

  function fieldRow(key = "", value = "") {
    const row = el("div", { className: "field-row" });
    row.append(
      el("input", { type: "text", placeholder: "Field name", value: key, maxlength: "80" }),
      el("input", { type: "text", placeholder: "Value", value, maxlength: "1000" }),
      el("button", {
        type: "button",
        className: "icon-button",
        "aria-label": "Remove field",
        title: "Remove field",
        text: "x",
        onClick: () => row.remove()
      })
    );
    return row;
  }

  function collectFields(form) {
    const fields = {};
    form.querySelectorAll(".field-row").forEach((row) => {
      const inputs = row.querySelectorAll("input");
      const key = inputs[0].value.trim();
      const value = inputs[1].value.trim();
      if (key) fields[key] = value;
    });
    return fields;
  }

  function loginView() {
    clear(app);
    const form = el("form", { className: "login-panel" }, [
      el("h1", { text: "IT Inventory" }),
      el("label", {}, [
        el("span", { text: "Username" }),
        el("input", { name: "username", type: "text", autocomplete: "username", required: "" })
      ]),
      el("label", {}, [
        el("span", { text: "Password" }),
        el("input", {
          name: "password",
          type: "password",
          autocomplete: "current-password",
          required: ""
        })
      ]),
      el("button", { type: "submit", text: "Sign in" })
    ]);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(form);
      try {
        await api.login(data.get("username"), data.get("password"));
        state.authenticated = true;
        const target = sessionStorage.getItem("inventoryReturnPath") || "/";
        sessionStorage.removeItem("inventoryReturnPath");
        navigate(target);
      } catch (error) {
        showToast(error.message, "error");
      }
    });
    app.appendChild(form);
  }

  function dashboardView() {
    const content = el("section", { className: "workspace" }, [
      el("div", { className: "page-heading" }, [
        el("h1", { text: "Equipment Dashboard" }),
        el("p", { text: "Search, register, edit and scan lab computers from one secure admin panel." })
      ]),
      searchPanel(),
      el("div", { className: "quick-actions" }, [
        actionTile("Register Equipment", "Add a new device and generate its QR.", "/add"),
        actionTile("Scan QR", "Open the camera scanner.", "/scanner")
      ])
    ]);
    shell(content);
  }

  function actionTile(title, body, path) {
    return el("button", { type: "button", className: "action-tile", onClick: () => navigate(path) }, [
      el("strong", { text: title }),
      el("span", { text: body })
    ]);
  }

  function searchPanel() {
    const form = el("form", { className: "search-panel" });
    const input = el("input", {
      type: "search",
      placeholder: "Search by ID, URL or field value",
      "aria-label": "Search equipment"
    });
    const results = el("div", { className: "results", "aria-live": "polite" });
    form.append(input, el("button", { type: "submit", text: "Search" }), results);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clear(results);
      try {
        const records = await api.searchEquipment(input.value);
        renderResults(results, records);
      } catch (error) {
        showToast(error.message, "error");
      }
    });
    return form;
  }

  function renderResults(container, records) {
    if (!records.length) {
      container.appendChild(el("p", { className: "empty-state", text: "No equipment found." }));
      return;
    }
    records.forEach((record) => {
      container.appendChild(
        el("button", {
          type: "button",
          className: "result-row",
          onClick: () => navigate(`/${record.id}`)
        }, [
          el("strong", { text: record.id }),
          el("span", { text: record.qr_url })
        ])
      );
    });
  }

  function searchView() {
    shell(el("section", { className: "workspace" }, [
      el("div", { className: "page-heading" }, [el("h1", { text: "Search Equipment" })]),
      searchPanel()
    ]));
  }

  async function detailView(id) {
    const content = el("section", { className: "workspace" }, [
      el("div", { className: "page-heading" }, [el("h1", { text: id })]),
      el("p", { className: "empty-state", text: "Loading equipment..." })
    ]);
    shell(content);
    try {
      const record = await api.getEquipment(id);
      state.currentRecord = record;
      renderDetail(record);
    } catch (error) {
      showToast(error.message, "error");
      navigate("/search");
    }
  }

  function renderDetail(record) {
    const fields = Object.entries(record.fields || {});
    const table = el("dl", { className: "field-list" });
    fields.forEach(([key, value]) => {
      table.append(el("dt", { text: key }), el("dd", { text: value }));
    });

    const qrBox = el("div", { className: "qr-box" });
    const qrCanvas = el("div", { id: "qr-preview" });
    qrBox.append(
      qrCanvas,
      el("a", {
        className: "button",
        href: `${api.qrUrl(record.id)}?download=1`,
        download: `${record.id}.png`,
        text: "Download QR"
      })
    );

    const content = el("section", { className: "workspace two-column" }, [
      el("div", {}, [
        el("div", { className: "page-heading" }, [
          el("h1", { text: record.id }),
          el("p", { text: record.qr_url })
        ]),
        table,
        el("div", { className: "button-row" }, [
          el("button", { type: "button", text: "Edit", onClick: () => renderForm(record) }),
          el("button", {
            type: "button",
            className: "danger",
            text: "Delete",
            onClick: () => deleteRecord(record.id)
          })
        ])
      ]),
      qrBox
    ]);
    shell(content);
    if (window.QRCode) {
      new window.QRCode(qrCanvas, { text: record.qr_url, width: 220, height: 220 });
    } else {
      qrCanvas.appendChild(el("img", { src: api.qrUrl(record.id), alt: `QR for ${record.id}` }));
    }
  }

  function addView() {
    renderForm(null);
  }

  function renderForm(record) {
    const isEdit = Boolean(record);
    const fieldsContainer = el("div", { className: "fields-container" });
    Object.entries(record?.fields || { RAM: "", CPU: "", Disk: "" }).forEach(([key, value]) => {
      fieldsContainer.appendChild(fieldRow(key, value));
    });

    const form = el("form", { className: "editor-form" }, [
      el("div", { className: "page-heading" }, [
        el("h1", { text: isEdit ? `Edit ${record.id}` : "Add Equipment" })
      ]),
      el("label", {}, [
        el("span", { text: "Equipment ID" }),
        el("input", {
          name: "id",
          type: "text",
          value: record?.id || "",
          required: "",
          maxlength: "32",
          disabled: isEdit ? "disabled" : null
        })
      ]),
      fieldsContainer,
      el("button", {
        type: "button",
        className: "secondary",
        text: "Add Field",
        onClick: () => fieldsContainer.appendChild(fieldRow())
      }),
      el("div", { className: "button-row" }, [
        el("button", { type: "submit", text: isEdit ? "Save Changes" : "Create Equipment" }),
        el("button", { type: "button", className: "secondary", text: "Cancel", onClick: () => navigate("/") })
      ])
    ]);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = { fields: collectFields(form) };
      try {
        const saved = isEdit
          ? await api.updateEquipment(record.id, payload)
          : await api.createEquipment({ id: form.elements.id.value, ...payload });
        showToast("Equipment saved", "success");
        navigate(`/${saved.id}`);
      } catch (error) {
        showToast(error.message, "error");
      }
    });

    shell(el("section", { className: "workspace" }, [form]));
  }

  async function deleteRecord(id) {
    const confirmed = window.confirm(`Delete ${id}?`);
    if (!confirmed) return;
    try {
      await api.deleteEquipment(id);
      showToast("Equipment deleted", "success");
      navigate("/search");
    } catch (error) {
      showToast(error.message, "error");
    }
  }

  function scannerView() {
    const reader = el("div", { id: "reader" });
    shell(el("section", { className: "workspace" }, [
      el("div", { className: "page-heading" }, [el("h1", { text: "QR Scanner" })]),
      reader,
      el("p", { className: "empty-state", text: "Camera permission is required for scanning." })
    ]));

    window.setTimeout(() => {
      if (!window.Html5Qrcode) {
        showToast("QR scanner library is unavailable", "error");
        return;
      }
      scanner = new window.Html5Qrcode("reader");
      scanner.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 240, height: 240 } },
        (decodedText) => {
          const id = extractEquipmentId(decodedText);
          stopScanner();
          navigate(`/${id}`);
        }
      ).catch((error) => showToast(error.message || "Unable to start camera", "error"));
    }, 250);
  }

  function extractEquipmentId(value) {
    try {
      const url = new URL(value);
      return url.pathname.replace(/^\/+|\/+$/g, "").toUpperCase();
    } catch (_) {
      return String(value).trim().toUpperCase();
    }
  }

  async function logout() {
    try {
      await api.logout();
    } catch (_) {
      api.setCsrfToken("");
    }
    state.authenticated = false;
    navigate("/login");
  }

  async function render() {
    const parsed = parseRoute();
    if (!state.authenticated) {
      try {
        const session = await api.session();
        state.authenticated = Boolean(session.authenticated);
      } catch (_) {
        state.authenticated = false;
      }
    }
    if (!state.authenticated) {
      loginView();
      if (window.location.pathname !== "/login") {
        sessionStorage.setItem("inventoryReturnPath", window.location.pathname);
        history.replaceState({}, "", "/login");
      }
      return;
    }
    if (parsed.route === "login") {
      navigate("/");
      return;
    }
    if (parsed.route === "search") searchView();
    else if (parsed.route === "scanner") scannerView();
    else if (parsed.route === "add") addView();
    else if (parsed.route === "detail") detailView(parsed.id);
    else dashboardView();
  }

  window.addEventListener("popstate", render);
  document.addEventListener("DOMContentLoaded", render);
})();
