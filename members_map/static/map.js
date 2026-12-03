(function () {
  "use strict";

  const pins = JSON.parse(document.getElementById("pins").textContent);
  const map = L.map("map", { worldCopyJump: true }).setView([20, 0], 3);

  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);

  const cluster = L.markerClusterGroup({ maxClusterRadius: 40 });
  for (const pin of pins) {
    const marker = L.marker([pin.lat, pin.lng]);
    if (pin.name) {
      const label = document.createElement("span");
      label.textContent = pin.name;
      marker.bindTooltip(label);
    }
    cluster.addLayer(marker);
  }
  map.addLayer(cluster);
})();

(function () {
  "use strict";

  const button = document.getElementById("use-my-location");
  const form = document.getElementById("add-form");
  const status = document.getElementById("geo-status");
  if (!navigator.geolocation) return;
  button.hidden = false;

  // About 1 km: enough for the server to find your town, which it then
  // stores at about 10 km
  function round(value) {
    return Math.round(value * 100) / 100;
  }

  function showStatus(message) {
    status.textContent = message;
    status.hidden = false;
  }

  button.addEventListener("click", () => {
    button.disabled = true;
    showStatus("Finding your location…");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        form.elements.lat.value = round(position.coords.latitude);
        form.elements.lng.value = round(position.coords.longitude);
        showStatus("Adding your approximate location…");
        form.submit();
      },
      () => {
        button.disabled = false;
        showStatus(
          "We couldn't get your location. Please type your city instead.",
        );
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 },
    );
  });
})();

(function () {
  "use strict";

  const dialog = document.getElementById("privacy");
  document
    .getElementById("privacy-open")
    .addEventListener("click", () => dialog.showModal());
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
})();
