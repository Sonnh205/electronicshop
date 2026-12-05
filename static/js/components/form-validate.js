window.DM = window.DM || {};

DM.formValidate = {
    initAll() {
        document.querySelectorAll("form[data-validate]").forEach((form) => {
            form.addEventListener("submit", (e) => this.check(e, form));
        });
    },
    check(e, form) {
        let firstInvalid = null;
        form.querySelectorAll("input, select, textarea").forEach((field) => {
            field.classList.remove("is-invalid");
            const label = field.dataset.label || field.name;
            let err = "";

            if (field.required && !field.value.trim()) {
                err = `${label} không được để trống`;
            } else if (field.minLength > 0 && field.value.length < field.minLength) {
                err = `${label} cần ít nhất ${field.minLength} ký tự`;
            } else if (field.type === "email" && field.value && !/^\S+@\S+\.\S+$/.test(field.value)) {
                err = `${label} không đúng định dạng email`;
            } else if (field.type === "number" && field.min !== "" && Number(field.value) < Number(field.min)) {
                err = `${label} phải >= ${field.min}`;
            } else if (field.pattern && field.value && !new RegExp("^" + field.pattern + "$").test(field.value)) {
                err = `${label} không đúng định dạng`;
            }

            if (err) {
                field.classList.add("is-invalid");
                this.showError(field, err);
                if (!firstInvalid) firstInvalid = field;
            }
        });

        // ⬇ Kiểm tra xác nhận mật khẩu ⬇
        const pwd = form.querySelector("input[name='password']");
        const confirm = form.querySelector("input[name='confirm_password']");
        if (pwd && confirm && pwd.value !== confirm.value) {
            confirm.classList.add("is-invalid");
            this.showError(confirm, "Mật khẩu xác nhận không khớp");
            if (!firstInvalid) firstInvalid = confirm;
        }

        if (firstInvalid) {
            e.preventDefault();
            firstInvalid.focus();
        }
    },
    showError(field, msg) {
        const old = field.parentElement.querySelector(".invalid-feedback");
        if (old) old.remove();
        const div = document.createElement("div");
        div.className = "invalid-feedback d-block";
        div.textContent = msg;
        field.parentElement.appendChild(div);
    },
};