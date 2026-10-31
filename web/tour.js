// Wep tour: 360 walkthrough (Photo Sphere Viewer), dollhouse (three.js) and floor plan, from data/tour.json.
import { Viewer } from "@photo-sphere-viewer/core";
import { VirtualTourPlugin } from "@photo-sphere-viewer/virtual-tour-plugin";
import { MarkersPlugin } from "@photo-sphere-viewer/markers-plugin";
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const tour = await (await fetch("data/tour.json")).json();
const plan = await (await fetch("media/floorplan.json")).json();
const byId = Object.fromEntries(tour.nodes.map((n) => [n.id, n]));
document.getElementById("title").textContent = tour.name;
const roomLabel = document.getElementById("room");

// phones with a small WebGL texture limit get the 2048 px panos
const gl = document.createElement("canvas").getContext("webgl");
const small = !gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096;

// ---- walk ----
const viewer = new Viewer({
  container: "walk",
  navbar: false, // our own mode buttons sit bottom-left; zoom stays on scroll/pinch
  defaultZoomLvl: 0,
  touchmoveTwoFingers: false,
  plugins: [
    MarkersPlugin,
    [VirtualTourPlugin, {
      positionMode: "manual",
      renderMode: "3d",
      startNodeId: tour.start,
      nodes: tour.nodes.map((n) => ({
        id: n.id,
        name: n.name,
        caption: n.name,
        panorama: small ? n.panorama_small : n.panorama,
        links: n.links,
      })),
    }],
  ],
});
const vt = viewer.getPlugin(VirtualTourPlugin);
vt.addEventListener("node-changed", ({ node }) => {
  roomLabel.textContent = node.name;
  document.querySelectorAll(".dot").forEach((d) => d.setAttribute("aria-current", String(d.dataset.id === node.id)));
});

// ---- floor plan ----
const img = document.getElementById("plan-img");
img.src = "media/floorplan.jpg";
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
  new GLTFLoader().load("media/dollhouse.glb", (g) => scene.add(g.scene));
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
  vt.setCurrentNode(id);
}
document.querySelectorAll(".tools button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
