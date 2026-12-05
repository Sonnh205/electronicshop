window.DM = window.DM || {};

DM.roleDashboard = {
    init() {
        const canvas = document.getElementById("sales-stock-chart");
        if (!canvas || typeof Chart === "undefined") return;

        const labels = JSON.parse(canvas.dataset.labels || "[]");
        const values = JSON.parse(canvas.dataset.values || "[]");

        new Chart(canvas, {
            type: "doughnut",
            data: {
                labels,
                datasets: [{
                    data: values,
                    backgroundColor: ["#3568df", "#16a47a", "#f0a43b", "#8d66d2", "#45b7c8", "#ef6f76"],
                    borderWidth: 0,
                    hoverOffset: 4,
                }],
            },
            options: {
                maintainAspectRatio: false,
                cutout: "68%",
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (context) => `${context.label}: ${new Intl.NumberFormat("vi-VN").format(context.parsed)} sản phẩm`,
                        },
                    },
                },
            },
        });
    },
};
