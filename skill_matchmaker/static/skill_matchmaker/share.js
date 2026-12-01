// Share buttons: copy the post's link and say so next to the button
document.addEventListener("click", async (event) => {
    const button = event.target.closest(".share-button");
    if (!button) return;

    const status = button.parentElement.querySelector(".share-status");
    try {
        await copyText(button.dataset.shareUrl);
        status.textContent = "Link copied";
    } catch {
        status.textContent = "Couldn't copy the link";
    }
    clearTimeout(button.statusTimer);
    button.statusTimer = setTimeout(() => {
        status.textContent = "";
    }, 3000);
});

async function copyText(text) {
    // The Clipboard API only works on https or localhost
    if (navigator.clipboard && window.isSecureContext) {
        return navigator.clipboard.writeText(text);
    }
    // Fallback for plain http, e.g. opening the dev server from another device
    const field = document.createElement("textarea");
    field.value = text;
    field.setAttribute("readonly", "");
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    if (!copied) throw new Error("Copy failed");
}