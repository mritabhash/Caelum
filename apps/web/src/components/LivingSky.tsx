import { useEffect, useRef } from 'react';

/** Decorative, seeded star field. Every star has its own optical response. */
export function LivingSky() {
 const ref=useRef<HTMLCanvasElement|null>(null);
 useEffect(()=>{
 const canvas=ref.current; if(!canvas)return; const ctx=canvas.getContext('2d'); if(!ctx)return;
 let w=1,h=1,frame=0,visible=true, pointer={x:-9999,y:-9999}, pulse={x:0,y:0,t:-10000};
 const motion=matchMedia('(prefers-reduced-motion: reduce)');
 let seed=723; const rand=()=>{seed=seed*16807%2147483647;return seed/2147483647};
 const stars=Array.from({length:260},()=>({x:rand(),y:rand()*.70,r:.35+rand()**4*2.2,phase:rand()*6.28,speed:.4+rand()*2,tint:rand()>.8?'174,205,245':'255,230,181'}));
 const resize=()=>{const b=canvas.getBoundingClientRect();w=Math.max(1,b.width);h=Math.max(1,b.height);const d=Math.min(devicePixelRatio,2);canvas.width=w*d;canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0);};
 const ro=new ResizeObserver(resize);ro.observe(canvas);resize();
 const io=new IntersectionObserver(([e])=>{visible=e.isIntersecting});io.observe(canvas);
 const move=(e:PointerEvent)=>{const b=canvas.getBoundingClientRect();pointer={x:e.clientX-b.left,y:e.clientY-b.top}};
 const leave=()=>{pointer={x:-9999,y:-9999}};
 const down=(e:PointerEvent)=>{move(e);pulse={...pointer,t:performance.now()}};
 const host=canvas.parentElement!;host.addEventListener('pointermove',move);host.addEventListener('pointerleave',leave);host.addEventListener('pointerdown',down);
 const draw=(ms:number)=>{frame=requestAnimationFrame(draw);if(!visible||document.hidden)return;ctx.clearRect(0,0,w,h);const t=motion.matches?0:ms/1000;
 for(const s of stars){const x=s.x*w,y=s.y*h;const near=motion.matches?0:Math.exp(-(Math.hypot(x-pointer.x,y-pointer.y)**2)/1800);const age=(ms-pulse.t)/1000;const wave=motion.matches||age>2?0:Math.exp(-((Math.hypot(x-pulse.x,y-pulse.y)-age*160)**2)/500)*(1-age/2);const a=Math.min(1,.48+.23*Math.sin(t*s.speed+s.phase)+near*.5+wave*.6);const r=s.r*(1+near*.45+wave*.4);if(r>1){const g=ctx.createRadialGradient(x,y,0,x,y,r*7);g.addColorStop(0,`rgba(${s.tint},${a*.6})`);g.addColorStop(1,`rgba(${s.tint},0)`);ctx.fillStyle=g;ctx.fillRect(x-r*7,y-r*7,r*14,r*14);}ctx.fillStyle=`rgba(${s.tint},${a})`;ctx.beginPath();ctx.arc(x,y,r*.65,0,Math.PI*2);ctx.fill();if(r>1.8){ctx.strokeStyle=`rgba(${s.tint},${a*.45})`;ctx.lineWidth=.6;ctx.beginPath();ctx.moveTo(x-r*3,y);ctx.lineTo(x+r*3,y);ctx.moveTo(x,y-r*3);ctx.lineTo(x,y+r*3);ctx.stroke();}}
 };frame=requestAnimationFrame(draw);return()=>{cancelAnimationFrame(frame);ro.disconnect();io.disconnect();host.removeEventListener('pointermove',move);host.removeEventListener('pointerleave',leave);host.removeEventListener('pointerdown',down)};
 },[]);return <canvas ref={ref} className="living-stars" aria-hidden="true"/>;
}
