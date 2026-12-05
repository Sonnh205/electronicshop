window.DM = window.DM || {};

DM.managerDashboard = {
    init() {
        const canvas = document.getElementById("manager-revenue-chart");
        if (!canvas || typeof Chart === "undefined") return;

        const labels = JSON.parse(canvas.dataset.labels || "[]");
        const revenue = JSON.parse(canvas.dataset.revenue || "[]");
        const profit = JSON.parse(canvas.dataset.profit || "[]");
        const formatCurrency = (value) => new Intl.NumberFormat("vi-VN", {
            maximumFractionDigits: 0,
        }).format(value) + " đ";

        new Chart(canvas, {
            type: "line",
            data: {
                labels,
                datasets: [
                    {
                        label: "Doanh thu",
                        data: revenue,
                        borderColor: "#3868dc",
                        backgroundColor: "rgba(56,104,220,.10)",
                        fill: true,
                        tension: .35,
                        borderWidth: 2.5,
                        pointRadius: 3,
                        pointHoverRadius: 5,
                    },
                    {
                        label: "Lợi nhuận gộp",
                        data: profit,
                        borderColor: "#18a477",
                        backgroundColor: "rgba(24,164,119,.04)",
                        fill: false,
                        tension: .35,
                        borderWidth: 2,
                        pointRadius: 2,
                        pointHoverRadius: 5,
                    },
                ],
            },
            options: {
                maintainAspectRatio: false,
                interaction: { intersect: false, mode: "index" },
                plugins: {
                    legend: {
                        position: "bottom",
                        align: "start",
                        labels: { usePointStyle: true, pointStyle: "circle", boxWidth: 7, boxHeight: 7, padding: 18 },
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => `${context.dataset.label}: ${formatCurrency(context.parsed.y)}`,
                        },
                    },
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: "#8993a4", font: { size: 10 } },
                        border: { display: false },
                    },
                    y: {
                        beginAtZero: true,
                        grid: { color: "#edf0f5", drawTicks: false },
                        ticks: {
                            color: "#8993a4",
                            padding: 10,
                            maxTicksLimit: 5,
                            callback: (value) => value >= 1000000
                                ? `${(value / 1000000).toFixed(1)} tr`
                                : value >= 1000 ? `${Math.round(value / 1000)}k` : value,
                        },
                        border: { display: false, dash: [3, 4] },
                    },
                },
            },
        });
    },
};
