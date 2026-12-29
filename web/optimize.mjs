// Makes the small model for the web page from a GLB out of Blender: closest level of detail only, repeated pieces as GPU
// instances, small WebP textures, compressed geometry.   usage: node web/optimize.mjs in.glb out.glb [--size 1024]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTTextureWebP } from '@gltf-transform/extensions';
import { dedup, flatten, getTextureColorSpace, instance, join, listTextureSlots, meshopt, prune, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const at = args.indexOf('--size');
const SIZE = at >= 0 ? +args.splice(at, 2)[1] : 1024;
const [src, dst] = args;
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const file = await io.readAsJSON(src);
// (Blender writes the shine of some downloaded models as a texture without a picture, which the reader cannot take)
const empty = (t) => t && !('source' in file.json.textures[t.index]) && !file.json.textures[t.index].extensions?.EXT_texture_webp;
for (const m of file.json.materials ?? []) {
  const shine = m.extensions?.KHR_materials_specular ?? {};
  for (const k of ['specularTexture', 'specularColorTexture']) if (empty(shine[k])) delete shine[k];
}
const doc = await io.readJSON(file);
const root = doc.getRoot();
sharp.concurrency(4);

// only the closest level of detail
const drop = (n) => { n.listChildren().forEach(drop); n.dispose(); };
for (const n of root.listNodes()) if (!n.isDisposed() && /_LOD[1-9](_|$|\.)/.test(n.getName())) drop(n);
for (const n of root.listNodes()) n.setExtras({});
for (const m of root.listMeshes()) m.setExtras({});

await doc.transform(prune(), dedup(), flatten(), instance({ min: 3 }), weld(), join({ keepNamed: false }), prune({ keepAttributes: false }));

// colour maps keep more pixels than roughness and normal maps
for (const t of root.listTextures()) {
  const slots = listTextureSlots(t), colour = getTextureColorSpace(t) === 'srgb';
  const [w, h] = t.getSize() ?? [SIZE, SIZE];
  const big = Math.max(w, h) >= 4096 && colour ? SIZE * 2 : colour && Math.max(w, h) >= 1024 ? SIZE : slots.includes('normalTexture') ? SIZE : SIZE / 2;
  const f = Math.min(1, big / Math.max(w, h));
  const im = sharp(Buffer.from(t.getImage())).resize(Math.max(4, Math.round(w * f)), Math.max(4, Math.round(h * f)));
  t.setImage(await im.webp({ quality: colour ? 78 : 72, alphaQuality: 90, effort: 5 }).toBuffer()).setMimeType('image/webp');
}
doc.createExtension(EXTTextureWebP).setRequired(true);
await doc.transform(meshopt({ encoder: MeshoptEncoder, level: 'medium' }));

fs.mkdirSync(path.dirname(dst), { recursive: true });
await io.write(dst, doc);
let tris = 0;
for (const n of root.listNodes()) {
  const m = n.getMesh(); if (!m) continue;
  const g = n.getExtension('EXT_mesh_gpu_instancing');
  const k = g ? g.listAttributes()[0].getCount() : 1;
  for (const p of m.listPrimitives()) tris += k * (p.getIndices()?.getCount() ?? p.getAttribute('POSITION').getCount()) / 3;
}
fs.writeFileSync(dst.replace(/\.glb$/, '.json'), JSON.stringify({ bytes: fs.statSync(dst).size, triangles: Math.round(tris) }) + '\n');
console.log(dst, (fs.statSync(dst).size / 1e6).toFixed(1), 'MB', Math.round(tris), 'triangles', root.listMeshes().length, 'meshes', root.listTextures().length, 'textures');
