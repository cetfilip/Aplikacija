// Čuva izbor priloga kroz više otvaranja dijaloga za fajlove.
(() => {
  const form = document.querySelector("[data-media-form]");
  if (!form) return;

  const input = form.querySelector("[data-media-input]");
  const list = form.querySelector("[data-media-list]");
  const container = form.querySelector("[data-new-media]");
  const status = form.querySelector("[data-media-status]");
  const existing = [...form.querySelectorAll('input[name="remove_media"]')];
  let selected = [];

  // Ako pregledač ne podržava dodavanje fajlova, ostavlja izvorni višestruki izbor.
  try {
    new DataTransfer();
  } catch {
    status.textContent = "Izaberite više fajlova odjednom u dijalogu za izbor.";
    return;
  }

  // Broji postojeće priloge koji neće biti uklonjeni.
  function retainedCount() {
    return existing.filter((item) => !item.checked).length;
  }

  // Vraća objedinjeni izbor u polje koje se šalje serveru.
  function render() {
    const transfer = new DataTransfer();
    selected.forEach((file) => transfer.items.add(file));
    input.files = transfer.files;
    const count = retainedCount() + selected.length;
    input.required = retainedCount() === 0;
    list.replaceChildren();
    container.hidden = selected.length === 0;

    selected.forEach((file, index) => {
      const row = document.createElement("li");
      const name = document.createElement("span");
      name.textContent = file.name;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "button quiet";
      remove.textContent = "Ukloni";
      remove.setAttribute("aria-label", "Ukloni " + file.name);
      remove.addEventListener("click", () => {
        selected.splice(index, 1);
        render();
        input.focus();
      });
      row.append(name, remove);
      list.append(row);
    });

    status.textContent = `Ukupno priloga: ${count}.`;
  }

  // Dodaje nove fajlove postojećem izboru i preskače duplikate.
  input.addEventListener("change", () => {
    const incoming = [...input.files];
    for (const file of incoming) {
      const duplicate = selected.some((item) =>
        item.name === file.name && item.size === file.size && item.lastModified === file.lastModified
      );
      if (duplicate) continue;
      selected.push(file);
    }
    render();
  });

  // Usklađuje broj priloga kada se menja izbor postojećih fajlova.
  existing.forEach((item) => item.addEventListener("change", () => render()));
  render();
})();
