// Wep tour: 360 walkthrough (Photo Sphere Viewer), dollhouse (pre-rendered Cycles orbit) and floor plan, from data/tour.json.
import { Viewer } from "@photo-sphere-viewer/core";
import { VirtualTourPlugin } from "@photo-sphere-viewer/virtual-tour-plugin";
import { MarkersPlugin } from "@photo-sphere-viewer/markers-plugin";

const tour = await (await fetch("data/tour.json", { cache: "no-cache" })).json();
const plan = await (await fetch("media/floorplan.json", { cache: "no-cache" })).json();
const byId = Object.fromEntries(tour.nodes.map((n) => [n.id, n]));
// tour.html#s_couloir opens on that room (doors from the building tour land inside the flat)
const startAt = decodeURIComponent(location.hash.slice(1));
if (byId[startAt]) tour.start = startAt;
document.getElementById("title").textContent = tour.name;
if (tour.exit) { // flats: way back out to the building walk
  const x = Object.assign(document.createElement("a"), { className: "back exit", href: tour.exit.href, textContent: "↩ " + tour.exit.name });
  document.querySelector(".back")?.before(x);
}
const roomLabel = document.getElementById("room");

// phones with a small WebGL texture limit get the 2048 px panos
const gl = document.createElement("canvas").getContext("webgl");
// phones: 2K panoramas (a quarter of the pixels) keep memory low and every step fast
const phone = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 900;
const small = phone || !gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096;

// embedded in the website hero: no header, and the page keeps scrolling (zoom needs ctrl/cmd + wheel)
const embed = new URLSearchParams(location.search).has("embed");
document.body.classList.toggle("embed", embed);

// ---- walk ----
// the field of view is vertical: on a portrait phone 90° shows only a ~50° wide slice, so you swipe and swipe and never
// see the room. Widen it until about 75° shows across the screen (90° on landscape and desktop).
const fovFor = () => {
  const aspect = innerWidth / innerHeight;
  if (aspect >= 1) return 90;
  const v = 2 * Math.atan(Math.tan((75 / 2) * Math.PI / 180) / aspect) * 180 / Math.PI;
  return Math.min(120, Math.max(90, v));
};
const touch = matchMedia("(pointer: coarse)").matches;
const viewer = new Viewer({
  mousewheelCtrlKey: embed,
  container: "walk",
  navbar: false, // our own mode buttons sit bottom-left; zoom stays on scroll/pinch
  defaultZoomLvl: 0,
  defaultYaw: byId[tour.start].yaw ?? 0, // older tour.json files have no yaw
  maxFov: fovFor(),
  // a flick on a phone glided on for half a turn: a short glide keeps it smooth but stops where you aim
  moveInertia: touch ? 0.45 : 0.8,
  touchmoveTwoFingers: false,
  plugins: [
    MarkersPlugin,
    [VirtualTourPlugin, {
      positionMode: "manual",
      renderMode: "3d",
      startNodeId: tour.start,
      // no fixed arrows: you move by clicking anywhere (see below), like Matterport
      nodes: tour.nodes.map((n) => ({
        id: n.id,
        name: n.name,
        caption: n.name,
        panorama: small ? n.panorama_small : n.panorama,
        links: [],
      })),
      transitionOptions: { showLoader: false, rotation: false, speed: 600, effect: "fade" }, // quick fade; moveTo keeps your view direction
    }],
  ],
});
// turning the phone: keep the same comfortable width
addEventListener("resize", () => { const f = fovFor(); if (f !== viewer.config.maxFov) { viewer.setOption("maxFov", f); viewer.zoom(0); } });
// tell the website the first room is on screen, so it can swap its poster for the live tour
if (embed) viewer.addEventListener("ready", () => parent.postMessage("tour-ready", "*"), { once: true });
const vt = viewer.getPlugin(VirtualTourPlugin);
const markers = viewer.getPlugin(MarkersPlugin);
const EYE = 1.6;
let current = byId[tour.start];
// download the rooms you can walk into next while you look around, so every move fades in with no wait
const warm = new Set();
function preloadNext(node) {
  for (const l of node.links ?? []) {
    const n = byId[l.nodeId];
    const url = n && (small ? n.panorama_small : n.panorama);
    if (url && !warm.has(url)) { warm.add(url); new Image().src = url; }
  }
}
preloadNext(current);
vt.addEventListener("node-changed", ({ node }) => preloadNext(byId[node.id]));

// walls at floor level, door gaps open: a move may not cross one
function crosses(p, q, [ax, ay, bx, by]) {
  const d = (q[0] - p[0]) * (by - ay) - (q[1] - p[1]) * (bx - ax);
  if (Math.abs(d) < 1e-9) return false;
  const t = ((ax - p[0]) * (by - ay) - (ay - p[1]) * (bx - ax)) / d;
  const u = ((ax - p[0]) * (q[1] - p[1]) - (ay - p[1]) * (q[0] - p[0])) / d;
  return t > 1e-6 && t < 1 - 1e-6 && u >= 0 && u <= 1;
}
const visible = (a, b) => !tour.blockers.some((w) => crosses(a.plan_xy, b.plan_xy, w));
const yawTo = (a, b) => Math.atan2(b.plan_xy[0] - a.plan_xy[0], b.plan_xy[1] - a.plan_xy[1]);
const dist = (a, b) => Math.hypot(b.plan_xy[0] - a.plan_xy[0], b.plan_xy[1] - a.plan_xy[1]);
const angleGap = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));

// floor dots: one at the doorway of every room you can walk to (from tour.json links), plus any spot in plain sight
let doors = []; // {id, yaw, half}: a click within half (radians) of a dot's direction goes through that doorway
const exits = {}; // dot id -> page of another tour (building <-> flats)
function addDot(id, xy, name, { atSpot = false, stairs = null } = {}) {
  // a dot on the spot you land on sits exactly there; a doorway dot sits 0.35 m through the opening so it shows in it
  const dx = xy[0] - current.plan_xy[0], dy = xy[1] - current.plan_xy[1], d0 = Math.hypot(dx, dy) || 1;
  const d = atSpot ? Math.max(0.6, d0) : Math.max(0.6, d0 + 0.35);
  const yaw = Math.atan2(dx, dy);
  const size = Math.max(44, Math.min(96, 150 / d));
  // click zone: the doorway (~0.9 m) or the spot's own floor circle (~0.6 m), plus a margin
  doors.push({ id, yaw, half: Math.max(0.12, Math.atan2(atSpot ? 0.4 : 0.55, d0)) });
  // stairs get an arrow up (on the third step) or down instead of the floor ring
  // a spot on a higher floor (the hall is 0.8 m above the street) sits that much closer to eye height
  const lift = (stairs === "up" ? 0.5 : 0) + (byId[id]?.floor ?? current.floor ?? 0) - (current.floor ?? 0);
  markers.addMarker({
    id,
    position: { yaw, pitch: -Math.atan2(EYE - lift, d) },
    html: stairs ? `<span class="spot stairs" aria-label="${stairs === "up" ? "Monter" : "Descendre"}">${stairs === "up" ? "↑" : "↓"}</span>`
      : '<span class="spot"></span>',
    size: stairs ? { width: 58, height: 58 } : { width: size, height: size * 0.45 },
    anchor: "center center",
    tooltip: { content: stairs ? `${stairs === "up" ? "Monter" : "Descendre"} · ${name}` : name, position: "top center" },
  });
}

// stairs: one long arrow drawn on the steps, from the first step to the top of the flight (path = [x, y, z] in plan
// metres, z above this floor), so it reads as "walk up / down here"; clicking it takes the stairs
const toSphere = ([x, y, z]) => {
  const dx = x - current.plan_xy[0], dy = y - current.plan_xy[1];
  return [Math.atan2(dx, dy), Math.atan2(z - EYE, Math.hypot(dx, dy))];
};
function addStairArrow(id, path, name, up) {
  const pts = [];
  for (let i = 0; i < path.length - 1; i++) {
    for (let k = 0; k < 12; k++) {
      const t = k / 12, a = path[i], b = path[i + 1];
      pts.push(a.map((v, j) => v + (b[j] - v) * t));
    }
  }
  const [p, q] = [path[path.length - 2], path[path.length - 1]];
  const L = Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]);
  const u = q.map((v, j) => (v - p[j]) / L), side = [-u[1], u[0], 0];
  const base = q.map((v, j) => v - u[j] * 0.5);
  pts.push(base);
  const head = [q, base.map((v, j) => v + side[j] * 0.34), base.map((v, j) => v - side[j] * 0.34)];
  const tip = { content: `${up ? "Monter" : "Descendre"} · ${name}`, position: "top center" };
  markers.addMarker({ id, polyline: pts.map(toSphere), tooltip: tip,
    svgStyle: { stroke: "rgba(255,255,255,0.95)", strokeWidth: "13px", strokeLinecap: "round", strokeLinejoin: "round",
                filter: "drop-shadow(0 1px 3px rgba(0,0,0,.6))", cursor: "pointer" } });
  markers.addMarker({ id: id + "#head", polygon: head.map(toSphere), tooltip: tip,
    svgStyle: { fill: "rgba(255,255,255,0.95)", stroke: "rgba(255,255,255,0.95)", strokeWidth: "4px", strokeLinejoin: "round",
                filter: "drop-shadow(0 1px 3px rgba(0,0,0,.6))", cursor: "pointer" } });
  // click zone: the whole flight
  const yaws = pts.map((pt) => toSphere(pt)[0]), mid = toSphere(pts[Math.floor(pts.length / 2)])[0];
  doors.push({ id, yaw: mid, half: Math.max(0.15, Math.max(...yaws.map((y) => angleGap(y, mid))) + 0.05) });
}

function showSpots() {
  markers.clearMarkers();
  doors = [];
  // tour.json marks which links get a floor dot (one per doorway you can walk out through) and where it sits;
  // when the room you go to is in plain sight the dot moves onto the spot itself, so it lands you exactly there
  for (const l of current.links ?? []) {
    const n = byId[l.nodeId];
    if (n && l.dot !== false) {
      const inSight = (tour.blockers ?? []).length > 0 && (n.level ?? 0) === (current.level ?? 0) && visible(current, n);
      const xy = inSight ? n.plan_xy : (l.via ?? n.plan_xy);
      const atSpot = inSight || (Math.hypot(xy[0] - n.plan_xy[0], xy[1] - n.plan_xy[1]) < 0.05);
      if (l.path) addStairArrow(n.id, l.path, n.name, l.stairs === "up");
      else addDot(n.id, xy, n.name, { atSpot, stairs: l.stairs });
    } else if (l.href) { exits["exit:" + l.href] = l.href; addDot("exit:" + l.href, l.via, l.name); }
  }
}

async function moveTo(id) {
  if (exits[id]) { location.href = exits[id]; return; }
  if (!byId[id] || byId[id] === current) return;
  const keep = viewer.getPosition();
  current = byId[id];
  await vt.setCurrentNode(id);
  viewer.rotate({ yaw: keep.yaw, pitch: keep.pitch });
}

// click anywhere: on the floor = go to the reachable spot nearest that point; above the floor = walk that way
viewer.addEventListener("click", ({ data }) => {
  if (data.rightclick || data.marker) return;
  // a click on a doorway (the floor dot, the opening or the door around it) goes through that doorway
  let hit = null, hitGap = Infinity;
  for (const d of doors) {
    const g = angleGap(d.yaw, data.yaw) / d.half;
    if (g < 1 && g < hitGap && data.pitch < 0.45) { hit = d; hitGap = g; }
  }
  if (hit) return moveTo(hit.id);
  const along = data.pitch < -0.05 ? EYE / Math.tan(-data.pitch) : 4;
  const target = [current.plan_xy[0] + along * Math.sin(data.yaw), current.plan_xy[1] + along * Math.cos(data.yaw)];
  let best = null, bestScore = Infinity;
  for (const n of tour.nodes) {
    if (n === current || dist(current, n) < 0.3 || !visible(current, n)) continue;
    if (tour.linked_only && !(current.links ?? []).some((l) => l.nodeId === n.id)) continue; // building: floors and outside stay apart
    if (angleGap(yawTo(current, n), data.yaw) > 0.7) continue;
    const score = Math.hypot(n.plan_xy[0] - target[0], n.plan_xy[1] - target[1]);
    if (score < bestScore) { best = n; bestScore = score; }
  }
  if (best) moveTo(best.id);
});
markers.addEventListener("select-marker", ({ marker }) => moveTo(marker.id.replace(/#head$/, "")));

vt.addEventListener("node-changed", ({ node }) => {
  current = byId[node.id];
  roomLabel.textContent = node.name;
  showSpots();
  document.querySelectorAll(".dot").forEach((d) => d.setAttribute("aria-current", String(d.dataset.id === node.id)));
});

// ---- floor plan ----
const img = document.getElementById("plan-img");
img.src = `media/floorplan.jpg?v=${tour.media_v?.["floorplan.jpg"] ?? ""}`;
document.querySelector(".plan-wrap").style.setProperty("--plan-ratio", plan.width / plan.height);
const dots = document.getElementById("plan-dots");
for (const n of tour.nodes.filter((n) => n.on_plan !== false)) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "dot";
  b.dataset.id = n.id;
  b.title = n.name;
  b.setAttribute("aria-label", n.name);
  b.style.left = `${((n.plan_xy[0] - plan.x0) * plan.px_per_m / plan.width) * 100}%`;
  b.style.top = `${((plan.y1 - n.plan_xy[1]) * plan.px_per_m / plan.height) * 100}%`;
  b.addEventListener("click", () => goTo(n.id));
  dots.append(b);
}

// ---- dollhouse: photoreal orbit pre-rendered in Cycles (no 10 MB model to download); drag to turn, tap a dot ----
let doll = null;
const dollV = tour.media_v?.["dollhouse.json"] ?? "";
const dollFrame = (i) => `media/doll/doll_${String(i).padStart(2, "0")}.webp?v=${dollV}`;
new Image().src = dollFrame(0);  // the first view is ready before the button is pressed
async function initDoll() {
  const meta = await (await fetch(`media/doll/dollhouse.json?v=${dollV}`)).json();
  const box = document.getElementById("doll-stage"), img = document.getElementById("doll-img");
  const pinLayer = document.getElementById("doll-pins");
  box.style.setProperty("--doll-ratio", meta.width / meta.height);
  const frames = Array.from({ length: meta.frames }, (_, i) => { const im = new Image(); im.src = dollFrame(i); return im; });
  let frame = 0;
  const pins = Object.entries(meta.pins).filter(([id]) => byId[id]).map(([id, uv]) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "dot";
    b.dataset.id = id;
    b.title = byId[id].name;
    b.setAttribute("aria-label", byId[id].name);
    b.addEventListener("click", () => goTo(id));
    pinLayer.append(b);
    return { b, uv };
  });
  function show(i) {
    frame = ((i % meta.frames) + meta.frames) % meta.frames;
    const im = frames[frame];
    if (im.complete) img.src = im.src; else im.onload = () => { if (frame === frames.indexOf(im)) img.src = im.src; };
    for (const { b, uv } of pins) { b.style.left = `${uv[frame][0] * 100}%`; b.style.top = `${uv[frame][1] * 100}%`; }
  }
  let dragX = null, dragFrame = 0;
  box.addEventListener("pointerdown", (e) => { if (e.target.closest(".dot")) return; dragX = e.clientX; dragFrame = frame; box.setPointerCapture(e.pointerId); });
  box.addEventListener("pointermove", (e) => { if (dragX !== null) show(dragFrame - Math.round((e.clientX - dragX) / 40)); });
  box.addEventListener("pointerup", () => { dragX = null; });
  addEventListener("keydown", (e) => { if (!box.closest(".view").hidden && (e.key === "ArrowLeft" || e.key === "ArrowRight")) show(frame + (e.key === "ArrowLeft" ? 1 : -1)); });
  show(0);
  return {};
}

// ---- modes ----
const views = { walk: "walk", doll: "doll", plan: "plan" };
function setMode(mode) {
  for (const [m, id] of Object.entries(views)) document.getElementById(id).hidden = m !== mode;
  document.querySelectorAll(".tools button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
  if (mode === "doll") doll ??= initDoll();
  if (mode === "walk") viewer.autoSize();
  roomLabel.hidden = mode === "doll";
}
function goTo(id) {
  setMode("walk");
  current = byId[id];
  vt.setCurrentNode(id, { rotateTo: { yaw: byId[id].yaw ?? 0, pitch: 0 }, rotation: true });
}
document.querySelectorAll(".tools button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));

// one tap per room: the tour has only the main rooms, so not every room can be walked to
const roomNav = document.getElementById("rooms");
for (const n of tour.nodes) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = n.name;
  b.dataset.id = n.id;
  b.addEventListener("click", () => goTo(n.id));
  roomNav.append(b);
}
vt.addEventListener("node-changed", ({ node }) =>
  roomNav.querySelectorAll("button").forEach((b) => {
    b.setAttribute("aria-current", String(b.dataset.id === node.id));
    // phones: the room bar scrolls; bring the room you are in into view
    if (b.dataset.id === node.id && roomNav.scrollWidth > roomNav.clientWidth)
      roomNav.scrollTo({ left: b.offsetLeft - (roomNav.clientWidth - b.offsetWidth) / 2, behavior: "smooth" });
  }));
