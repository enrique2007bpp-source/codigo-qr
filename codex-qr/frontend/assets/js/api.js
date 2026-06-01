(function () {
  "use strict";

  const config = window.INVENTORY_CONFIG || {};
  const apiBaseUrl = String(config.apiBaseUrl || "").replace(/\/$/, "");
  let csrfToken = "";

  function buildUrl(path) {
    return `${apiBaseUrl}${path}`;
  }

  async function request(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (csrfToken && ["POST", "PUT", "DELETE"].includes(options.method || "GET")) {
      headers.set("X-CSRF-Token", csrfToken);
    }

    const response = await fetch(buildUrl(path), {
      ...options,
      headers,
      credentials: "include"
    });

    if (response.status === 204) {
      return null;
    }

    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = payload.error?.message || "Request failed";
      const error = new Error(message);
      error.code = payload.error?.code || "request_failed";
      error.status = response.status;
      throw error;
    }
    return payload.data;
  }

  window.InventoryApi = {
    setCsrfToken(token) {
      csrfToken = token || "";
    },
    async session() {
      const data = await request("/api/session");
      csrfToken = data?.csrf_token || csrfToken;
      return data;
    },
    async login(username, password) {
      const data = await request("/api/login", {
        method: "POST",
        body: JSON.stringify({ username, password })
      });
      csrfToken = data?.csrf_token || "";
      return data;
    },
    async logout() {
      const data = await request("/api/logout", { method: "POST" });
      csrfToken = "";
      return data;
    },
    searchEquipment(query) {
      return request(`/api/equipment?q=${encodeURIComponent(query || "")}`);
    },
    getEquipment(id) {
      return request(`/api/equipment/${encodeURIComponent(id)}`);
    },
    createEquipment(record) {
      return request("/api/equipment", {
        method: "POST",
        body: JSON.stringify(record)
      });
    },
    updateEquipment(id, record) {
      return request(`/api/equipment/${encodeURIComponent(id)}`, {
        method: "PUT",
        body: JSON.stringify(record)
      });
    },
    deleteEquipment(id) {
      return request(`/api/equipment/${encodeURIComponent(id)}`, { method: "DELETE" });
    },
    qrUrl(id) {
      return buildUrl(`/api/equipment/${encodeURIComponent(id)}/qr`);
    },
    publicEquipmentUrl(id) {
      const base = String(config.publicBaseUrl || window.location.origin).replace(/\/$/, "");
      return `${base}/${encodeURIComponent(id)}`;
    }
  };
})();
