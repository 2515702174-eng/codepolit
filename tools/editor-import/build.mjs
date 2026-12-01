import {build} from 'esbuild';
await build({stdin:{contents:"export {convert} from './source-parsers.entry.js';",resolveDir:new URL('../../frontend/js/editor2d/',import.meta.url).pathname.replace(/^\/([A-Z]:)/i,'$1')},bundle:true,format:'iife',globalName:'Editor2DSourceParsers',platform:'browser',target:'es2020',minify:true,legalComments:'eof',outfile:'frontend/js/editor2d/source-parsers.bundle.js',nodePaths:['tools/editor-import/node_modules'],define:{'process.env.NODE_ENV':'"production"'}});

