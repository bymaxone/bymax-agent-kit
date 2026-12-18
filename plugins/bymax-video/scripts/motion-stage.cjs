/** Shared Canvas renderer for the video skill. The compiler embeds this closure in a scene. */
function brushes(cfg) {
  const canvas = document.getElementById(cfg.id + '-art');
  const c = canvas.getContext('2d');
  const images = [cfg.subject, cfg.background, ...cfg.cards].map((path, i) =>
    path ? document.getElementById(cfg.id + '-image-' + i) : null);
  const A = cfg.accent, W = '#f6f7ff', B = '#0b101c', L = '#9fadc8';
  const tau = 2 * Math.PI, clamp = n => Math.max(0, Math.min(1, n));
  const ease = n => 1 - (1 - clamp(n)) ** 3;
  const noise = i => (Math.sin(101 + i * 121.47) * 4191.42 % 1 + 1) % 1;
  const label = i => cfg.labels[i % cfg.labels.length];
  const layer = (x,y,s,a,fn) => {
    c.save(); c.translate(x,y); c.rotate(a); c.scale(s,s); fn(); c.restore();
  };
  function box(x,y,w,h,r,fill,stroke,width=2) {
    c.beginPath(); c.roundRect(x,y,w,h,r);
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (stroke) { c.strokeStyle = stroke; c.lineWidth = width; c.stroke(); }
  }
  function path(points,color,width=3,fill) {
    c.beginPath();
    for (const [x,y] of points) c.lineTo(x,y);
    if (fill) { c.closePath(); c.fillStyle=fill; c.fill(); }
    if (color) { c.strokeStyle=color; c.lineWidth=width; c.stroke(); }
  }
  function text(str,x,y,size,color=W,max=800,face='Arial, sans-serif') {
    c.fillStyle=color; c.font='900 '+size+'px '+face;
    c.textAlign='center'; c.textBaseline='middle'; c.fillText(str,x,y,max);
  }
  function gradient(x,y,u,v,...colors) {
    const g = c.createLinearGradient(x,y,u,v);
    colors.forEach((color,i) => g.addColorStop(i/(colors.length-1),color));
    return g;
  }
  function fit(image,x,y,w,h,cover=false) {
    const ratio = (cover ? Math.max : Math.min)(w/image.naturalWidth,h/image.naturalHeight);
    const a=image.naturalWidth*ratio, b=image.naturalHeight*ratio;
    c.drawImage(image,x+(w-a)/2,y+(h-b)/2,a,b);
  }
  return { c,cfg,A,B,W,L,tau,clamp,ease,noise,label,layer,box,path,text,gradient,fit,images };
}

function artwork({c,cfg,A,W,B,images,fit,layer,box,path,text,gradient,label}) {
  function backdrop(scale=1) {
    layer(540,960,scale,0,() => {
      if (images[1]) return fit(images[1],-540,-960,1080,1920,true);
      const halo=c.createRadialGradient(10,-70,10,10,-70,1090);
      halo.addColorStop(0,'#414c79'); halo.addColorStop(.55,'#161e37'); halo.addColorStop(1,'#080b12');
      box(-540,-960,1080,1920,0,halo);
      for (let i=-12;i<=12;i++) {
        path([[i*80,-960],[i*80,960]],'#ffffff10',1.5);
        path([[-540,i*80],[540,i*80]],'#ffffff10',1.5);
      }
    });
  }
  // A self-contained stand-in keeps a test render independent of client material.
  function model() {
    if (images[0]) return fit(images[0],-360,-420,720,840);
    const metal=gradient(-280,-210,220,240,'#7989b0',W,'#94a3cb','#415583','#dcefff');
    const rubber=gradient(0,-110,20,190,'#475171','#0c1321','#070816');
    box(-14,-308,28,138,12,metal);
    box(-37,-348,74,74,37,A,W,4);
    for (const x of [-310,220]) box(x,-80,90,185,44,rubber,'#aabde2',7);
    box(-273,-202,546,429,164,metal,W,4);
    box(-244,-174,488,336,136,rubber,'#697ea8',6);
    box(-215,-151,430,260,114,gradient(0,-151,0,109,'#2e374f',B,'#101729'));
    for (const x of [-91,91]) {
      c.save(); c.shadowBlur=38; c.shadowColor=A;
      box(x-29,-78,58,112,29,A); c.restore();
    }
    path([[-38,60],[-17,74],[17,74],[38,60]],A,10);
    for(let i=-2;i<=2;i++) box(i*19-5,182,10,23,4,'#384369');
  }
  function hero(x=540,y=940,s=1,a=0) { layer(x,y,s,a,model); }
  function card(i,x,y,s=1,a=0) {
    layer(x,y,s,a,() => {
      box(-130,-185,260,370,22,gradient(-80,-150,80,160,'#435377',B),'#ffffff80',3);
      c.clip();
      if (cfg.cards.length) fit(images[2+i%cfg.cards.length],-130,-185,260,370,true);
      else {
        box(-165,-68,330,90,0,[A,'#ff8d52','#859eff'][i%3]);
        hero(0,-2,.33,(i%3-1)*.18);
        text(label(i),0,132,32,W,212);
      }
    });
  }
  return {hero,card,backdrop};
}

function mount(cfg, paint, timeline) {
  const tools=brushes(cfg);
  const helpers={...tools,...artwork(tools)};
  const {c,images,backdrop}=helpers;
  let t=0;
  function draw() {
    if (images.some(img => img && (!img.complete || !img.naturalWidth))) return;
    c.clearRect(0,0,1080,1920);
    c.save(); c.lineCap='round'; c.lineJoin='round';
    if (!cfg.overlay) backdrop();
    paint(helpers,t);
    c.restore();
  }
  for (const image of images) if (image) {
    if (image.complete && !image.naturalWidth) throw new Error('Could not load ' + image.id);
    image.addEventListener('error',()=>{ throw new Error('Could not load ' + image.id); },{once:true});
    image.addEventListener('load',draw,{ once:true });
  }
  // A property setter runs even on a seek that suppresses GSAP callbacks.
  const clock = { get phase() { return t; }, set phase(value) { t=value; draw(); } };
  draw();
  timeline.to(clock,{ phase:1, duration:cfg.seconds, ease:'none' },0);
}

/** Browser closure with the drawing helpers in its own scope for each host. */
module.exports = `(() => { ${brushes}\n${artwork}\nreturn ${mount}; })()`;
