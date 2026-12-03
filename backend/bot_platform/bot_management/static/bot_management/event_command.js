document.addEventListener("DOMContentLoaded", () => {
    const type = document.getElementById("id_type");
    const command = document.getElementById("id_name");
    const commandRow = command?.closest("[data-event-command], .form-row");
    if (!type || !commandRow) {
        return;
    }

    function updateCommandField() {
        const isCommand = type.value === "command";
        commandRow.hidden = !isCommand;
        command.disabled = !isCommand;
        command.required = isCommand;
    }

    type.addEventListener("change", updateCommandField);
    updateCommandField();
});
