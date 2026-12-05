window.DM = window.DM || {};

DM.confirm = {
    modalEl: null,
    init() {
        if (document.getElementById("dm-confirm-modal")) return;
        document.body.insertAdjacentHTML("beforeend", `
        <div class="modal fade" id="dm-confirm-modal" tabindex="-1">
          <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content">
              <div class="modal-header">
                <h5 class="modal-title">Xác nhận</h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
              </div>
              <div class="modal-body" id="dm-confirm-msg">Bạn có chắc không?</div>
              <div class="modal-footer">
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Hủy</button>
                <button type="button" class="btn btn-danger" id="dm-confirm-ok">Đồng ý</button>
              </div>
            </div>
          </div>
        </div>`);
        this.modalEl = new bootstrap.Modal(document.getElementById("dm-confirm-modal"));
    },
    ask(message, okText = "Đồng ý", okClass = "btn-danger") {
        return new Promise((resolve) => {
            if (!this.modalEl) this.init();
            document.getElementById("dm-confirm-msg").textContent = message;
            const okBtn = document.getElementById("dm-confirm-ok");
            okBtn.className = "btn " + okClass;
            okBtn.textContent = okText;

            const onOk = () => {
                okBtn.removeEventListener("click", onOk);
                this.modalEl.hide();
                resolve(true);
            };
            okBtn.addEventListener("click", onOk);

            const modal = document.getElementById("dm-confirm-modal");
            modal.addEventListener("hidden.bs.modal", () => resolve(false), { once: true });
            this.modalEl.show();
        });
    },
};