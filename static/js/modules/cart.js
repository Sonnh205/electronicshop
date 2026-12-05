window.DM = window.DM || {};

DM.cart = {
    init() {
        document.querySelectorAll("form[data-add-cart]").forEach((form) => {
            form.addEventListener("submit", async (e) => {
                e.preventDefault();
                const variantId = form.dataset.variantId;
                const qtyInput = form.querySelector("input[name='qty']");
                const qty = qtyInput ? qtyInput.value : 1;
                const res = await DM.utils.postJSON(`/cart/api/add/${variantId}`, { qty: Number(qty) });
                if (res.ok) {
                    DM.toast.success("Đã thêm vào giỏ hàng");
                    this.updateCartBadge(res.data?.cart_count);
                } else {
                    DM.toast.error(res.data?.message || "Không thể thêm vào giỏ");
                }
            });
        });

        document.querySelectorAll("[data-cart-remove]").forEach((btn) => {
            btn.addEventListener("click", async () => {
                const ok = await DM.confirm.ask("Xóa sản phẩm khỏi giỏ?", "Xóa", "btn-danger");
                if (!ok) return;
                const res = await DM.utils.postJSON(`/cart/api/remove/${btn.dataset.cartRemove}`);
                if (res.ok) {
                    btn.closest("tr")?.remove();
                    DM.toast.success("Đã xóa");
                    this.updateCartBadge(res.data?.cart_count);
                    setTimeout(() => window.location.reload(), 400);
                }
            });
        });
    },
    updateCartBadge(count) {
        if (count == null) return;
        const el = document.querySelector("[data-cart-count]");
        if (!el) return;
        el.textContent = count;
        el.style.display = count > 0 ? "" : "none";
    },
};