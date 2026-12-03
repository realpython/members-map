(function () {
  "use strict";

  const search = document.getElementById("filter");
  const flagFilter = document.getElementById("flag-filter");
  const selectAll = document.getElementById("select-all");
  const bulkForm = document.getElementById("bulk-delete");
  const bulkButton = bulkForm.querySelector("button");
  const rows = [...document.querySelectorAll("tbody tr")];
  const checkbox = (row) => row.querySelector("input[name=id]");

  function matches(row) {
    const query = search.value.trim().toLowerCase();
    const flag = flagFilter.value;
    const flags = row.dataset.flags ? row.dataset.flags.split("|") : [];
    if (query && !row.dataset.search.includes(query)) return false;
    if (flag === "flagged") return flags.length > 0;
    return !flag || flags.includes(flag);
  }

  function selected() {
    return rows.filter((row) => !row.hidden && checkbox(row).checked);
  }

  function update() {
    const count = selected().length;
    bulkButton.disabled = count === 0;
    bulkButton.textContent = count
      ? `Delete ${count} selected`
      : "Delete selected";
  }

  function applyFilters() {
    for (const row of rows) {
      row.hidden = !matches(row);
      if (row.hidden) checkbox(row).checked = false;
    }
    selectAll.checked = false;
    update();
  }

  search.addEventListener("input", applyFilters);
  flagFilter.addEventListener("change", applyFilters);
  selectAll.addEventListener("change", () => {
    for (const row of rows) {
      if (!row.hidden) checkbox(row).checked = selectAll.checked;
    }
    update();
  });
  document.querySelector("tbody").addEventListener("change", update);

  bulkForm.addEventListener("submit", (event) => {
    const count = selected().length;
    const noun = count === 1 ? "pin" : "pins";
    if (!window.confirm(`Delete ${count} ${noun}? This can't be undone.`)) {
      event.preventDefault();
    }
  });
})();
