/** 3D "source network": every platform ScamGuard watches orbits the ScamGuard core, and data flows inward
 *  from the ones that are working. Loaded lazily (three.js is large). */
import { Html, Line, OrbitControls, Sparkles } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef, useState } from "react";
import * as THREE from "three";
import type { PlatformNode } from "./data";
import { KIND_STYLE } from "./data";

const ORBITS: Record<number, { r: number; tilt: [number, number, number] }> = {
  0: { r: 3.1, tilt: [0.32, 0, 0.1] },
  1: { r: 4.9, tilt: [-0.18, 0, -0.14] },
  2: { r: 6.7, tilt: [0.12, 0, 0.22] },
};

function Core({ calm }: { calm: boolean }) {
  const shell = useRef<THREE.Mesh>(null);
  const inner = useRef<THREE.Mesh>(null);
  useFrame((s, dt) => {
    if (calm) return;
    if (shell.current) { shell.current.rotation.y += dt * 0.25; shell.current.rotation.x += dt * 0.08; }
    if (inner.current) inner.current.scale.setScalar(1 + Math.sin(s.clock.elapsedTime * 1.6) * 0.04);
  });
  return (
    <group>
      <mesh ref={inner}>
        <icosahedronGeometry args={[0.95, 1]} />
        <meshStandardMaterial color="#6a3de8" emissive="#7c4dff" emissiveIntensity={1.4} roughness={0.25} metalness={0.4} flatShading />
      </mesh>
      <mesh ref={shell}>
        <icosahedronGeometry args={[1.45, 1]} />
        <meshBasicMaterial color="#e48ac0" wireframe transparent opacity={0.35} />
      </mesh>
      <mesh>
        <sphereGeometry args={[2.1, 32, 32]} />
        <meshBasicMaterial color="#7c4dff" transparent opacity={0.06} />
      </mesh>
      <pointLight color="#b69cff" intensity={40} distance={14} />
    </group>
  );
}

function OrbitRing({ r, tilt }: { r: number; tilt: [number, number, number] }) {
  return (
    <mesh rotation={[Math.PI / 2 + tilt[0], tilt[1], tilt[2]]}>
      <torusGeometry args={[r, 0.008, 8, 160]} />
      <meshBasicMaterial color="#ffffff" transparent opacity={0.12} />
    </mesh>
  );
}

/** A small glowing packet that travels from a source to the core, again and again. */
function Flow({ from, color, offset, calm }: { from: THREE.Vector3; color: string; offset: number; calm: boolean }) {
  const ref = useRef<THREE.Mesh>(null);
  const curve = useMemo(() => {
    const mid = from.clone().multiplyScalar(0.5).add(new THREE.Vector3(0, 1.2, 0));
    return new THREE.QuadraticBezierCurve3(from, mid, new THREE.Vector3(0, 0, 0));
  }, [from]);
  const pts = useMemo(() => curve.getPoints(32), [curve]);
  useFrame((s) => {
    if (!ref.current) return;
    const t = calm ? 0.5 : ((s.clock.elapsedTime * 0.22 + offset) % 1);
    ref.current.position.copy(curve.getPoint(t));
    ref.current.scale.setScalar(0.6 + Math.sin(t * Math.PI) * 0.6);
  });
  return (
    <group>
      <Line points={pts} color={color} lineWidth={0.6} transparent opacity={0.18} />
      <mesh ref={ref}>
        <sphereGeometry args={[0.05, 10, 10]} />
        <meshBasicMaterial color={color} />
      </mesh>
    </group>
  );
}

function Node({ n, pos, hovered, onHover, calm }: {
  n: PlatformNode; pos: THREE.Vector3; hovered: boolean; onHover: (k: string | null) => void; calm: boolean;
}) {
  const st = KIND_STYLE[n.kind] ?? KIND_STYLE.news;
  const size = 0.11 + Math.min(0.16, Math.log10(n.collected + 1) * 0.05);
  const ref = useRef<THREE.Mesh>(null);
  useFrame((s) => {
    if (ref.current && n.status === "active" && !calm) ref.current.scale.setScalar((hovered ? 1.6 : 1) * (1 + Math.sin(s.clock.elapsedTime * 2 + pos.x) * 0.08));
  });
  const color = n.status === "active" || n.status === "scheduled" ? st.color : n.status === "error" ? "#ff4d6d" : "#8b86a3";
  return (
    <group position={pos}>
      <mesh ref={ref} onPointerOver={(e) => { e.stopPropagation(); onHover(n.key); document.body.style.cursor = "pointer"; }}
        onPointerOut={() => { onHover(null); document.body.style.cursor = ""; }}
        onClick={() => n.website && window.open(n.website, "_blank", "noopener,noreferrer")}>
        <sphereGeometry args={[size, 20, 20]} />
        {n.status === "active" || n.status === "scheduled"
          ? <meshStandardMaterial color={color} emissive={color} emissiveIntensity={n.status === "active" ? 1.6 : 0.35} roughness={0.3} />
          : <meshBasicMaterial color={color} wireframe={n.status === "pending_configuration"} transparent opacity={0.55} />}
      </mesh>
      {n.status === "active" && (
        <mesh><sphereGeometry args={[size * 2.2, 16, 16]} /><meshBasicMaterial color={color} transparent opacity={hovered ? 0.22 : 0.08} /></mesh>
      )}
      {hovered && (
        <Html distanceFactor={9} position={[0, size + 0.35, 0]} center zIndexRange={[20, 0]}>
          <div className="pointer-events-none w-56 rounded-xl border border-white/15 bg-[#140d27]/95 p-3 text-left text-white shadow-2xl backdrop-blur">
            <p className="text-[10px] uppercase tracking-widest" style={{ color: st.color }}>{st.label}</p>
            <p className="mt-0.5 text-[14px] font-semibold leading-tight">{n.name}</p>
            <p className="mt-1.5 text-[11.5px] text-white/70">{n.statusText}</p>
            <p className="mt-1 text-[11.5px] text-white/70">{n.collected.toLocaleString()} collected · {n.published.toLocaleString()} published</p>
            {n.latest && <p className="mt-1.5 line-clamp-2 text-[11px] text-white/55">Latest: {n.latest}</p>}
          </div>
        </Html>
      )}
    </group>
  );
}

function System({ nodes, calm }: { nodes: PlatformNode[]; calm: boolean }) {
  const [hover, setHover] = useState<string | null>(null);
  const group = useRef<THREE.Group>(null);
  const placed = useMemo(() => {
    const byOrbit: Record<number, PlatformNode[]> = { 0: [], 1: [], 2: [] };
    nodes.forEach((n) => byOrbit[(KIND_STYLE[n.kind] ?? KIND_STYLE.news).orbit].push(n));
    const out: { n: PlatformNode; pos: THREE.Vector3 }[] = [];
    Object.entries(byOrbit).forEach(([o, list]) => {
      const { r, tilt } = ORBITS[+o];
      const e = new THREE.Euler(tilt[0], tilt[1], tilt[2]);
      list.forEach((n, i) => {
        const a = (i / Math.max(1, list.length)) * Math.PI * 2 + +o * 0.7;
        out.push({ n, pos: new THREE.Vector3(Math.cos(a) * r, Math.sin(i * 1.7) * 0.25, Math.sin(a) * r).applyEuler(e) });
      });
    });
    return out;
  }, [nodes]);
  useFrame((_, dt) => { if (group.current && !calm && !hover) group.current.rotation.y += dt * 0.05; });
  return (
    <group ref={group}>
      <Core calm={calm} />
      {Object.values(ORBITS).map((o, i) => <OrbitRing key={i} r={o.r} tilt={o.tilt} />)}
      {placed.map(({ n, pos }, i) => (
        <group key={n.key}>
          {n.status === "active" && <Flow from={pos} color={(KIND_STYLE[n.kind] ?? KIND_STYLE.news).color} offset={(i * 0.137) % 1} calm={calm} />}
          <Node n={n} pos={pos} hovered={hover === n.key} onHover={setHover} calm={calm} />
        </group>
      ))}
    </group>
  );
}

export default function NetworkScene({ nodes, calm = false, interactive = true }: { nodes: PlatformNode[]; calm?: boolean; interactive?: boolean }) {
  return (
    <Canvas camera={{ position: [0, 4.2, 13.5], fov: 42 }} dpr={[1, 1.75]} gl={{ antialias: true, alpha: true }}
      aria-label="3D map of the sources ScamGuard monitors">
      <ambientLight intensity={0.35} />
      <directionalLight position={[5, 8, 5]} intensity={0.6} />
      <System nodes={nodes} calm={calm} />
      {!calm && <Sparkles count={90} scale={[18, 8, 18]} size={2.2} speed={0.25} opacity={0.5} color="#c9b8ff" />}
      {interactive && <OrbitControls enableZoom={false} enablePan={false} minPolarAngle={Math.PI / 4} maxPolarAngle={Math.PI / 1.7} rotateSpeed={0.6} />}
    </Canvas>
  );
}
