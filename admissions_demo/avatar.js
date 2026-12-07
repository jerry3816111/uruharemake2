// Local file only. Built with the project's pinned Three.js/three-vrm dependencies.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';

const canvas = document.querySelector('#avatar-canvas');
const picker = document.querySelector('#avatar-file');
const status = document.querySelector('#avatar-status');

function mount() {
  if (!canvas || !picker || !status) return;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true });
  } catch {
    status.textContent = '此瀏覽器無法開啟 3D，仍可完整觀看實驗示範。';
    picker.disabled = true;
    return;
  }
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const pivot = new THREE.Group();
  scene.add(pivot, new THREE.HemisphereLight(0xffffff, 0xbbabd9, 2.1));
  const light = new THREE.DirectionalLight(0xfffbf1, 2.2);
  light.position.set(1.7, 2.8, 3);
  scene.add(light);
  const base = new THREE.Vector3();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 20);
  let avatar, centerY = 1.3, halfHeight = .57, generation = 0;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const v = new THREE.Vector3();
  const resting = new Map();
  const pose = (name, axis, radians) => {
    const node = avatar.humanoid?.getNormalizedBoneNode(name);
    if (!node) return;
    node.rotation[axis] = radians;
    resting.set(name, node);
  };

  function viewport() {
    const ratio = Math.min(devicePixelRatio || 1, 2);
    const w = Math.max(canvas.clientWidth, 1);
    const h = Math.max(canvas.clientHeight, 1);
    renderer.setPixelRatio(ratio);
    renderer.setSize(w, h, false);
    camera.left = -halfHeight * w / h; camera.right = -camera.left;
    camera.top = halfHeight; camera.bottom = -halfHeight;
    camera.position.set(.02, centerY, 3.4);
    camera.lookAt(0, centerY, 0);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(viewport).observe(canvas);

  function clearAvatar() {
    if (avatar) {
      pivot.remove(avatar.scene);
      VRMUtils.deepDispose(avatar.scene);
    }
    pivot.rotation.set(0, 0, 0);
    avatar = null;
    resting.clear();
    renderer.clear();
    canvas.dataset.avatar = 'empty';
  }

  async function load(file) {
    const request = ++generation;
    clearAvatar();
    if (!file || !/\.vrm$/i.test(file.name) || file.size <= 12 || file.size > 100 * 1024 ** 2) {
      status.textContent = '請選擇 100 MB 以下的本機 .vrm。';
      return;
    }
    status.textContent = '正在本機解析 VRM…';
    try {
      // Passing the local ArrayBuffer avoids making even a file URL fetch.
      const bytes = await file.arrayBuffer();
      const header = new DataView(bytes);
      if (header.getUint32(0, true) !== 0x46546c67 || header.getUint32(4, true) !== 2 ||
          header.getUint32(8, true) !== bytes.byteLength) throw Error('Invalid GLB header');
      const manager = new THREE.LoadingManager();
      manager.setURLModifier(url => {
        if (/^(blob:|data:)/.test(url)) return url;
        throw Error('External asset blocked');
      });
      const loader = new GLTFLoader(manager);
      loader.register(parser => new VRMLoaderPlugin(parser));
      const gltf = await loader.parseAsync(bytes, '');
      const loaded = gltf.userData.vrm;
      if (!loaded?.scene) {
        VRMUtils.deepDispose(gltf.scene);
        throw Error('No VRM');
      }
      if (request !== generation) {
        VRMUtils.deepDispose(loaded.scene);
        return;
      }
      avatar = loaded;
      VRMUtils.rotateVRM0(avatar);
      pivot.add(avatar.scene);
      const head = avatar.humanoid?.getNormalizedBoneNode('head');
      const hips = avatar.humanoid?.getNormalizedBoneNode('hips');
      avatar.scene.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(avatar.scene);
      const fullHeight = box.max.y - box.min.y;
      const headY = head ? head.getWorldPosition(v).y : box.max.y - fullHeight * .11;
      const hipsY = hips ? hips.getWorldPosition(v).y : box.min.y + fullHeight * .52;
      base.set((box.min.x + box.max.x) / 2, 0, (box.min.z + box.max.z) / 2);
      if (head) { const pt = head.getWorldPosition(v); base.x = pt.x; base.z = pt.z; }
      avatar.scene.position.x -= base.x;
      avatar.scene.position.z -= base.z;
      centerY = hipsY + (headY - hipsY) * .69;
      halfHeight = Math.max((headY - hipsY) * .58, (box.max.y - centerY) * 1.11, .21);
      pose('leftUpperArm', 'z', 1.12);
      pose('rightUpperArm', 'z', -1.12);
      pose('leftLowerArm', 'y', .10);
      pose('rightLowerArm', 'y', -.10);
      pose('head', 'z', .025);
      viewport();
      canvas.dataset.avatar = 'rendering';
      draw(0, 0);
      canvas.dataset.avatar = 'ready';
      status.textContent = '已載入本機 3D 模型｜展示外觀，未連接決策或語音。';
    } catch {
      if (request !== generation) return;
      clearAvatar();
      status.textContent = 'VRM 無法顯示。可選另一個本機模型，或繼續觀看。';
    }
  }

  function draw(seconds, dt) {
    if (!avatar || !canvas.clientWidth || !canvas.clientHeight) return;
    const motion = reduce.matches ? 0 : Math.sin(seconds * .74);
    pivot.rotation.y = .095 + motion * .085;
    if (resting.has('head')) resting.get('head').rotation.z = .025 + motion * .024;
    avatar.update(dt);
    renderer.render(scene, camera);
  }
  let last;
  function animate(now) {
    draw(now / 1000, last === undefined ? 0 : Math.min((now - last) / 1000, .06));
    last = now;
    requestAnimationFrame(animate);
  }
  picker.addEventListener('change', () => { void load(picker.files?.[0]); picker.value = ''; });
  requestAnimationFrame(animate);

  // Private export for authoring only. The ordinary viewer has no upload endpoint.
  const token = window.uruhaLocalCaptureToken;
  if (token && /^[a-f0-9]{48}$/.test(token)) {
    const action = document.createElement('button');
    action.type = 'button';
    action.className = 'avatar-capture';
    action.textContent = '匯出本機影片用角色圖';
    status.after(action);
    action.addEventListener('click', async () => {
      if (!avatar || canvas.dataset.avatar !== 'ready') return;
      action.disabled = true;
      try {
        // Snapshot at higher resolution; never include scene metadata or the VRM bytes.
        renderer.setPixelRatio(1);
        renderer.setSize(680, 900, false);
        camera.left = -halfHeight * (680 / 900); camera.right = -camera.left;
        camera.updateProjectionMatrix();
        draw(0, 0);
        const frame = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        if (!frame) throw Error('No image');
        viewport();
        const response = await fetch('/local-author-capture', {method: 'POST', body: frame,
          headers: {'X-Uruha-Capture': token}});
        if (!response.ok) throw Error('Capture failed');
        action.textContent = '已匯出本機角色圖';
      } catch {
        viewport();
        action.textContent = '匯出失敗，請再試一次';
      } finally { action.disabled = false; }
    });
  }
}

mount();
