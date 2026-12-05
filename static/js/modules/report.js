window.DM = window.DM || {};

DM.report = {
    init() {
        const canvas = document.getElementById("chart-revenue");
        if (!canvas || typeof Chart === "undefined") return;

        const labels = JSON.parse(canvas.dataset.labels || "[]");
        const revenue = JSON.parse(canvas.dataset.revenue || "[]");
        const profit = JSON.parse(canvas.dataset.profit || "[]");

        new Chart(canvas, {
            type: "line",
            data: {
                labels,
                datasets: [
                    {
                        label: "Doanh thu",
                        data: revenue,
                        borderColor: "#0d6efd",
                        backgroundColor: "rgba(13,110,253,.1)",
                        fill: true,
                        tension: .3,
                    },
                    {
                        label: "Lợi nhuận gộp",
                        data: profit,
                        borderColor: "#198754",
                        backgroundColor: "rgba(25,135,84,.1)",
                        fill: true,
                        tension: .3,
                    },
                ],
            },
            options: {
                responsive: true,
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${DM.utils.formatPrice(ctx.parsed.y)}`,
                        },
                    },
                },
                scales: {
                    y: { beginAtZero: true, ticks: { callback: (v) => DM.utils.formatPrice(v) } },
                },
            },
        });
    },
};