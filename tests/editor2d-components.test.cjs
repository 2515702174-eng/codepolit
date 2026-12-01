const {test}=require('node:test'),assert=require('node:assert/strict');
require('../frontend/js/editor2d/model.js');require('../frontend/js/editor2d/components.js');
const M=globalThis.Editor2DModel,C=globalThis.Editor2DComponents;
test('21 native components serialize without framework/runtime dependencies',()=>{
 assert.equal(C.definitions.length,21);
 for(const d of C.definitions){const n=C.create(d.type,'test');const s={width:1000,height:680,nodes:[n]};
 const html=C.exportHTML(s);assert.ok(html.includes('cp-body'));assert.ok(!html.includes('<script'));assert.ok(!html.includes('cdn.'));}
});
test('CSS validation and export preserve styles and escape untrusted content',()=>{
 const s=M.initial(),n=M.get(s,'button');assert.ok(C.update(n,'radius',24));assert.ok(C.update(n,'shadowBlur',18));
 assert.ok(!C.update(n,'background','red;background:url(javascript:alert(1))'));assert.ok(!C.update(n,'fontSize','-1'));
 n.text='"><script>alert(1)</script>';n.href='javascript:alert(1)';
 const html=C.exportHTML(s,{prefix:'cp-test'});assert.ok(html.includes('border-radius:24px'));assert.ok(html.includes('&lt;script&gt;'));assert.ok(!html.includes('<script>'));
 assert.equal(C.safeURL('javascript:alert(1)'),'');assert.equal(C.safeURL('data:text/html,hi'),'');assert.equal(C.safeURL('//other.example'),'');
 assert.equal(C.safeURL('/products/42'),'/products/42');
});
test('fragment styles are scoped; full page has doctype and complete native markup',()=>{
 const n=C.create('details','detail');n.detail='展开内容';
 const s={width:1000,height:680,nodes:[n]};
 const html=C.exportHTML(s,{full:true,prefix:'cp-one'});
 assert.ok(html.startsWith('<!doctype html>'));assert.ok(html.includes('<details>'));assert.ok(html.includes('<summary>'));
 assert.ok(html.includes('.cp-one .cp-body'));assert.ok(html.includes('prefers-reduced-motion'));
 assert.throws(()=>C.exportHTML(s,{prefix:'bad<style>'}));
 const progress=C.create('progress','p');progress.value=0;assert.ok(C.content(progress).includes('value="0"'));
});


test('parent border does not shift child model coordinates',()=>{
 const s=M.initial(),p=M.get(s,'panel-a'),n=M.get(s,'button');C.update(p,'borderWidth',8);
 assert.equal(C.style(n,p).left,'20px');assert.equal(C.style(n,p).top,'272px');
 assert.ok(C.exportHTML(s).includes('left:20px'));
});

test('new text is visible by default',()=>{assert.equal(C.values(C.create('text','t')).foreground,'#17212e');});
