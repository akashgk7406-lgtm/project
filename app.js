"use strict";
var $ = function (id) { return document.getElementById(id); };
var coords = null;

function setStatus(t) { $("status").textContent = t; }

function el(tag, text, cls) {
  var e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function fillList(id, items) {
  var ul = $(id); ul.innerHTML = "";
  items.forEach(function (t) { ul.appendChild(el("li", t)); });
}

function renderEmergency(list) {
  var ul = $("emergency"); ul.innerHTML = "";
  list.forEach(function (c) {
    var li = el("li"); li.appendChild(el("div", c.name));
    var a = el("a", c.number); a.href = "tel:" + c.number;
    li.appendChild(a); ul.appendChild(li);
  });
}

function loadEmergency() {
  fetch("/api/emergency").then(function (r) { return r.json(); })
    .then(renderEmergency)
    .catch(function () {
      renderEmergency([{ name: "Police", number: "100" }, { name: "Women Helpline", number: "1091" }]);
    });
}

function weatherFromCode(code, temp) {
  if (code >= 95) return "thunderstorm";
  if (code === 65 || code === 67 || code === 82 || code === 75) return "heavy_rain";
  if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) return "rain";
  if (code === 45 || code === 48) return "fog";
  if (code >= 71 && code <= 77) return "winter";
  if (temp !== null && temp <= 10) return "winter";
  if (temp !== null && temp >= 40) return "heatwave";
  return code >= 1 ? "cloudy" : "clear";
}

function useLocation() {
  if (!navigator.geolocation) { setStatus("Geolocation not supported. Choose weather manually."); return; }
  setStatus("Getting your location...");
  navigator.geolocation.getCurrentPosition(function (p) {
    coords = { lat: p.coords.latitude, lon: p.coords.longitude };
    $("hour").value = new Date().getHours();
    var url = "https://api.open-meteo.com/v1/forecast?latitude=" + coords.lat +
      "&longitude=" + coords.lon + "&current=temperature_2m,weather_code";
    fetch(url).then(function (r) { return r.json(); }).then(function (j) {
      var c = j.current || {};
      $("weather").value = weatherFromCode(c.weather_code || 0, typeof c.temperature_2m === "number" ? c.temperature_2m : null);
      setStatus("Location and live weather loaded.");
    }).catch(function () { setStatus("Location found, but weather lookup failed. Choose weather manually."); });
  }, function () { setStatus("Location denied. Choose weather manually."); }, { timeout: 10000 });
}

function distKm(a, b, c, d) {
  var R = 6371, rad = Math.PI / 180;
  var x = Math.sin((c - a) * rad / 2), y = Math.sin((d - b) * rad / 2);
  var h = x * x + Math.cos(a * rad) * Math.cos(c * rad) * y * y;
  return 2 * R * Math.asin(Math.sqrt(h));
}

function loadPlaces() {
  var ul = $("places"); ul.innerHTML = "";
  if (!coords) {
    ul.appendChild(el("li", "Tap 'Use my location' to find nearby police stations, hospitals and pharmacies."));
    return;
  }
  ul.appendChild(el("li", "Searching nearby..."));
  var q = "[out:json][timeout:15];(node[amenity~'police|hospital|pharmacy'](around:2000," +
    coords.lat + "," + coords.lon + "););out 30;";
  fetch("https://overpass-api.de/api/interpreter", { method: "POST", body: "data=" + encodeURIComponent(q),
    headers: { "Content-Type": "application/x-www-form-urlencoded" } })
    .then(function (r) { return r.json(); }).then(function (j) {
      var items = (j.elements || []).map(function (n) {
        return { name: (n.tags && n.tags.name) || (n.tags.amenity + " (unnamed)"), type: n.tags.amenity,
          lat: n.lat, lon: n.lon, d: distKm(coords.lat, coords.lon, n.lat, n.lon) };
      }).sort(function (a, b) { return a.d - b.d; }).slice(0, 6);
      ul.innerHTML = "";
      if (!items.length) { ul.appendChild(el("li", "Nothing found within 2 km. Move toward a main road or call 100.")); return; }
      items.forEach(function (it) {
        var li = el("li", it.name + " - " + it.type + " - " + it.d.toFixed(2) + " km  ");
        var a = el("a", "Walking route");
        a.target = "_blank"; a.rel = "noopener";
        a.href = "https://www.google.com/maps/dir/?api=1&travelmode=walking&origin=" + coords.lat + "," +
          coords.lon + "&destination=" + it.lat + "," + it.lon;
        li.appendChild(a); ul.appendChild(li);
      });
    }).catch(function () {
      ul.innerHTML = "";
      ul.appendChild(el("li", "Could not load nearby places (offline?). Head to a busy, well-lit main road and call 100."));
    });
}

function show(r) {
  $("result").classList.remove("hidden");
  var b = $("badge"); b.textContent = r.level + " (" + r.score + "/100)"; b.className = "badge " + r.level;
  $("hint").textContent = r.hint;
  $("day").textContent = r.day_level + " (" + r.day_score + "/100)";
  $("night").textContent = r.night_level + " (" + r.night_score + "/100)";
  fillList("reasons", r.reasons); fillList("tips", r.tips);
  renderEmergency(r.emergency);
  $("alt").classList.toggle("hidden", !r.show_alternatives);
  if (r.show_alternatives) loadPlaces();
  $("result").scrollIntoView({ behavior: "smooth" });
}

$("form").addEventListener("submit", function (e) {
  e.preventDefault();
  var body = { place: $("place").value, hour: parseInt($("hour").value, 10), weather: $("weather").value,
    crowd: $("crowd").value, lighting: $("lighting").value, cctv: $("cctv").checked, patrol: $("patrol").checked };
  fetch("/api/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Error"); return j; }); })
    .then(show).catch(function (err) { setStatus("Error: " + err.message); });
});
$("locBtn").addEventListener("click", useLocation);
$("hour").value = new Date().getHours();
loadEmergency();
