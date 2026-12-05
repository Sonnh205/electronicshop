window.DM = window.DM || {};

DM.warranty = {
    init() {
        const form = document.getElementById("form-warranty-lookup");
        if (!form) return;
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const serial = form.querySelector("input[name='serial']").value.trim();
            if (!serial) return;
            const res = await DM.utils.fetchJSON(`/warranty/api/lookup?serial=${encodeURIComponent(serial)}`);
            const box = document.getElementById("warranty-result");
            if (res.ok && res.data) {
                box.innerHTML = `
                    <div class="dm-warranty-result">
                        <p><strong>${DM.utils.escapeHtml(res.data.product_name)}</strong> — ${DM.utils.escapeHtml(res.data.variant_name)}</p>
                        <p>Serial: <code>${DM.utils.escapeHtml(res.data.serial)}</code></p>
                        <p>Trạng thái: <span class="badge bg-success">${DM.utils.escapeHtml(res.data.status)}</span></p>
                    </div>`;
            } else {
                box.innerHTML = `<div class="alert alert-warning">Không tìm thấy serial</div>`;
            }
        });
    },
};