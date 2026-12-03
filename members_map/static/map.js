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
