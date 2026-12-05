window.DM = window.DM || {};

DM.alerts = {
    init() {
        document.getElementById("btn-scan-alerts")?.addEventListener("click", async (e) => {
            e.preventDefault();
            const ok = await DM.confirm.ask("Quét lại bất thường?", "Quét", "btn-warning");
            if (!ok) return;
            const res = await DM.utils.postJSON("/manager/alerts/scan", {});
            if (res.ok) {
                DM.toast.success("Đã quét xong");
                setTimeout(() => window.location.reload(), 600);
            } else {
                DM.toast.error("Lỗi khi quét");
            }
        });

        document.querySelectorAll("[data-ack-alert]").forEach((btn) => {
            btn.addEventListener("click", async () => {
                const res = await DM.utils.postJSON(`/manager/alerts/${btn.dataset.ackAlert}/ack`, {});
                if (res.ok) {
                    btn.closest(".dm-alert-item")?.remove();
                    DM.toast.success("Đã đánh dấu xử lý");
                }
            });
        });
    },
};