/* Raster image ingestion; files stay local and are embedded in exported HTML. */
(function(root){'use strict';
async function decode(file){
 if(!file||/^\.env(?:\.|$)/i.test(file.name)||!/\.(png|jpe?g|webp)$/i.test(file.name))throw Error('请选择PNG、JPEG或WebP图片');
 if(file.size>5*1024*1024)throw Error('图片不得超过5 MB');
 const data=new Uint8Array(await file.arrayBuffer());
 const png=data[0]===137&&data[1]===80&&data[2]===78&&data[3]===71&&data[4]===13&&data[5]===10&&data[6]===26&&data[7]===10;
 const jpeg=data[0]===255&&data[1]===216&&data[2]===255;
 const webp=String.fromCharCode(...data.slice(0,4))==='RIFF'&&String.fromCharCode(...data.slice(8,12))==='WEBP';
 if(!png&&!jpeg&&!webp)throw Error('文件内容不是支持的图片');
 const url=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(Error('图片读取失败'));reader.readAsDataURL(new Blob([data],{type:png?'image/png':jpeg?'image/jpeg':'image/webp'}));});
  const img=new Image();img.src=url;await img.decode();
  if(!img.naturalWidth||!img.naturalHeight||img.naturalWidth*img.naturalHeight>24000000)throw Error('图片分辨率过大，最多2400万像素');
  const ratio=Math.min(1,1600/Math.max(img.naturalWidth,img.naturalHeight));
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(img.naturalWidth*ratio));canvas.height=Math.max(1,Math.round(img.naturalHeight*ratio));
  canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);
  return {src:canvas.toDataURL('image/webp',.9),width:canvas.width,height:canvas.height,name:file.name.replace(/\.[^.]+$/,'')};
}
root.Editor2DImages={decode};
})(window);

