const {test}=require('node:test');
const assert=require('node:assert/strict');
require('../frontend/js/editor2d/model.js');
const M=globalThis.Editor2DModel;
test('parent-local coordinates round-trip when changing parent',()=>{
 const s=M.initial(),before=M.rect(s,'button');
 M.reparent(s,'button',null);assert.deepEqual(M.rect(s,'button'),before);assert.equal(M.get(s,'button').x,98);
 M.reparent(s,'button','panel-b');assert.deepEqual(M.rect(s,'button'),before);
});
test('boundary crossing red, completely outside blue, edge contact allowed',()=>{
 const s=M.initial(),b=M.get(s,'button');b.x=300;assert.equal(M.feedback(s,'button','panel-a').crossing,true);
 b.x=380;b.y=500;const f=M.feedback(s,'button','panel-a');assert.equal(f.warning,false);assert.equal(f.parentId,null);
});
test('sibling overlap detected but containing ancestors excluded',()=>{
 const s=M.initial();assert.equal(M.feedback(s,'button','panel-a').warning,false);
 M.get(s,'button').y=76;assert.ok(M.feedback(s,'button','panel-a').overlaps.includes('title'));
});
test('deepest fully containing container becomes parent; partial contact does not',()=>{
 const s=M.initial(),b=M.get(s,'button');b.x=530;b.y=280;
 assert.equal(M.feedback(s,'button','panel-a').parentId,'panel-b');
 b.x=420;assert.equal(M.feedback(s,'button','panel-a').parentId,null);
});
test('moving a group moves descendants and rejects cycles',()=>{
 const s=M.initial(),before=M.rect(s,'button');M.get(s,'panel-a').x+=90;
 assert.equal(M.rect(s,'button').x,before.x+90);
 assert.throws(()=>M.reparent(s,'panel-a','panel-a'));
 s.nodes.push({id:'inner',parentId:'panel-a',type:'container',x:0,y:0,w:100,h:100});
 assert.throws(()=>M.reparent(s,'panel-a','inner'));
 assert.ok(!M.feedback(s,'panel-a',null).overlaps.includes('button'));
});


test('group and ungroup preserve coordinates; scaling includes descendants',()=>{
 const s=M.initial(),button=M.rect(s,'button'),title=M.rect(s,'title');
 const n=M.group(s,['button','title'],'group');assert.deepEqual(M.rect(s,'button'),button);assert.deepEqual(M.rect(s,'title'),title);
 assert.equal(M.get(s,'button').parentId,n.id);
 M.scaleChildren(s,n.id,2,2);assert.equal(M.get(s,'button').w,320);
 M.ungroup(s,n.id);assert.ok(!M.get(s,n.id));assert.equal(M.get(s,'button').parentId,null);
 assert.throws(()=>M.group(s,['button'],'invalid'));
});
