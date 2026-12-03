(function () {
  "use strict";

  const filter = document.getElementById("filter");
  const rows = document.querySelectorAll("tbody tr");
  filter.addEventListener("input", () => {
    const query = filter.value.trim().toLowerCase();
    for (const row of rows) {
      row.hidden = query !== "" && !row.dataset.search.includes(query);
    }
  });

  for (const form of document.querySelectorAll(".delete-form")) {
    form.addEventListener("submit", (event) => {
      const row = form.closest("tr");
      const location = row.querySelector("input[name=location]").value;
      if (!window.confirm(`Delete the pin for "${location}"?`)) {
        event.preventDefault();
      }
    });
  }
})();
