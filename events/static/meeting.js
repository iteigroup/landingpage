document.addEventListener("DOMContentLoaded", () => {
    const meeting = document.querySelector("#id_meeting");
    const platform = document.querySelector("#id_platform");
    if (!meeting || !platform) return;

    const warning = document.createElement("div");
    warning.setAttribute("role", "status");
    warning.style.cssText = "color:#c62828;color:light-dark(#b42318,#ff928c);font-weight:600;margin-top:6px;overflow-wrap:anywhere";
    meeting.parentElement.after(warning);

    function updateWarning() {
        warning.textContent = "";
        if (!platform.value || !meeting.value.trim()) return;
        let host;
        try {
            host = new URL(meeting.value.trim()).hostname.toLowerCase();
        } catch {
            return;
        }
        const standard = platform.value === "Zoom"
            ? ["zoom.us", "zoom.com"].some(domain => host === domain || host.endsWith("." + domain))
            : host === "meet.google.com";
        if (host && !standard) {
            warning.textContent = `Cảnh báo: ${host} nằm ngoài tên miền thông thường của ${platform.value}. Hãy kiểm tra liên kết trước khi xuất bản. Bạn vẫn có thể lưu.`;
        }
    }

    meeting.addEventListener("input", updateWarning);
    platform.addEventListener("change", updateWarning);
    updateWarning();
});
