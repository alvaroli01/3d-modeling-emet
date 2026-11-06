// Wep tour: 360 walkthrough (Photo Sphere Viewer), dollhouse (three.js) and floor plan, from data/tour.json.
import { Viewer } from "@photo-sphere-viewer/core";
import { VirtualTourPlugin } from "@photo-sphere-viewer/virtual-tour-plugin";
import { MarkersPlugin } from "@photo-sphere-viewer/markers-plugin";
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const tour = await (await fetch("data/tour.json", { cache: "no-cache" })).json();
const plan = await (await fetch("media/floorplan.json", { cache: "no-cache" })).json();
const byId = Object.fromEntries(tour.nodes.map((n) => [n.id, n]));
document.getElementById("title").textContent = tour.name;
const roomLabel = document.getElementById("room");

// phones with a small WebGL texture limit get the 2048 px panos
const gl = document.createElement("canvas").getContext("webgl");
const small = !gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096;

// embedded in the website hero: no header, and the page keeps scrolling (zoom needs ctrl/cmd + wheel)
const embed = new URLSearchParams(location.search).has("embed");
document.body.classList.toggle("embed", embed);

// ---- walk ----
const viewer = new Viewer({
  mousewheelCtrlKey: embed,
  container: "walk",
  navbar: false, // our own mode buttons sit bottom-left; zoom stays on scroll/pinch
  defaultZoomLvl: 0,
  defaultYaw: byId[tour.start].yaw ?? 0, // older tour.json files have no yaw
  maxFov: 90, // wide enough to read the room, narrow enough to avoid fish-eye edges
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
      transitionOptions: { showLoader: false, speed: "15rpm", effect: "fade" },
    }],
  ],
});
// tell the website the first room is on screen, so it can swap its poster for the live tour
if (embed) viewer.addEventListener("ready", () => parent.postMessage("tour-ready", "*"), { once: true });
const vt = viewer.getPlugin(VirtualTourPlugin);
const markers = viewer.getPlugin(MarkersPlugin);
const EYE = 1.6;
let current = byId[tour.start];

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

// faint floor circles at every spot you can reach from here
function showSpots() {
  markers.clearMarkers();
  for (const n of tour.nodes) {
    if (n === current) continue;
    const d = dist(current, n);
    if (d > 7 || !visible(current, n)) continue;
    const size = Math.max(18, Math.min(70, 110 / d));
    markers.addMarker({
      id: n.id,
      position: { yaw: yawTo(current, n), pitch: -Math.atan2(EYE, d) },
      html: '<span class="spot"></span>',
      size: { width: size, height: size * 0.45 },
      anchor: "center center",
      tooltip: { content: n.name, position: "top center" },
    });
  }
}

async function moveTo(id) {
  if (!byId[id] || byId[id] === current) return;
  const keep = viewer.getPosition();
  current = byId[id];
  await vt.setCurrentNode(id);
  viewer.rotate({ yaw: keep.yaw, pitch: keep.pitch });
}

// click anywhere: on the floor = go to the reachable spot nearest that point; above the floor = walk that way
viewer.addEventListener("click", ({ data }) => {
  if (data.rightclick || data.marker) return;
  const along = data.pitch < -0.05 ? EYE / Math.tan(-data.pitch) : 4;
  const target = [current.plan_xy[0] + along * Math.sin(data.yaw), current.plan_xy[1] + along * Math.cos(data.yaw)];
  let best = null, bestScore = Infinity;
  for (const n of tour.nodes) {
    if (n === current || dist(current, n) < 0.3 || !visible(current, n)) continue;
    if (angleGap(yawTo(current, n), data.yaw) > 0.7) continue;
    const score = Math.hypot(n.plan_xy[0] - target[0], n.plan_xy[1] - target[1]);
    if (score < bestScore) { best = n; bestScore = score; }
  }
  if (best) moveTo(best.id);
});
markers.addEventListener("select-marker", ({ marker }) => moveTo(marker.id));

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
for (const n of tour.nodes) {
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

// ---- dollhouse (built on first open) ----
let doll = null;
function initDoll() {
  const canvas = document.getElementById("doll-canvas");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.AgXToneMapping;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x1b1916);
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
  const sun = new THREE.DirectionalLight(0xffd9a8, 2.2);
  sun.position.set(-8, 10, 12);
  scene.add(sun, new THREE.HemisphereLight(0xfff4e6, 0x3a3128, 0.8));
  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 200);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * 0.45;
  // Blender z-up (x, y, z) arrives in glTF y-up as (x, z, -y)
  const xs = tour.nodes.map((n) => n.plan_xy[0]), ys = tour.nodes.map((n) => n.plan_xy[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  controls.target.set(cx, 0, -cy);
  camera.position.set(cx - 12, 16, -cy + 14);
  const pins = new THREE.Group();
  for (const n of tour.nodes) {
    const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.04, 32),
      new THREE.MeshBasicMaterial({ color: 0x1f6feb }));
    pin.position.set(n.plan_xy[0], 0.03, -n.plan_xy[1]);
    pin.userData.id = n.id;
    pins.add(pin);
  }
  scene.add(pins);
  const draco = new DRACOLoader().setDecoderPath("https://cdn.jsdelivr.net/npm/three@0.185.1/examples/jsm/libs/draco/gltf/");
  new GLTFLoader().setDRACOLoader(draco).load(`media/dollhouse.glb?v=${tour.media_v?.["dollhouse.glb"] ?? ""}`, (g) => scene.add(g.scene));
  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
  canvas.addEventListener("dblclick", (e) => {
    const r = canvas.getBoundingClientRect();
    ptr.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ptr, camera);
    const hit = ray.intersectObjects(pins.children)[0];
    if (hit) goTo(hit.object.userData.id);
  });
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  addEventListener("resize", resize);
  resize();
  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
  return { renderer, resize };
}

// ---- modes ----
const views = { walk: "walk", doll: "doll", plan: "plan" };
function setMode(mode) {
  for (const [m, id] of Object.entries(views)) document.getElementById(id).hidden = m !== mode;
  document.querySelectorAll(".tools button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
  if (mode === "doll") { doll ??= initDoll(); doll.resize(); }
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
  roomNav.querySelectorAll("button").forEach((b) => b.setAttribute("aria-current", String(b.dataset.id === node.id))));
