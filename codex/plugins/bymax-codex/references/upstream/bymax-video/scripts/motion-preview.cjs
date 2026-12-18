/** Build a standalone local effect chooser for the interview. No film or customer assets. */
module.exports = function preview(input, prepare, stage, scenes) {
  const { title, choices, play, pause, demo } = input;
  const valid = s => typeof s === 'string' && s.trim() && s.length <= 300;
  if (![title,play,pause,demo].every(valid) || !Array.isArray(choices) ||
      !choices.length || choices.length > Object.keys(scenes).length) {
    throw new Error('Provide title, demo, play, pause and a list of choices');
  }
  const options = choices.map(({name, why, effect, labels, accent, subject, background, cards, overlay, take, track}) => {
    if (!valid(name) || !valid(why) || subject || background || cards || overlay || take || track) {
      throw new Error('Each demo needs a name and reason. Leave customer media out.');
    }
    const cfg = prepare({ effect, ...(labels && {labels}), ...(accent && {accent}), id:'sample' });
    return { name, why, cfg };
  });
  const data = JSON.stringify({ title, play, pause, demo, options }).replaceAll('<','\\u003c');
  const painters = options.map(o => scenes[o.cfg.effect]).join(',\n');
  return page(`(${viewer})(${data}, ${stage}, [${painters}]);`);
};

function page(script) {
  return `<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bymax</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0b0d12;color:#f4f6fc;font:17px/1.44 system-ui,sans-serif}
main{display:grid;grid-template-columns:minmax(260px,390px) 1fr;gap:clamp(30px,6vw,88px);max-width:1080px;
margin:auto;padding:5vh 4vw;align-items:center;min-height:100svh}
figure{margin:0}canvas{width:100%;display:block;border-radius:26px;border:1px solid #404757}
header{color:#b6fa59;letter-spacing:.18em;font-size:12px;font-weight:760}
h1{font-size:clamp(32px,4.2vw,53px);line-height:1.08;letter-spacing:-.045em;margin:18px 0}
p{color:#b4bbce;margin:10px 0 24px}
button{border:1px solid #373b47;background:#161922;color:inherit;cursor:pointer;padding:13px 16px;
font:inherit;text-align:left;border-radius:14px}
nav{display:grid;gap:8px;max-height:43vh;overflow:auto;padding:4px}
nav button{display:flex;align-items:center;gap:18px}
button:hover{border-color:#9faac0}button[aria-pressed=true]{color:#0b0d12;background:#b6fa59;border-color:transparent}
small{font:13px monospace}footer{display:flex;gap:12px;margin-top:14px}input{width:100%;min-width:0;accent-color:#b6fa59}
footer button{font-size:14px;padding:9px 16px;text-align:center}
aside{margin:18px 4px 0;color:#a5adbf;font-size:14px}
@media(max-width:700px){main{grid-template-columns:1fr;padding:18px 22px;gap:24px}figure{max-width:28vh;margin:auto}
h1{font-size:28px;margin:8px 0}nav{max-height:29vh}p{margin-bottom:10px}}
</style>
<main>
<figure><canvas id="sample-art" width="1080" height="1920"></canvas>
<footer><button id="toggle"></button><input type="range" min="0" max="1000" value="0"></footer></figure>
<section><header>BYMAX　 /　 MOTION</header><h1></h1>
<p aria-live="polite"></p><nav></nav><aside></aside></section>
</main>
<script>
${script}
</script>`;
}

function viewer(data, mount, painters) {
  const get = s => document.querySelector(s);
  const nav=get('nav'), toggle=get('#toggle'), slider=get('input');
  document.title=get('h1').textContent=data.title;
  get('aside').textContent=data.demo;
  slider.setAttribute('aria-label',data.title);
  let clock, previous, frame, playing=!matchMedia('(prefers-reduced-motion: reduce)').matches;
  function setPlay(on) {
    playing=on;
    toggle.textContent=on ? data.pause : data.play;
    previous=undefined;
    cancelAnimationFrame(frame);
    if (on) frame=requestAnimationFrame(advance);
  }
  function advance(now) {
    const progress=clock.phase+(now-(previous ?? now))/3000;
    clock.phase=progress>=1 ? 0 : progress;
    slider.value=Math.round(clock.phase*1000);
    previous=now;
    frame=requestAnimationFrame(advance);
  }
  function show(i) {
    const {cfg,why}=data.options[i];
    get('p').textContent=why;
    Array.from(nav.children).forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
    mount(cfg,painters[i],{to(value){clock=value;}});
    clock.phase=playing ? 0 : .58;
    slider.value=clock.phase*1000;
    setPlay(playing);
  }
  data.options.forEach(({name},i)=>{
    const b=document.createElement('button'), number=document.createElement('small');
    number.textContent=String(i+1).padStart(2,'0');
    b.append(number, name); b.onclick=()=>show(i); nav.append(b);
  });
  toggle.onclick=()=>setPlay(!playing);
  slider.oninput=()=>{setPlay(false); clock.phase=Number(slider.value)/1000;};
  show(0);
}
