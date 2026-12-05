window.DM = window.DM || {};

DM.utils = {
    formatPrice(value) {
        if (value == null || isNaN(value)) return "0 đ";
        return new Intl.NumberFormat("vi-VN").format(value) + " đ";
    },

    async fetchJSON(url, options = {}) {
        try {
            const res = await fetch(url, {
                headers: {
                    "Content-Type": "application/json",
                    "X-Requested-With": "XMLHttpRequest",
                    ...(options.headers || {}),
                },
                ...options,
            });
            const ct = res.headers.get("Content-Type") || "";
            const data = ct.includes("application/json") ? await res.json() : await res.text();
            return { ok: res.ok, status: res.status, data };
        } catch (err) {
            console.error("fetchJSON error:", err);
            return { ok: false, status: 0, data: { message: "Lỗi mạng" } };
        }
    },

    postJSON(url, body) {
        return DM.utils.fetchJSON(url, {
            method: "POST",
            body: JSON.stringify(body || {}),
        });
    },

    debounce(fn, delay = 300) {
        let timer;
        return (...args) => {
            clearTimeout(timer);
            timer = setTimeout(() => fn.apply(this, args), delay);
        };
    },

    escapeHtml(str) {
        if (str == null) return "";
        return String(str)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#039;");
    },

    qs(name) {
        return new URLSearchParams(window.location.search).get(name);
    },
};