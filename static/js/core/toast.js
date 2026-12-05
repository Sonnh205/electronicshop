window.DM = window.DM || {};

DM.toast = {
    container: null,
    init() {
        if (!document.querySelector(".dm-toast-container")) {
            const div = document.createElement("div");
            div.className = "dm-toast-container";
            document.body.appendChild(div);
        }
        this.container = document.querySelector(".dm-toast-container");
    },
    show(message, type = "info", duration = 4000) {
        if (!this.container) this.init();
        const el = document.createElement("div");
        el.className = `alert alert-${type} shadow-sm`;
        el.style.minWidth = "280px";
        el.style.marginBottom = "0";
        el.innerHTML = `
            <div class="d-flex justify-content-between align-items-start">
                <div>${DM.utils.escapeHtml(message)}</div>
                <button type="button" class="btn-close ms-2" style="font-size:.65rem"></button>
            </div>`;
        el.querySelector(".btn-close").addEventListener("click", () => el.remove());
        this.container.appendChild(el);
        if (duration > 0) setTimeout(() => el.remove(), duration);
    },
    success(msg) { this.show(msg, "success"); },
    error(msg) { this.show(msg, "danger"); },
    warning(msg) { this.show(msg, "warning"); },
    info(msg) { this.show(msg, "info"); },
};