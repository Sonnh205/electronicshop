window.DM = window.DM || {};

DM.catalog = {
    selected: new Set(),
    init() {
        document.querySelectorAll("input[data-compare-id]").forEach((cb) => {
            cb.addEventListener("change", () => {
                const id = cb.dataset.compareId;
                if (cb.checked) {
                    if (this.selected.size >= 4) {
                        cb.checked = false;
                        DM.toast.warning("Chỉ so sánh tối đa 4 sản phẩm");
                        return;
                    }
                    this.selected.add(id);
                } else {
                    this.selected.delete(id);
                }
                this.updateCompareBtn();
            });
        });
        document.getElementById("btn-compare")?.addEventListener("click", () => {
            if (this.selected.size < 2) {
                DM.toast.warning("Chọn ít nhất 2 sản phẩm");
                return;
            }
            const params = Array.from(this.selected).map((id) => `id=${id}`).join("&");
            window.location.href = `/catalog/compare?${params}`;
        });
    },
    updateCompareBtn() {
        const btn = document.getElementById("btn-compare");
        if (!btn) return;
        btn.disabled = this.selected.size < 2;
        btn.textContent = `So sánh (${this.selected.size})`;
    },
};