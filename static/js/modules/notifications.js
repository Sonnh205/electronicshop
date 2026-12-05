document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.getElementById("dm-notification-toggle");
    const countElement = document.getElementById("dm-notification-count");
    const listElement = document.getElementById("dm-notification-list");
    const markAllButton = document.getElementById("dm-notification-mark-all");

    if (!toggle || !countElement || !listElement) return;

    const apiUrl = toggle.dataset.apiUrl;
    const categoryIcons = {
        task: "bi-kanban",
        order: "bi-box-seam",
        shipping: "bi-truck",
        promotion: "bi-tag",
        voucher: "bi-ticket-perforated",
    };

    const setUnreadCount = (count) => {
        countElement.hidden = count < 1;
        countElement.textContent = count > 99 ? "99+" : String(count);
        markAllButton.hidden = count < 1;
    };

    const renderNotifications = (notifications) => {
        listElement.replaceChildren();
        if (!notifications.length) {
            const empty = document.createElement("p");
            empty.className = "dm-notification-menu__empty";
            empty.textContent = "Chưa có thông báo mới.";
            listElement.append(empty);
            return;
        }

        notifications.forEach((notification) => {
            const link = document.createElement("a");
            const target = notification.target_url || "/";
            link.href = target.startsWith("/") && !target.startsWith("//") ? target : "/";
            link.className = `dm-notification-entry${notification.read_at ? "" : " is-unread"}`;
            link.dataset.notificationId = notification.id;

            const icon = document.createElement("span");
            icon.className = "dm-notification-entry__icon";
            const iconElement = document.createElement("i");
            iconElement.className = `bi ${categoryIcons[notification.category] || "bi-bell"}`;
            iconElement.setAttribute("aria-hidden", "true");
            icon.append(iconElement);

            const copy = document.createElement("span");
            copy.className = "dm-notification-entry__copy";
            const title = document.createElement("strong");
            title.textContent = notification.title;
            const message = document.createElement("span");
            message.textContent = notification.message;
            const createdAt = document.createElement("small");
            const date = new Date(notification.created_at);
            createdAt.textContent = Number.isNaN(date.getTime())
                ? ""
                : date.toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });
            copy.append(title, message, createdAt);
            link.append(icon, copy);
            listElement.append(link);
        });
    };

    const loadNotifications = async () => {
        const response = await fetch(apiUrl, {
            headers: { Accept: "application/json" },
            credentials: "same-origin",
        });
        if (!response.ok) throw new Error(`Tải thông báo thất bại (${response.status})`);
        const result = await response.json();
        setUnreadCount(result.unread_count);
        renderNotifications(result.notifications);
    };

    const showLoadError = (error) => {
        console.error(error);
        listElement.replaceChildren();
        const message = document.createElement("p");
        message.className = "dm-notification-menu__empty";
        message.textContent = "Không tải được thông báo. Vui lòng thử lại.";
        listElement.append(message);
    };

    loadNotifications().catch(showLoadError);
    window.setInterval(() => {
        if (!document.hidden) loadNotifications().catch(showLoadError);
    }, 30000);

    listElement.addEventListener("click", (event) => {
        const link = event.target.closest("[data-notification-id]");
        if (!link || !link.classList.contains("is-unread")) return;
        fetch(`/notifications/${encodeURIComponent(link.dataset.notificationId)}/read`, {
            method: "POST",
            headers: { "X-Requested-With": "XMLHttpRequest" },
            credentials: "same-origin",
            keepalive: true,
        }).catch(showLoadError);
    });

    markAllButton.addEventListener("click", async () => {
        markAllButton.disabled = true;
        try {
            const response = await fetch("/notifications/read-all", {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" },
                credentials: "same-origin",
            });
            if (!response.ok) throw new Error(`Đánh dấu thông báo thất bại (${response.status})`);
            await loadNotifications();
        } catch (error) {
            showLoadError(error);
        } finally {
            markAllButton.disabled = false;
        }
    });
});
