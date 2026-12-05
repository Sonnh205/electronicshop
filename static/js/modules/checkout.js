window.DM = window.DM || {};

DM.checkout = {
    init() {
        document.querySelectorAll("[data-digits-only]").forEach((input) => {
            input.addEventListener("input", () => {
                input.value = input.value.replace(/\D/g, "").slice(0, 10);
            });
        });
        document.querySelectorAll("input[name='payment_method']").forEach((r) => {
            r.addEventListener("change", () => this.updatePaymentBlock());
        });
        this.updatePaymentBlock();
    },
    updatePaymentBlock() {
        const method = document.querySelector("input[name='payment_method']:checked")?.value;
        document.querySelectorAll("[data-payment-block]").forEach((el) => {
            el.style.display = el.dataset.paymentBlock === method ? "" : "none";
        });
    },
};