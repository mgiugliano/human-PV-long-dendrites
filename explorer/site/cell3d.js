// 3D cell drawn as one instanced mesh of cylinders (one per pair of reconstruction points), coloured per compartment.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

export class Cell3D {
  constructor(container) {
    this.el = container;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(35, 1, 1, 20000);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x666677, 2.2));
    const sun = new THREE.DirectionalLight(0xffffff, 1.2); sun.position.set(300, 500, 800); this.scene.add(sun);
    this.markers = new THREE.Group(); this.scene.add(this.markers);
    this.raycaster = new THREE.Raycaster();
    this.onPick = null;
    let down = null;
    this.renderer.domElement.addEventListener("pointerdown", (e) => (down = [e.clientX, e.clientY]));
    this.renderer.domElement.addEventListener("pointerup", (e) => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4 || !this.onPick || !this.mesh) return;
      const r = this.renderer.domElement.getBoundingClientRect();
      const p = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      this.raycaster.setFromCamera(p, this.camera);
      const hit = this.raycaster.intersectObject(this.mesh)[0];
      if (hit && hit.instanceId !== undefined) this.onPick(this.instComp[hit.instanceId]);
    });
    new ResizeObserver(() => this.resize()).observe(container);
    const loop = () => { this.controls.update(); this.renderer.render(this.scene, this.camera); requestAnimationFrame(loop); };
    loop();
  }

  setGeometry(geom) {
    if (this.mesh) { this.scene.remove(this.mesh); this.mesh.geometry.dispose(); }
    this.geom = geom;
    const pairs = [];
    for (const s of geom.sections) {
      for (let i = 0; i + 1 < s.pts.length; i++) {
        const a = s.pts[i], b = s.pts[i + 1];
        const mid = (s.arc[i] + s.arc[i + 1]) / 2;
        const comp = s.seg0 + Math.min(Math.floor(mid * s.nseg), s.nseg - 1);
        const d = (a[3] + b[3]) / 2;
        const r = s.kind === "soma" ? d / 2 : s.target ? Math.max(d * 1.2, 3.2) : Math.max(d * 0.9, 1.6);
        pairs.push({ a, b, r, comp });
      }
    }
    const cyl = new THREE.CylinderGeometry(1, 1, 1, 7, 1, false);
    const mat = new THREE.MeshLambertMaterial({ color: 0xffffff });
    const mesh = new THREE.InstancedMesh(cyl, mat, pairs.length);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
    pairs.forEach((p, i) => {
      const A = new THREE.Vector3(...p.a.slice(0, 3)), B = new THREE.Vector3(...p.b.slice(0, 3));
      const dir = B.clone().sub(A); const len = Math.max(dir.length(), 0.01);
      q.setFromUnitVectors(up, dir.normalize());
      m.compose(A.clone().add(B).multiplyScalar(0.5), q, new THREE.Vector3(p.r, len + p.r * 0.6, p.r));
      mesh.setMatrixAt(i, m);
      mesh.setColorAt(i, new THREE.Color(0x999999));
    });
    this.instComp = pairs.map((p) => p.comp);
    // centre of every compartment: interpolate the section's 3D points at its normalised arc length
    this.compPos = new Array(geom.nseg);
    for (const s of geom.sections) for (let i = 0; i < s.nseg; i++) {
      if (!s.pts.length) { this.compPos[s.seg0 + i] = new THREE.Vector3(); continue; }
      const x = (i + 0.5) / s.nseg; let j = 0;
      while (j + 2 < s.arc.length && s.arc[j + 1] < x) j++;
      const a = s.pts[j], b = s.pts[Math.min(j + 1, s.pts.length - 1)];
      const f = s.arc[j + 1] > s.arc[j] ? Math.min(1, Math.max(0, (x - s.arc[j]) / (s.arc[j + 1] - s.arc[j]))) : 0;
      this.compPos[s.seg0 + i] = new THREE.Vector3(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f);
    }
    this.mesh = mesh; this.scene.add(mesh);
    this.fit();
  }

  fit() {
    const box = new THREE.Box3().setFromObject(this.mesh); const c = box.getCenter(new THREE.Vector3());
    const R = box.getSize(new THREE.Vector3()).length() / 2;
    this.controls.target.copy(c);
    this.camera.position.set(c.x, c.y, c.z + R / Math.tan((this.camera.fov * Math.PI) / 360) * 0.62);
    this.camera.up.set(0, 1, 0); this.camera.near = R / 50; this.camera.far = R * 20; this.camera.updateProjectionMatrix();
    this.R = R;
  }

  resize() {
    const w = this.el.clientWidth, h = this.el.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = w + "px"; this.renderer.domElement.style.height = h + "px";
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  }

  /** colors: Float32Array(nseg*3) in 0..1 */
  colorComps(colors) {
    if (!this.mesh) return;
    const col = new THREE.Color();
    for (let i = 0; i < this.instComp.length; i++) {
      const k = this.instComp[i] * 3; col.setRGB(colors[k], colors[k + 1], colors[k + 2], THREE.SRGBColorSpace);
      this.mesh.setColorAt(i, col);
    }
    this.mesh.instanceColor.needsUpdate = true;
  }

  setMarkers(list) { // [{comp, color, size}]
    this.markers.clear();
    for (const mk of list) {
      const s = new THREE.Mesh(new THREE.SphereGeometry((mk.size || 6) * (this.R || 500) / 450, 20, 14),
        new THREE.MeshLambertMaterial({ color: mk.color, emissive: mk.color, emissiveIntensity: 0.35 }));
      s.position.copy(this.compPos[mk.comp]); this.markers.add(s);
    }
  }
}
