/** Seekable effect painters for the video skill. Each is embedded without its siblings. */
module.exports = {
  'clone-line': function clones({c,hero,ease},t) {
    for (let i=4;i>=1;i--) {
      const k=ease((t-.065*i)*3)*ease((1-t)*5);
      for (const side of [-1,1]) {
        c.save(); c.globalAlpha=k*(1-.12*i);
        hero(540+side*145*i*k,960-63*i*k,1.02-.125*i,side*.045*i*k);
        c.restore();
      }
    }
    hero(540,960+45*ease(t*2),1.06+.15*ease(t*3));
  },

  'comment-rain': function rain({cfg,c,hero,layer,box,text,A,W,B,label,noise,ease},t) {
    if (!cfg.overlay) hero(540,960,.83);
    for (let i=0;i<24;i++) {
      const u=(t*1.6-noise(i)*.78);
      if (u<0 || u>1) continue;
      layer(50+noise(i+40)*980+65*Math.sin(i+5*u),-180+2350*u*u,.72+noise(i+77)*.45,
        (noise(i+39)-.5)*1.3+u*(i%2-.5),() => {
          box(-186,-42,372,84,42,i%3 ? W : B,'#ffffff66');
          text(label(i),0,1,32,i%3 ? B : W,305);
        });
    }
    const k=ease((t-.42)*4);
    if (!k) return;
    c.fillStyle='rgba(4,8,16,'+k*.56+')'; c.fillRect(0,0,1080,1920);
    layer(520,890-120*(1-k),k,-.08*(1-k),() => {
      box(-397,-91,794,182,91,A); text(label(0),0,3,61,B,700);
    });
  },

  'cover-carousel': function carousel({card,layer,c,tau},t) {
    const items=Array.from({length:8},(_,i) => ({i,a:tau*(i/8+t*.5)}));
    for (const {i,a} of items.sort((a,b)=>Math.cos(a.a)-Math.cos(b.a))) {
      const d=Math.cos(a);
      layer(540+416*Math.sin(a),858+d*105,.85+d*.48,0,() => {
        c.globalAlpha=.68+.32*d;
        c.scale(1-.32*Math.abs(Math.sin(a)),1); card(i,0,0);
      });
    }
  },

  'double-orbit': function rings({card,hero,tau},t) {
    const cloud=Array.from({length:10},(_,i)=>{
      const side=i<5 ? 1 : -1, a=tau*(i/5+side*t*.7);
      return {i,d:Math.cos(a),x:Math.sin(a)*417,y:950+side*(222+Math.sin(a)*84)+Math.cos(a)*65};
    }).sort((a,b)=>a.d-b.d);
    const draw = p => card(p.i,540+p.x,p.y,.64+.19*p.d,p.x/2800);
    cloud.filter(p=>p.d<0).forEach(draw);
    hero(540,980,1.1);
    cloud.filter(p=>p.d>=0).forEach(draw);
  },

  'video-tunnel': function tunnel({c,card,hero,clamp,tau},t) {
    const stack=Array.from({length:28},(_,i)=>({i,z:(i/28+t*.73)%1})).sort((a,b)=>a.z-b.z);
    for (const {i,z} of stack) {
      const angle=i*2.4+t*.48, depth=1/(1.23-z);
      c.save(); c.globalAlpha=clamp(z*6)*clamp((1-z)*12);
      card(i,540+300*depth*Math.cos(angle),935+415*depth*Math.sin(angle),.43*depth,angle%tau*.07-.18);
      c.restore();
    }
    hero(540,950,.52+t*.28);
  },

  'exploded-layers': function exploded({c,layer,box,hero,A,W,B,text,label,ease},t) {
    const k=ease(t*2.7)*ease((1-t)*4.4);
    for (let i=0;i<3;i++) {
      layer(520+(i-1)*193*k,922-(i-1)*150*k,1-.2*k,0,()=>{
        c.transform(1-.35*k,.24*k,0,1,0,0);
        box(-248,-360,496,720,32,i===0 ? '#142748' : '#aaccff12',i===2 ? A : W,3);
        if (!i) for (let j=-4;j<=4;j++) box(-230,j*64,460,2,0,'#ffffff30');
        if (i===1) hero(0,-5,.74);
        if (i===2) {
          box(-188,218,376,70,35,A); text(label(2),0,256,38,B,326);
        }
        c.globalAlpha=k; box(-220,-333,200,53,12,B); text(label(i),-120,-305,26,W,175);
      });
    }
  },

  'split-three': function split({c,hero,card,ease,box,A,B,label,text},t) {
    for (let i=0;i<3;i++) {
      const y=369+365*i, x=(i%2 ? -1:1)*1080*(1-ease((t-i*.1)*4));
      c.save(); box(x+68,y,890,350,40,B,'#ffffff55'); c.clip();
      if (i===1) hero(x+510,925,.94+.14*t);
      else for (let j=0;j<5;j++) card(j+i,x+46+227*j+(i-1)*130*(t-.5),y+188,.85,(j-2)*.1);
      box(x+95,y+239,235,74,37,A); text(label(i),x+213,y+278,32,B,198);
      c.restore();
    }
  },

  'diagonal-compare': function compare({c,hero,layer,box,text,A,W,B,label},t) {
    const x=540+800*Math.cos(t*Math.PI);
    hero(540,935,1.2);
    c.save(); c.beginPath(); c.moveTo(0,0); c.lineTo(x+252,0);
    c.lineTo(x-252,1920); c.lineTo(0,1920); c.clip();
    c.filter='grayscale(1)'; box(0,0,1080,1920,0,'#4a505c'); hero(540,935,1.2); c.restore();
    layer(x,960,1,.257,()=>{
      box(-4,-1100,8,2200,0,W); box(-57,-57,114,114,57,A); text('‹ ›',0,0,54,B);
    });
    box(192,1305,658,94,47,B); text(label(t<.5 ? 0:1),521,1354,45,W,590);
  },

  'blade-cut': function blade({c,hero,path,A,B,W,clamp,layer},t) {
    const k=clamp((t-.19)*1.62), y=2250-2660*k;
    c.save(); c.filter='grayscale(1)'; hero(540,920,1.1); c.restore();
    c.save(); path([[0,y+280],[1080,y-280],[1080,2530],[0,2530]],null,0,B); c.clip();
    hero(540,920,1.22-.12*k); c.restore();
    layer(540,y,1,-.478,()=>{
      c.shadowBlur=55; c.shadowColor=A; path([[-790,0],[790,0]],W,10);
      path([[-790,13],[790,13]],A,3);
    });
  },

  'dolly-zoom': function dolly({backdrop,hero,ease,card},t) {
    const k=ease(t); backdrop(1+k*.85);
    for(let i=0;i<6;i++) card(i,540+(i%2?1:-1)*(280+275*k),940+(Math.floor(i/2)-1)*(405+185*k),.75+k*.48);
    hero(540,958,1.15-.05*k);
  },

  'disintegration': function wind({c,cfg,hero,noise,clamp,backdrop},t) {
    const sheet=document.createElement('canvas');
    sheet.width=1080; sheet.height=1920;
    c.save(); c.clearRect(0,0,1080,1920); hero(); c.restore();
    sheet.getContext('2d').drawImage(c.canvas,0,0);
    c.clearRect(0,0,1080,1920);
    if (!cfg.overlay) backdrop();
    for (let y=520;y<1360;y+=10) for (let x=180;x<900;x+=10) {
      const i=y*1000+x, k=clamp((t*1.65-(900-x)/850-noise(i)*.27)*1.95);
      if (k===1) continue;
      const dx=(140+noise(i+1)*660)*k*k, dy=(noise(i+2)-.7)*480*k;
      c.globalAlpha=1-k*k;
      c.drawImage(sheet,x,y,10,10,x+dx,y+dy,10-7*k,10-7*k);
    }
  },

  'ascii-portrait': function code({c,hero,A,W,B,noise,text,ease,box},t) {
    c.clearRect(0,0,1080,1920); hero(540,960,1.23);
    const tiny=document.createElement('canvas'); tiny.width=90; tiny.height=120;
    const ctx=tiny.getContext('2d'); ctx.drawImage(c.canvas,0,0,90,120);
    const src=ctx.getImageData(0,0,90,120).data;
    box(0,0,1080,1920,0,B);
    for(let i=0;i<10800;i++) {
      const j=i*4, y=Math.floor(i/90), l=(src[j]*.3+src[j+1]*.6+src[j+2]*.1)/255;
      if (!src[j+3]) continue;
      c.globalAlpha=(.18+.82*l)*src[j+3]/255*ease(t*3+1-y/55);
      text('01/+-#%@'[Math.floor(noise(i+Math.floor(t*10))*8)],i%90*12+6,y*16+8,16,l>.72?W:A,12,'monospace');
    }
  },
  'floor-rise': function tower({c,cfg,path,box,A,B,W,gradient,ease,text,label,noise},t) {
    const levels=cfg.floors, step=Math.min(75,641/levels), n=levels*ease(t*1.37);
    const left=gradient(220,0,590,0,'#324262','#7388a8'), right=gradient(590,0,830,0,'#344059','#111729');
    path([[85,1340],[560,1220],[966,1320],[537,1470]],null,0,'#070d1a');
    for(let i=0;i<Math.ceil(n);i++) {
      const y=1340-i*step,h=Math.min(1,n-i)*step;
      path([[235,y-90],[580,y],[580,y-h],[235,y-h-90]],B,2,left);
      path([[580,y],[823,y-95],[823,y-95-h],[580,y-h]],B,2,right);
      for(let j=0;j<9;j++) {
        const x=246+j*38, v=y-87+j*9.9;
        path([[x,v-h*.15],[x+27,v+7-h*.15],[x+27,v+7-h*.84],[x,v-h*.84]],null,0,noise(i*10+j)>.57 ? A:'#141f32');
      }
      path([[235,y-h-90],[479,y-h-178],[823,y-h-95],[580,y-h]],W,2,'#b7c9da');
    }
    text(String(Math.floor(n)).padStart(2,'0'),295,439,126,A,265);
    text(label(0),657,448,58,W,410);
  },

  'isometric-plan': function plan({layer,c,ease,A,B,W,path,box,text,label},t) {
    layer(523,974,1,-.08,()=>{
      c.transform(.71,.38,-.71,.38,0,0);
      box(-337,-337,674,674,18,B,W,6);
      for (let i=0;i<4;i++) {
        const x=i%2*327-322,y=Math.floor(i/2)*327-322,k=ease((t-i*.135)*3);
        layer(x+158,y+158,k,0,()=>{
          box(-158,-158,316,316,1,i===2?A:'#e5dacc');
          for (let n=-145;n<157;n+=29) path([[-155,n],[155,n]],'#00000020',2);
          box(-111,-103,222,175,20,'#232f48');
          box(-101,-93,202,45,12,'#bac9e1');
          box(-101,-34,202,94,15,'#7588aa');
          path([[-155,140],[-155,-155],[154,-155]],W,16);
        });
      }
    });
    for (let i=0;i<2;i++) {
      const k=ease((t-.46-i*.16)*4), x=309+447*i;
      c.globalAlpha=k;
      path([[x,964],[x,964-298*k],[x+(i?54:-54),964-345*k]],W,4);
      box(x-11,953,22,22,11,A);
      text(label(i),x,563,42,A,340);
    }
  },

  'map-route': function route({c,cfg,path,box,text,label,A,B,W,clamp,layer},t) {
    if (!cfg.background && !cfg.overlay) layer(540,960,1,-.22,()=>{
      for(let i=-5;i<5;i++) for(let j=-7;j<7;j++) {
        box(i*179,j*166,162,150,11,(i+j)%3 ? '#182840':'#273750','#485777');
      }
    });
    const p=cfg.points.map(([x,y])=>[1080*x,1920*y]);
    const d=p.slice(1).map(([x,y],i)=>Math.hypot(x-p[i][0],y-p[i][1]));
    let remaining=d.reduce((a,b)=>a+b)*clamp(t*1.22);
    path(p,B,29); path(p,'#6a788a',9);
    let end=p[0];
    for(let i=0;i<d.length;i++) {
      const k=clamp(remaining/(d[i]||1));
      if (k>0) {
        end=p[i].map((v,j)=>v+(p[i+1][j]-v)*k);
        path([p[i],end],A,13);
      }
      remaining-=d[i];
    }
    for (const [i,[x,y]] of [p[0],p.at(-1)].entries()) {
      box(x-21,y-21,42,42,21,W,B,7);
      box(x-149,y-119,298,75,35,B);
      text(label(i),x,y-81,37,W,250);
    }
    box(end[0]-28,end[1]-28,56,56,28,A,W,7);
  },

  'growth-curve': function curve({c,cfg,box,text,path,A,W,B,label,clamp},t) {
    const v=cfg.values,n=v.length-1,u=clamp(t*1.25);
    const pts=v.map((h,i)=>[142+737*i/n,1210-570*h]);
    for(let i=0;i<5;i++) path([[132,1210-i*142],[888,1210-i*142]],'#ffffff40');
    const j=Math.min(n-1,Math.floor(u*n)), p=pts[j].map((a,l)=>a+(pts[j+1][l]-a)*(u*n-j));
    const line=[...pts.slice(0,j+1),p];
    path([[142,1210],...line,[p[0],1210]],null,0,A+'22');
    path(line,A,11); box(p[0]-17,p[1]-17,34,34,17,B,W,6);
    text(label(0),510,477,74,W,725);
  },

  'edit-timeline': function edit({c,cfg,box,text,A,B,W,label,path,clamp},t) {
    const x=130+759*t,v=cfg.values;
    box(94,567,835,588,44,B,'#acbde644',3);
    for(let i=0;i<3;i++) {
      const u=130+i*255,k=clamp((t*3-i)*2+.2);
      box(u,720,245,104*k,14,i===1 ? A:'#94aafb');
      if (k>.7) text(label(i),u+123,774,34,B,217);
    }
    for(let i=0;i<72;i++) {
      const h=8+v[Math.round(i*(v.length-1)/71)]*78;
      box(130+10.6*i,969-h,6,h*2,3,i<72*t ? A:'#697591');
    }
    path([[x,653],[x,1095]],W,5); path([[x-18,635],[x+18,635],[x,669]],W,3,W);
  },

  'callout-labels': function annotate({cfg,c,hero,A,W,B,box,path,ease,text,label},t) {
    if (!cfg.overlay) hero();
    cfg.points.forEach(([u,v],i)=>{
      const k=ease((t-i*.72/cfg.points.length)*5),x=u*1080,y=v*1920;
      const right=x<540,dx=right?1:-1,dy=(i%2 ? 1:-1)*116;
      c.globalAlpha=k;
      path([[x,y],[x+dx*85*k,y+dy*k],[x+dx*156*k,y+dy*k]],W,4);
      box(x-13,y-13,26,26,13,A,B,3);
      const cx=Math.max(253,Math.min(790,x+dx*302));
      box(cx-150,y+dy-40,300,80,40,B,A);
      text(label(i),cx,y+dy,35,W,274);
    });
  },

  'sound-trails': function trails({c,cfg,path,A,W,hero,tau,clamp},t) {
    if (!cfg.overlay) hero();
    const v=cfg.values;
    for(let j=0;j<3;j++) {
      for(let i=0;i<144;i++) {
        const u=i/143, x=30+1010*u, a=tau*(u*.88+t*.8)+j*.35;
        const y=975+250*Math.sin(a)+j*76;
        const h=(5+v[Math.floor((u+t)%1*v.length)]*57)*(.78+.22*Math.cos(a));
        c.globalAlpha=clamp(t*6-u*2)*(.85-j*.2);
        path([[x,y-h],[x,y+h]],j===1?W:A,4);
      }
    }
  },

  'headline-rain': function headlines({cfg,layer,box,text,A,W,B,label,ease,hero},t) {
    for (let i=0;i<9;i++) {
      const sign=i%2?1:-1, k=ease((t-.055*i)*3.8);
      layer(540+sign*1520*(1-k),457+i*131,1,sign*(.08+.027*(i%4)),()=>{
        box(-740,-56,1480,112,1,i%2?A:W);
        text(label(i),0,3,67,B,930);
      });
    }
    if (!cfg.overlay) hero(540,1010,1.08);
  },

  'magazine-cover': function cover({c,box,text,hero,A,B,W,label,ease,path},t) {
    box(0,0,1080,1920,0,'#efede2');
    box(75,270,891,1090,3,null,B,4);
    text(label(0),520,525-36*(1-ease(t*4)),186,B,838,'Georgia, serif');
    path([[100,614],[942,614]],B,5);
    hero(540,972,1.13+.16*ease(t*2),-.13*t);
    c.globalAlpha=ease((t-.24)*4);
    box(103,1178,534,124,4,B); text(label(1),370,1240,54,W,475);
    box(733,1060,196,196,98,A,B,4); text(label(2),831,1161,40,B,165);
  },

  'studio-live': function studio({hero,layer,box,text,gradient,A,B,W,ease,label},t) {
    const k=ease(t*4);
    for(const sign of [-1,1]) layer(540+sign*(570-k*143),818,1,sign*.26,()=>{
      box(-185,-380,370,760,34,B,'#a2a5b7',7);
      box(-155,-350,310,700,22,gradient(-140,0,140,0,W,'#b1dafa',W));
    });
    hero(540,1030,1.1);
    box(313,410,410,106,24,B,A,4); text(label(0),518,467,52,A,337);
  },

  'camera-hud': function camera({cfg,box,text,path,A,W,hero,label,ease},t) {
    if (!cfg.overlay) hero(540,938,1+ease(t*1.7)*.36);
    for(const x of [-1,1]) for(const y of [-1,1]) {
      const i=524+x*407, j=910+y*538;
      path([[i-x*113,j],[i,j],[i,j-y*95]],W,6);
    }
    box(165,450,40,40,20,'#ff544b'); text(label(0),330,473,36,W,205);
    text((1+.36*ease(t*1.7)).toFixed(2)+'×',520,1364,44,A);
  },

  'glass-crack': function crack({cfg,c,hero,path,ease,noise,tau,W},t) {
    if (!cfg.overlay) hero();
    const center=[676,957];
    for(let i=0;i<16;i++) {
      const a=tau*i/16, p=[center], k=ease((t-.19-noise(i)*.1)*4);
      for (let j=1;j<7;j++) {
        const r=j*k*(43+74*noise(i));
        const angle=a+.18*(noise(i+j)-.5);
        const x=center[0]+r*Math.cos(angle),y=center[1]+r*Math.sin(angle);
        p.push([x,y]);
        if (j%2) path([[x,y],[x+.36*r*Math.cos(a+.9),y+.36*r*Math.sin(a+.9)]],'#dbefff97',2);
      }
      path(p,'#111b2966',7); path(p,'#ffffffce',2.5);
    }
  },

  'title-zoom': function zoom({c,hero,label,B,clamp},t) {
    hero(540,942,1.15);
    const k=clamp((t-.13)*1.35), s=1+44*k**4;
    const sheet=document.createElement('canvas'); sheet.width=1080; sheet.height=1920;
    const ctx=sheet.getContext('2d');
    ctx.fillStyle=B; ctx.fillRect(0,0,1080,1920);
    ctx.globalCompositeOperation='destination-out';
    ctx.translate(540,944); ctx.scale(s,s);
    ctx.textAlign='center'; ctx.textBaseline='middle'; ctx.font='900 328px Arial, sans-serif';
    ctx.fillText(label(0),0,0,866);
    c.globalAlpha=1-clamp((t-.52)*3.8); c.drawImage(sheet,0,0);
  },

  'liquid-glass': function liquid({c,hero,tau},t) {
    hero(540,920,1.18);
    const sheet=document.createElement('canvas'); sheet.width=1080; sheet.height=1920;
    sheet.getContext('2d').drawImage(c.canvas,0,0);
    const y=2300*t-200;
    for(let i=0;i<1920;i+=4) {
      const d=(i-y)/256;
      if (Math.abs(d)>1) continue;
      const k=1-d*d,x=Math.sin(d*tau)*k*72;
      c.drawImage(sheet,0,i,1080,4,x-91*k,i,1080+182*k,4);
      c.fillStyle='rgba(200,244,255,'+(.25*k**9)+')'; c.fillRect(0,i,1080,4);
    }
  },

  'tracked-lenses': function lenses({cfg,c,hero,box,path,layer,A,W,tau,ease},t) {
    let cx=540+85*Math.sin(t*tau),cy=903-38*Math.sin(t*tau*2),scale=1;
    if (cfg.track) {
      const {face,fps}=cfg.track;
      const n=Math.min(t*cfg.seconds*fps,face.length-1), i=Math.floor(n);
      const [x,y,w,h]=face[i].map((v,j)=>v+(face[Math.min(i+1,face.length-1)][j]-v)*(n-i));
      if (!(w && h)) return;
      cx=x+w*.5; cy=y+h*.41; scale=w/450;
    } else hero(cx,cy+22);
    const k=ease(t*5);
    if (k===0) return;
    layer(cx,cy,scale*k,0,()=>{
      path([[-22,-2],[0,-12],[22,-2]],A,8);
      for(const side of [-1,1]) {
        layer(93*side,0,1,side*t*tau,()=>{
          box(-75,-75,150,150,75,A+'18',W,5);
          box(-86,-86,172,172,86,null,A,3);
          for(let i=0;i<12;i++) {
            const a=tau*i/12;
            path([[92*Math.cos(a),92*Math.sin(a)],[103*Math.cos(a),103*Math.sin(a)]],A,4);
          }
          c.beginPath(); c.arc(0,0,63,.3,1.9); c.strokeStyle=W; c.lineWidth=6; c.stroke();
        });
      }
    });
  },

  'vertical-carousel': function columns({card,hero,box,gradient},t) {
    for (let col=0;col<5;col++) {
      const sign=col%2 ? -1 : 1;
      for (let i=0;i<6;i++) {
        const y=((i+sign*t*2+col*.37+6)%6)*378-185;
        card(i+col*6,68+236*col,y,.86);
      }
    }
    box(0,0,1080,1920,0,gradient(0,0,0,1920,'#060b1cec','#060b1c49','#060b1c28','#060b1cf5'));
    hero(540,1050,1.23);
  },

  'magnifier': function lens({c,cfg,hero,clamp,ease,box,W,A},t) {
    hero();
    const pts=cfg.points, u=clamp((t-.14)*1.45)*(pts.length-1), i=Math.min(Math.floor(u),pts.length-2);
    const [x,y]=pts[i].map((v,j)=>(v+(pts[i+1][j]-v)*(u-i))*(j?1920:1080));
    const r=154*ease(t*6)*ease((1-t)*7);
    if (r<1) return;
    const sheet=document.createElement('canvas'); sheet.width=1080; sheet.height=1920;
    sheet.getContext('2d').drawImage(c.canvas,0,0);
    c.save(); box(x-r,y-r,r*2,r*2,r,'#ffffff12'); c.clip();
    c.drawImage(sheet,x-r/2,y-r/2,r,r,x-r,y-r,r*2,r*2);
    c.restore();
    box(x-r,y-r,r*2,r*2,r,null,W,5);
    c.beginPath(); c.arc(x,y,r+11,-1.4,.42); c.strokeStyle=A; c.lineWidth=7; c.stroke();
  },

  'portal-zoom': function portal({c,backdrop,hero,box,A,W,tau,clamp},t) {
    const k=clamp((t-.06)/.7), r=26+1170*k**2;
    hero(540,960,1+2.4*k**3);
    c.save();
    box(540-r,960-r,r*2,r*2,r,'#101626'); c.clip();
    backdrop(1.65-.65*k);
    hero(540,960,.44+.8*k);
    c.restore();
    c.save(); c.shadowColor=A; c.shadowBlur=48;
    c.beginPath(); c.arc(540,960,r,0,tau); c.strokeStyle=W; c.lineWidth=6; c.stroke();
    c.beginPath(); c.arc(540,960,r+18,k*tau,k*tau+3.5); c.strokeStyle=A; c.lineWidth=10; c.stroke();
    c.restore();
  }
};
