document.addEventListener("DOMContentLoaded", () => {
    window.DM = window.DM || {};
    DM.toast?.init?.();
    DM.confirm?.init?.();

    DM.formValidate?.initAll?.();

    const pageModule = document.body.dataset.module;
    if (pageModule && DM[pageModule]?.init) {
        DM[pageModule].init();
    }
});