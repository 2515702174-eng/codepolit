const {test}=require('node:test'),assert=require('node:assert/strict');
globalThis.window=globalThis;
require('../frontend/js/editor2d/components.js');require('../frontend/js/editor2d/runtime.js');require('../frontend/js/editor2d/extras.js');
const C=globalThis.Editor2DComponents;
test('six native additions expose real semantic controls',()=>{
 assert.equal(C.definitions.length,35);
 assert.ok(C.content(C.create('navbar','n')).includes('<nav'));
 assert.ok(C.content(C.create('tabs','t')).includes('role="tab"'));
 assert.ok(C.content(C.create('carousel','c')).includes('data-next'));
});
test('interactive export carries standalone trusted runtime; basic export remains script-free',()=>{
 const scene={width:1000,height:1800,nodes:[C.create('carousel','c')]};
 C.update(scene.nodes[0],'autoplay','on');const html=C.exportHTML(scene);
 assert.ok(html.includes('<script>'));assert.ok(html.includes('data-autoplay="on"'));assert.ok(!html.includes('src="https:'));
 const plain=C.exportHTML({...scene,nodes:[C.create('button','b')]});assert.ok(!plain.includes('<script>'));
});
test('motion values validate and reduced-motion CSS remains included',()=>{
 const n=C.create('navbar','n');assert.ok(C.update(n,'positionMode','sticky'));assert.ok(!C.update(n,'motion','eval'));
 assert.ok(C.update(n,'motion','breathe'));assert.ok(C.rules('.example').includes('prefers-reduced-motion'));
 assert.ok(C.exportHTML({width:1000,height:1800,nodes:[n]}).includes('data-position="sticky"'));
});

