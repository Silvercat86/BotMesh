document.addEventListener("DOMContentLoaded", () => {
    const plugin = document.getElementById("id_plugin");
    const handler = document.getElementById("id_handler");
    const description = document.getElementById("event-handler-description");
    const optionsData = document.getElementById("event-handler-options");
    if (!plugin || !handler || !description || !optionsData) {
        return;
    }

    const optionsByPlugin = JSON.parse(optionsData.textContent);

    function updateDescription() {
        const options = optionsByPlugin[plugin.value] ?? [];
        const selected = options.find(option => option.value === handler.value);
        description.textContent = selected?.description ?? "";
        description.hidden = !description.textContent;
    }

    plugin.addEventListener("change", () => {
        const options = optionsByPlugin[plugin.value] ?? [];
        handler.replaceChildren(new Option("Выберите функцию", ""));
        for (const option of options) {
            handler.add(new Option(option.title, option.value));
        }
        updateDescription();
    });

    handler.addEventListener("change", updateDescription);
    updateDescription();
});
