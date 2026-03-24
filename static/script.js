/* ═══════════════════════════════════════════════
   TravelStop – Main Script
   Leaflet.js + OpenStreetMap + Flask API
═══════════════════════════════════════════════ */

let map, activeFilters = new Set(['washroom','food','rest_stop']);
let allPlaces = [], allStops = [];
let markerLayers = { stop: [], washroom: [], food: [], rest_stop: [] };
let feedbackPlaceId = null, feedbackRating = 0;

// ── Icon helpers ─────────────────────────────────
const ICONS = {
  stop:      { emoji: '🚌', color: '#f5a623' },
  washroom:  { emoji: '🚻', color: '#60a5fa' },
  food:      { emoji: '🍽', color: '#34d399' },
  rest_stop: { emoji: '🛑', color: '#f5a623' },
};

function makeIcon(type) {
  const cfg = ICONS[type] || ICONS.stop;
  return L.divIcon({
    html: `<div style="
      background:${cfg.color};
      width:32px;height:32px;
      border-radius:50% 50% 50% 0;
      transform:rotate(-45deg);
      display:flex;align-items:center;justify-content:center;
      box-shadow:0 3px 10px rgba(0,0,0,.4);
      border:2px solid rgba(255,255,255,.3);
    "><span style="transform:rotate(45deg);font-size:14px">${cfg.emoji}</span></div>`,
    iconSize: [32,32],
    iconAnchor: [16,32],
    className: ''
  });
}

// ── Map init ──────────────────────────────────────
function initMap(containerId) {
  map = L.map(containerId, { zoomControl: true }).setView([21.25, 81.63], 7);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors',
    maxZoom: 18
  }).addTo(map);
  return map;
}

// ── Add markers ───────────────────────────────────
function addStopMarker(stop) {
  const m = L.marker([stop.latitude, stop.longitude], { icon: makeIcon('stop') })
    .addTo(map)
    .bindPopup(`<b>${stop.stop_name}</b><br><small>Bus Stop</small>`);
  markerLayers.stop.push(m);
}

function addPlaceMarker(place) {
  const m = L.marker([place.latitude, place.longitude], { icon: makeIcon(place.type) })
    .addTo(map)
    .bindPopup(`
      <b>${place.name}</b><br>
      <small>${place.type.replace('_',' ')}</small><br>
      Rating: ${place.rating} ⭐
    `);
  (markerLayers[place.type] = markerLayers[place.type] || []).push(m);
}

function clearMarkers() {
  Object.values(markerLayers).forEach(arr => arr.forEach(m => map.removeLayer(m)));
  markerLayers = { stop: [], washroom: [], food: [], rest_stop: [] };
}

// ── Draw route polyline ───────────────────────────
function drawRoute(stops) {
  const coords = stops.map(s => [s.latitude, s.longitude]);
  L.polyline(coords, {
    color: '#f5a623',
    weight: 4,
    opacity: .7,
    dashArray: '10,6'
  }).addTo(map);
  if (coords.length) map.fitBounds(coords, { padding: [50,50] });
}

// ── Route strip ───────────────────────────────────
function buildRouteStrip(stops) {
  const strip = document.getElementById('route-strip');
  strip.innerHTML = '';
  stops.forEach((s, i) => {
    const dot = document.createElement('div');
    dot.className = 'stop-dot';
    dot.innerHTML = `<div class="dot"></div><div class="stop-name">${s.stop_name}</div>`;
    strip.appendChild(dot);
    if (i < stops.length - 1) {
      const line = document.createElement('div');
      line.className = 'stop-line';
      strip.appendChild(line);
    }
  });
}

// ── Place cards ───────────────────────────────────
function buildCards(places) {
  const grid = document.getElementById('cards-grid');
  grid.innerHTML = '';
  const visible = places.filter(p => activeFilters.has(p.type));
  if (!visible.length) {
    grid.innerHTML = '<p style="color:var(--muted);font-size:.9rem">No places match the selected filters.</p>';
    return;
  }
  visible.forEach(p => {
    const stars = '⭐'.repeat(Math.round(p.rating)) || '—';
    const card = document.createElement('div');
    card.className = 'place-card';
    card.innerHTML = `
      <div class="card-type type-${p.type}">${p.type.replace('_',' ')}</div>
      <div class="card-name">${p.name}</div>
      <div class="card-rating">${stars}<span>${p.rating}/5</span></div>
      <button class="btn-feedback" onclick="openFeedback(${p.id})">Leave Feedback</button>
    `;
    grid.appendChild(card);
  });
}

// ── Filters ───────────────────────────────────────
function setupFilters() {
  document.querySelectorAll('.filter-btn').forEach(btn => {
    const type = btn.dataset.type;
    btn.classList.add('on');
    btn.addEventListener('click', () => {
      if (activeFilters.has(type)) {
        activeFilters.delete(type);
        btn.classList.remove('on');
        markerLayers[type]?.forEach(m => map.removeLayer(m));
      } else {
        activeFilters.add(type);
        btn.classList.add('on');
        markerLayers[type]?.forEach(m => m.addTo(map));
      }
      buildCards(allPlaces);
    });
  });
}

// ── Show result section ───────────────────────────
function showResults(title) {
  const sec = document.getElementById('result-section');
  sec.style.display = 'block';
  document.getElementById('result-title').textContent = title;
  sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ── Toast ─────────────────────────────────────────
function showToast(msg, type='success') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = `toast ${type} show`;
  setTimeout(() => t.classList.remove('show'), 3000);
}

// ── Search handlers ───────────────────────────────
async function doRouteSearch() {
  const from = document.getElementById('from-city').value.trim();
  const to   = document.getElementById('to-city').value.trim();
  if (!from || !to) return showToast('Please enter both cities.', 'error');
  const res  = await fetch(`/api/route-search?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`);
  const data = await res.json();
  if (data.error) return showToast(data.error, 'error');
  clearMarkers();
  if (!map) initMap('map');
  allStops  = data.stops;
  allPlaces = data.places;
  drawRoute(data.stops);
  data.stops.forEach(addStopMarker);
  data.places.forEach(addPlaceMarker);
  buildRouteStrip(data.stops);
  buildCards(data.places);
  showResults(`${data.bus.source} → ${data.bus.destination} (${data.bus.bus_number})`);
}

async function doBusSearch() {
  const num = document.getElementById('bus-number').value.trim();
  if (!num) return showToast('Enter a bus number.', 'error');
  const res  = await fetch(`/api/bus-search?bus_number=${encodeURIComponent(num)}`);
  const data = await res.json();
  if (data.error) return showToast(data.error, 'error');
  clearMarkers();
  if (!map) initMap('map');
  allStops  = data.stops;
  data.stops.forEach(addStopMarker);
  drawRoute(data.stops);
  buildRouteStrip(data.stops);
  document.getElementById('cards-grid').innerHTML = '';
  showResults(`Bus ${data.bus.bus_number} – ${data.bus.source} to ${data.bus.destination}`);
}

async function doStopSearch() {
  const stop = document.getElementById('stop-name').value.trim();
  if (!stop) return showToast('Enter a stop name.', 'error');
  const res  = await fetch(`/api/stop-search?stop=${encodeURIComponent(stop)}`);
  const data = await res.json();
  if (data.error) return showToast(data.error, 'error');
  clearMarkers();
  if (!map) initMap('map');
  allPlaces = data.places;
  addStopMarker(data.stop);
  data.places.forEach(addPlaceMarker);
  map.setView([data.stop.latitude, data.stop.longitude], 13);
  buildRouteStrip([data.stop]);
  buildCards(data.places);
  showResults(`Stop: ${data.stop.stop_name}`);
}

async function doNearby() {
  if (!navigator.geolocation) return showToast('Geolocation not supported.', 'error');
  showToast('Detecting your location...', 'success');
  navigator.geolocation.getCurrentPosition(async pos => {
    const lat = pos.coords.latitude, lng = pos.coords.longitude;
    const res  = await fetch(`/api/nearby?lat=${lat}&lng=${lng}`);
    const data = await res.json();
    clearMarkers();
    if (!map) initMap('map');
    allPlaces = data.places;
    map.setView([lat, lng], 13);
    L.marker([lat, lng], { icon: makeIcon('stop') })
      .addTo(map)
      .bindPopup('<b>Your Location</b>')
      .openPopup();
    data.places.forEach(addPlaceMarker);
    buildCards(data.places);
    showResults('Nearby Facilities');
  }, () => showToast('Could not get location.', 'error'));
}

// ── Feedback modal ────────────────────────────────
function openFeedback(placeId) {
  feedbackPlaceId = placeId;
  feedbackRating  = 0;
  document.getElementById('feedback-comment').value = '';
  document.querySelectorAll('.star-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('feedback-modal').classList.add('open');
}

function closeFeedback() {
  document.getElementById('feedback-modal').classList.remove('open');
}

function setRating(r) {
  feedbackRating = r;
  document.querySelectorAll('.star-btn').forEach((b, i) => {
    b.classList.toggle('active', i < r);
  });
}

async function submitFeedback() {
  const comment = document.getElementById('feedback-comment').value.trim();
  if (!feedbackRating) return showToast('Please select a rating.', 'error');
  const res = await fetch('/api/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ place_id: feedbackPlaceId, comment, rating: feedbackRating })
  });
  const data = await res.json();
  if (data.error) return showToast(data.error, 'error');
  closeFeedback();
  showToast('Feedback submitted. Thank you!');
}

// ── Tab switcher ──────────────────────────────────
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.search-form').forEach(f => f.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');
  });
});

// ── Init ──────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  const mapEl = document.getElementById('map');
  if (mapEl) setupFilters();
});
