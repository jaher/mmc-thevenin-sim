'use strict';
const colors = ['#215be5','#008473','#d14828','#8e54d8','#ce3783','#b47a00'];
const arms = ['AU','BU','CU','AL','BL','CL'];
const windows = [['Full run',0,360], ['Reversal',120,200], ['Steady state',320,360]];
const armSignals = (key) => [0,3,1,4,2,5].map(j =>
  [key+'_'+arms[j], arms[j][0]+(j<3?' upper':' lower'), j, j>=3]);
const phases = key => ['A','B','C'].map((p,j)=>[key+'_'+p,'Phase '+p,j]);
const signals = [
  ['MW', [['P_MW','Measured',0],['P_ref_MW','Reference',2,true]],
    'Positive active power flows into the AC source. The reference crosses zero at 146.67 ms.'],
  ['A',armSignals('arm_A'),'Upper current flows toward the phase node. Lower current flows toward DC−.'],
  ['kV',phases('grid_kV'),'Phase-to-neutral voltages of the balanced 50 Hz grid source.'],
  ['A',phases('ac_A'),'Grid current equals upper arm current minus lower arm current in each phase.'],
  ['kV',[['dc_mid_kV','Terminal voltage',0]],'DC terminal voltage evaluated at the midpoint of each 50 µs switching interval.'],
  ['A',[['dc_A','DC current',1]],'Positive current flows from the DC source to the converter.'],
  ['V',[['min_V_AU','Minimum',0],['max_V_AU','Maximum',2]],'Minimum and maximum of the 49 cell voltages in phase A’s upper arm at each sample.'],
  ['cells',armSignals('count'),'Number of inserted cells held for each 50 µs interval. Each arm permits 0 through 49.']
];

function button(parent, label, click) {
  const b = document.createElement('button');
  b.textContent = label;
  b.onclick = click;
  parent.append(b);
  return b;
}

function mount(root, data, range) {
  const graph = root.querySelector('.graph');
  const legend = root.querySelector('.legend');
  const picker = root.querySelector('select');
  const canvas = document.createElement('canvas');
  const tip = document.createElement('div');
  const ctx = canvas.getContext('2d');
  canvas.tabIndex = 0;
  canvas.setAttribute('role','img');
  tip.className = 'tip';
  tip.hidden = true;
  graph.replaceChildren(canvas,tip);
  let unit, series, cursor, first, end, left, right, low, high, tick;
  const ranges = windows.map(([name], index) =>
    button(root.querySelector('.ranges'), name, () => { range=index; layout(); }));

  function select() {
    if (picker) {
      const [u,s,note] = signals[picker.selectedIndex];
      unit=u; series=s;
      document.querySelector('#signal-note').textContent=note;
    } else {
      unit='kV'; series=armSignals('sum_kV');
    }
    canvas.setAttribute('aria-label',(picker ? picker.value : 'Arm voltage sums')+' in '+unit+'. Use arrow keys to inspect samples.');
    legend.replaceChildren();
    series.forEach(([key,label,color,dashed]) => {
      const b=button(legend,label,()=>{
        b.setAttribute('aria-pressed',b.getAttribute('aria-pressed')!=='true');
        draw();
      });
      b.setAttribute('aria-pressed',true);
      const line=document.createElement('i');
      line.style.setProperty('--trace',colors[color]);
      if (dashed) line.className='dash';
      b.prepend(line);
    });
    layout();
  }
  function layout() {
    ranges.forEach((b,i)=>b.setAttribute('aria-pressed',i===range));
    cursor=null;
    const [,start,finish]=windows[range];
    first=start*20; end=finish*20;
    const min=Math.min(...series.map(([key])=>Math.min(...data[key].slice(first,end))));
    const max=Math.max(...series.map(([key])=>Math.max(...data[key].slice(first,end))));
    const approx=(max-min)/5 || 1;
    const base=10**Math.floor(Math.log10(approx));
    tick=base*[1,2,2.5,5,10].find(v=>v>=approx/base);
    low=Math.floor(min/tick)*tick;
    high=Math.ceil(max/tick)*tick;
    if (high===low) high+=tick;
    left=unit==='V'?48:44; right=canvas.clientWidth-18;
    const ratio=window.devicePixelRatio||1;
    canvas.width=Math.round(canvas.clientWidth*ratio);
    canvas.height=Math.round(canvas.clientHeight*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    draw();
  }
  function draw() {
    const width=canvas.clientWidth, height=canvas.clientHeight;
    const top=24, bottom=height-47;
    const x=i=>left+(i-first)*(right-left)/(end-first);
    const y=v=>bottom-(v-low)*(bottom-top)/(high-low);
    ctx.clearRect(0,0,width,height);
    ctx.font='12px system-ui';
    ctx.fillStyle='#50647d';
    ctx.textAlign='right';
    ctx.fillText(unit,left-9,12);
    function rule(x0,y0,x1,y1,color='#e2e9f2') {
      ctx.strokeStyle=color; ctx.lineWidth=1; ctx.beginPath();
      ctx.moveTo(x0,y0); ctx.lineTo(x1,y1); ctx.stroke();
    }
    for (let j=0; j<=Math.round((high-low)/tick); ++j) {
      const v=low+j*tick;
      rule(left,y(v),right,y(v),v===100||v===0?'#becde0':undefined);
      ctx.fillText(+v.toFixed(3),left-9,y(v)+4);
    }
    ctx.textAlign='center';
    const divisions=range===0?(width<500?4:9):(width<500?4:8);
    for (let j=0; j<=divisions; ++j) {
      const i=first+j*(end-first)/divisions;
      rule(x(i),top,x(i),bottom);
      ctx.fillText(i/20,x(i),bottom+20);
    }
    ctx.fillText('Time (ms)',(left+right)/2,height-3);
    const active=series.filter((_,i)=>legend.children[i].getAttribute('aria-pressed')==='true');
    const readout=[];
    for (const [key,label,color,dashed] of active) {
      const a=data[key];
      ctx.strokeStyle=colors[color]; ctx.lineWidth=range===0?1.25:2;
      ctx.setLineDash(dashed?[7,4]:[]); ctx.beginPath();
      for(let i=first;i<end;i++){
        if(i>first && unit==='cells') ctx.lineTo(x(i),y(a[i-1]));
        ctx.lineTo(x(i),y(a[i]));
      }
      ctx.stroke(); ctx.setLineDash([]);
      if(cursor!==null) readout.push(label.padEnd(10)+' '+a[cursor].toFixed(unit==='cells'?0:3)+' '+unit);
    }
    tip.hidden=cursor===null;
    if(!tip.hidden){
      const px=x(cursor);
      rule(px,top,px,bottom,'#5d6f89');
      tip.textContent=(cursor/20).toFixed(2)+' ms\n'+readout.join('\n');
      tip.style.left=Math.max(0,px+tip.offsetWidth+12>width?px-tip.offsetWidth-10:px+10)+'px';
    }
    if (!active.length) ctx.fillText('Select a trace above',(left+right)/2,height/2);
  }
  function inspect(i) { cursor=Math.max(first,Math.min(end-1,i)); draw(); }
  canvas.onpointermove=canvas.onpointerdown=e=>inspect(first+Math.round((e.offsetX-left)*(end-first)/(right-left)));
  canvas.onpointerleave=canvas.onblur=()=>{cursor=null; draw();};
  canvas.onkeydown=e=>{
    if(e.key==='Escape') {cursor=null; draw();}
    if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
      e.preventDefault();
      inspect(cursor===null?first:cursor+(e.key==='ArrowRight'?1:-1));
    }
  };
  if(picker) picker.onchange=select;
  select();
  new ResizeObserver(layout).observe(graph);
}

async function load() {
  const response=await fetch('run.csv');
  if(!response.ok) throw Error('Run data unavailable');
  const [header,...rows]=(await response.text()).trim().split(/\r?\n/);
  const keys=header.split(',');
  const data=Object.fromEntries(keys.map(key=>[key,[]]));
  if(rows.length!==7200) throw Error('Incomplete run');
  rows.forEach(line=>line.split(',').forEach((value,i)=>data[keys[i]].push(Number(value))));
  mount(document.querySelector('#sums'),data,2);
  mount(document.querySelector('#signals'),data,0);
}
load().catch(err=>console.warn('Using static figures.', err));
