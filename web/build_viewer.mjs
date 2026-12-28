// bundles web/viewer.js with three.js into docs/assets/viewer.js (committed, so that the site builds with mkdocs alone)
import { build } from 'esbuild';
await build({ entryPoints: [new URL('viewer.js', import.meta.url).pathname], bundle: true, minify: true, format: 'iife', target: 'es2020', legalComments: 'eof',
  outfile: new URL('../docs/assets/viewer.js', import.meta.url).pathname });
console.log('docs/assets/viewer.js');
