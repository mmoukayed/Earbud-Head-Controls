import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const studio = document.querySelector('#studio');
const canvas = document.querySelector('#head-canvas');
const fallback = document.querySelector('#model-fallback');

let mannequin;
try {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  canvas.style.display = 'block';
  fallback.style.display = 'none';
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
  camera.position.set(0, 0.04, 5.8);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.enablePan = false;
  controls.minDistance = 3.8;
  controls.maxDistance = 8;
  controls.minPolarAngle = Math.PI * 0.25;
  controls.maxPolarAngle = Math.PI * 0.75;
  controls.target.set(0, -0.22, 0);

  scene.add(new THREE.HemisphereLight(0xe4eff9, 0x232a25, 2.25));
  const keyLight = new THREE.DirectionalLight(0xfff0d7, 3.1);
  keyLight.position.set(-3.5, 4, 5);
  scene.add(keyLight);
  const rimLight = new THREE.DirectionalLight(0x8bd5ff, 2.6);
  rimLight.position.set(3, 1, -3);
  scene.add(rimLight);
  const fillLight = new THREE.PointLight(0x7895b2, 1.2, 8);
  fillLight.position.set(1, -1.5, 3);
  scene.add(fillLight);

  mannequin = new THREE.Group();
  scene.add(mannequin);

  const porcelain = new THREE.MeshStandardMaterial({ color: 0xc8cbbf, roughness: 0.78, metalness: 0.015 });
  const porcelainLight = new THREE.MeshStandardMaterial({ color: 0xd7d9ce, roughness: 0.68 });
  const inset = new THREE.MeshStandardMaterial({ color: 0x92998f, roughness: 0.82 });
  const shell = new THREE.MeshStandardMaterial({ color: 0x202723, roughness: 0.32, metalness: 0.48 });
  const shellFace = new THREE.MeshStandardMaterial({ color: 0x343d36, roughness: 0.38, metalness: 0.38 });
  const cushion = new THREE.MeshStandardMaterial({ color: 0x101512, roughness: 0.92 });
  const accent = new THREE.MeshStandardMaterial({ color: 0x78c7ff, emissive: 0x2879bf, emissiveIntensity: 1.45, roughness: 0.32 });

  function ellipsoid(parent, material, position, scale, segments = 48) {
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, segments, Math.floor(segments * 0.75)), material);
    mesh.position.set(...position);
    mesh.scale.set(...scale);
    parent.add(mesh);
    return mesh;
  }

  // Smooth blank display head: a single sculpted surface with no hair or facial detail.
  const headCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, -1.43, 0),
    new THREE.Vector3(0.24, -1.41, 0),
    new THREE.Vector3(0.29, -1.31, 0),
    new THREE.Vector3(0.29, -1.08, 0),
    new THREE.Vector3(0.35, -0.93, 0),
    new THREE.Vector3(0.48, -0.76, 0),
    new THREE.Vector3(0.61, -0.52, 0),
    new THREE.Vector3(0.69, -0.24, 0),
    new THREE.Vector3(0.72, 0.12, 0),
    new THREE.Vector3(0.70, 0.48, 0),
    new THREE.Vector3(0.60, 0.79, 0),
    new THREE.Vector3(0.40, 1.03, 0),
    new THREE.Vector3(0.17, 1.14, 0),
    new THREE.Vector3(0, 1.16, 0),
  ], false, 'catmullrom', 0.35);
  const headGeometry = new THREE.LatheGeometry(
    headCurve.getPoints(72).map((point) => new THREE.Vector2(point.x, point.y)),
    64,
  );
  headGeometry.scale(1, 1, 0.87);
  mannequin.add(new THREE.Mesh(headGeometry, porcelain));
  // A very subtle nose bridge gives the blank face a readable front orientation.
  ellipsoid(mannequin, porcelainLight, [0, 0.0, 0.595], [0.085, 0.18, 0.12], 32);
  ellipsoid(mannequin, porcelainLight, [0, -0.12, 0.675], [0.105, 0.065, 0.09], 32);

  // Ears sit below the over-ear cups, helping the headset placement read in profile.
  for (const side of [-1, 1]) {
    ellipsoid(mannequin, inset, [side * 0.68, -0.03, 0.0], [0.13, 0.25, 0.16], 32);
    ellipsoid(mannequin, porcelain, [side * 0.705, -0.03, 0.035], [0.085, 0.19, 0.12], 32);
  }

  // Over-ear sensor headset: cushioned cups, metallic trim, and an illuminated tracking marker.
  for (const side of [-1, 1]) {
    ellipsoid(mannequin, cushion, [side * 0.77, 0.0, 0.0], [0.20, 0.34, 0.25], 40);
    ellipsoid(mannequin, shell, [side * 0.82, 0.0, 0.075], [0.17, 0.315, 0.245], 48);
    ellipsoid(mannequin, shellFace, [side * 0.835, 0.0, 0.256], [0.105, 0.255, 0.045], 40);

    const trim = new THREE.Mesh(new THREE.TorusGeometry(0.225, 0.016, 10, 48), shellFace);
    trim.scale.set(0.66, 1.24, 1);
    trim.position.set(side * 0.837, 0.0, 0.276);
    mannequin.add(trim);

    ellipsoid(mannequin, accent, [side * 0.837, -0.015, 0.305], [0.018, 0.018, 0.012], 20);
    // Short adjustment arm connects the cups to the headband.
    const arm = new THREE.Mesh(new THREE.CapsuleGeometry(0.045, 0.24, 5, 12), shellFace);
    arm.position.set(side * 0.79, 0.42, 0.02);
    arm.rotation.z = -side * 0.12;
    mannequin.add(arm);
  }

  const bandPoints = [];
  const accentPoints = [];
  for (let i = 0; i <= 36; i++) {
    const angle = Math.PI - (i / 36) * Math.PI;
    const x = 0.79 * Math.cos(angle);
    const y = 0.59 + 0.57 * Math.sin(angle);
    bandPoints.push(new THREE.Vector3(x, y, -0.055));
    accentPoints.push(new THREE.Vector3(x, y + 0.015, 0.015));
  }
  const bandCurve = new THREE.CatmullRomCurve3(bandPoints);
  const band = new THREE.Mesh(new THREE.TubeGeometry(bandCurve, 64, 0.075, 14, false), shell);
  mannequin.add(band);
  const bandAccent = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(accentPoints), 64, 0.009, 8, false), accent);
  mannequin.add(bandAccent);

  // Small display stand, visible below the neck when the viewer is zoomed out.
  const standMaterial = new THREE.MeshStandardMaterial({ color: 0x414940, roughness: 0.42, metalness: 0.5 });
  const stand = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.46, 32), standMaterial);
  stand.position.set(0, -1.43, -0.05);
  mannequin.add(stand);
  const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.40, 0.46, 0.11, 48), shell);
  plinth.position.set(0, -1.72, -0.05);
  mannequin.add(plinth);
  const plinthAccent = new THREE.Mesh(new THREE.TorusGeometry(0.41, 0.012, 8, 48), accent);
  plinthAccent.position.set(0, -1.68, -0.05);
  plinthAccent.rotation.x = Math.PI / 2;
  mannequin.add(plinthAccent);

  function resize() {
    const width = studio.clientWidth;
    const height = studio.clientHeight;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(studio);
  resize();

  let frame;
  function animate() {
    frame = requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();

  const frontButton = document.querySelector('#view-front');
  const sideButton = document.querySelector('#view-side');
  function selectView(button) {
    frontButton.classList.toggle('selected', button === frontButton);
    sideButton.classList.toggle('selected', button === sideButton);
  }
  frontButton.addEventListener('click', () => {
    camera.position.set(0, 0.04, 5.8);
    controls.target.set(0, -0.22, 0);
    controls.update();
    selectView(frontButton);
  });
  sideButton.addEventListener('click', () => {
    camera.position.set(5.8, 0.04, 0);
    controls.target.set(0, -0.22, 0);
    controls.update();
    selectView(sideButton);
  });
  document.querySelector('#zoom-in').addEventListener('click', () => {
    camera.position.sub(controls.target).multiplyScalar(0.88).add(controls.target);
    controls.update();
  });
  document.querySelector('#zoom-out').addEventListener('click', () => {
    camera.position.sub(controls.target).multiplyScalar(1.12).add(controls.target);
    controls.update();
  });
  document.querySelector('#reset-view').addEventListener('click', () => {
    camera.position.set(0, 0.04, 5.8);
    controls.target.set(0, -0.22, 0);
    controls.update();
    selectView(frontButton);
  });
  controls.addEventListener('start', () => {
    frontButton.classList.remove('selected');
    sideButton.classList.remove('selected');
  });
  window.addEventListener('beforeunload', () => {
    observer.disconnect();
    cancelAnimationFrame(frame);
  });

} catch (error) {
  console.warn('3D view unavailable; showing the static mannequin illustration.', error);
  canvas.style.display = 'none';
  fallback.style.display = 'block';
}

  const AXIS_INVERT = {
    yaw: -1,
    pitch: 1,
    roll: 1
  };
function updateHeadRotation(data) {
  if (!mannequin) return;
  const DEG_TO_RAD = Math.PI / 180;

  mannequin.rotation.order = 'YXZ';

  // mannequin.rotation.set(
  //     -(data.pitch * DEG_TO_RAD).toFixed(2),
  //     -(data.yaw * DEG_TO_RAD).toFixed(2),
  //     0 /*data.roll * DEG_TO_RAD*/,
  //     'YXZ'
  // );
  mannequin.rotation.set(
      -(Math.round(data.pitch) * DEG_TO_RAD),
      -(Math.round(data.yaw) * DEG_TO_RAD),
      0 /*data.roll * DEG_TO_RAD*/,
      'YXZ'
  );
}
const connectButton = document.querySelector('#connect-button');
const connectLabel = document.querySelector('#connect-label');
const connectionBadge = document.querySelector('#connection-badge');
const toast = document.querySelector('#toast');
let connected = false;
let sessionRunning = false;
let toastTimer;
var UUID = "";

document.querySelector('#current-date').textContent = new Intl.DateTimeFormat('en-US', {
  weekday: 'short', month: 'short', day: '2-digit', year: 'numeric',
}).format(new Date()).toUpperCase();

function showToast(message) {
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2500);
}
var socket = new WebSocket("ws://localhost:81");
connectButton.addEventListener('click', () => {
  if(!connected) {
    fetch("http://" + location.host + "/connect/0c:8d:ca:25:be:43")
    .then(response => {
      console.log(response.status);
      if(response.status == 200) {
        connected = true;
        response.json().then(data => {
          console.log(data);
          UUID = data.api_id;
          connectionBadge.classList.toggle('disconnected', !connected);
          connectionBadge.querySelector('span').textContent = connected ? 'CONNECTED' : 'DISCONNECTED';
          connectLabel.textContent = connected ? 'Disconnect device' : 'Connect device';
          document.querySelector('#live-label').textContent = connected ? 'TRACKING LIVE' : 'DEVICE OFFLINE';
          // document.querySelector('#stream-status').innerHTML = connected ? 'STREAMING <i class="footer-dot"></i>' : 'PAUSED';
          studio.classList.toggle('offline', !connected);
          showToast(connected ? 'Galaxy Buds2 connected · IMU stream ready' : 'Device disconnected');
          socket = new WebSocket("ws://localhost:81");
          // Connection opened
          socket.addEventListener("open", (event) => {
            socket.send("auth - " + UUID);
          });

          // Listen for messages
          socket.addEventListener("message", (event) => {
          var data = JSON.parse(event.data);
          const pitch = data.pitch;
            const roll = data.roll;
            const yaw = data.yaw;
            document.querySelector('#pitch-value').innerHTML = `${pitch < 0 ? '−' : '+'}${Math.abs(pitch).toFixed(1)}<span>°</span>`;
            document.querySelector('#roll-value').innerHTML = `${roll < 0 ? '−' : '+'}${Math.abs(roll).toFixed(1)}<span>°</span>`;
            document.querySelector('#yaw-value').innerHTML = `${yaw < 0 ? '−' : '+'}${Math.abs(yaw).toFixed(1)}<span>°</span>`;
            // document.querySelector('#temperature').textContent = (31.4 + (Math.random() - 0.5) * 0.2).toFixed(1);
            updateHeadRotation(data);
          });
        })
      }
      else {
        connected = false;
      }

    })
    .catch(err => console.error("Error:", err));
  }
  else {
    socket.close();
    fetch("http://" + location.host + "/disconnect/" + UUID)
    .then(response => {
      console.log(response.status);
      if(response.status == 200) {
        connected = false;
        connectionBadge.classList.toggle('disconnected', !connected);
    connectionBadge.querySelector('span').textContent = connected ? 'CONNECTED' : 'DISCONNECTED';
    connectLabel.textContent = connected ? 'Disconnect device' : 'Connect device';
    document.querySelector('#live-label').textContent = connected ? 'TRACKING LIVE' : 'DEVICE OFFLINE';
    document.querySelector('#stream-status').innerHTML = connected ? 'STREAMING <i class="footer-dot"></i>' : 'PAUSED';
    studio.classList.toggle('offline', !connected);
    showToast(connected ? 'Galaxy Buds2 connected · IMU stream ready' : 'Device disconnected');
      }
      else {
        connected = true;
      }
      response.json().then(data => {
        console.log(data);
      })

    })
    .catch(err => console.error("Error:", err));
  }
});

document.querySelector('#start-session').addEventListener('click', (event) => {
  sessionRunning = !sessionRunning;
  const button = event.currentTarget;
  document.querySelector('#session-label').textContent = sessionRunning ? 'End session' : 'Start session';
  button.querySelector('.play-icon').textContent = sessionRunning ? '■' : '▶';
  button.classList.toggle('session-active', sessionRunning);
  showToast(sessionRunning ? 'Session started · tracking head movement' : 'Session saved · 00:01:24');
});