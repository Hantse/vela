// SPDX-License-Identifier: GPL-3.0-only
window.velaShowPublishingDialog = dialog => {
    if (!dialog.isConnected || dialog.open) return;
    dialog.addEventListener("cancel", event => {
        event.preventDefault();
        dialog.querySelector(".publish-close")?.click();
    });
    dialog.showModal();
};
