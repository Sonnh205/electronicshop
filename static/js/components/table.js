window.DM = window.DM || {};

DM.table = {
    init() {
        document.querySelectorAll("table[data-sortable]").forEach((table) => {
            table.querySelectorAll("th[data-sort]").forEach((th, idx) => {
                th.style.cursor = "pointer";
                th.addEventListener("click", () => this.sortBy(table, idx, th.dataset.sort));
            });
        });
    },
    sortBy(table, colIdx, type) {
        const tbody = table.querySelector("tbody");
        const rows = Array.from(tbody.querySelectorAll("tr"));
        const asc = table.dataset.sortDir !== "asc";
        rows.sort((a, b) => {
            const av = a.children[colIdx]?.textContent.trim() || "";
            const bv = b.children[colIdx]?.textContent.trim() || "";
            if (type === "number") {
                const an = parseFloat(av.replace(/[^\d.-]/g, "")) || 0;
                const bn = parseFloat(bv.replace(/[^\d.-]/g, "")) || 0;
                return asc ? an - bn : bn - an;
            }
            return asc ? av.localeCompare(bv) : bv.localeCompare(av);
        });
        rows.forEach((r) => tbody.appendChild(r));
        table.dataset.sortDir = asc ? "asc" : "desc";
    },
};

document.addEventListener("DOMContentLoaded", () => DM.table.init());