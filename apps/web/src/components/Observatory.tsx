import { useRef, useState } from 'react';
import { LivingSky } from './LivingSky';
import { useI18n } from '../i18n';

const objects = [
  { id: 'sphere', name: 'Armillary sphere', clay: true },
  { id: 'tower', name: 'Observatory tower', clay: true },
  { id: 'telescope', name: 'Brass telescope', clay: true },
  { id: 'scholar', name: 'Celestial scholar', clay: true },
  { id: 'bust', name: 'Portrait of the astronomer', clay: true },
  { id: 'astrologer', name: 'The astrologer study', clay: false },
];

function Armillary() {
  const [bearing, setBearing] = useState(28);
  const drag = useRef<{ x: number; angle: number } | null>(null);
  return <div className="instrument">
    <div className="armillary-stage" aria-label="Drag to rotate the armillary sphere"
      onPointerDown={(e: PointerEvent & {currentTarget: HTMLElement}) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = {x:e.clientX, angle:bearing};
      }}
      onPointerMove={(e: PointerEvent) => { if (drag.current) setBearing(((drag.current.angle + (e.clientX - drag.current.x) * .8) % 360 + 360) % 360); }}
      onLostPointerCapture={() => { drag.current = null; }}>
      <div className="armillary" style={{transform:'rotateX(-18deg) rotateY('+bearing+'deg)'}}>
        {[0, 50, 100, 150].map(angle => <i key={angle} style={{transform:'rotateY('+angle+'deg)'}} />)}
        <i style={{transform:'rotateX(76deg)'}} /><i style={{transform:'rotateX(51deg) rotateY(-24deg)'}} />
        <span className="globe" />
      </div>
    </div>
    <label className="bearing">Rotation <input type="range" min="0" max="360" value={bearing} onChange={(e: {target: HTMLInputElement}) => setBearing(Number(e.target.value))}/><output>{Math.round(bearing)}°</output></label>
  </div>;
}

export function Observatory() {
  const { t } = useI18n();
  const [index, setIndex] = useState(0);
  const [mode, setMode] = useState<'render' | 'clay' | 'instrument'>('render');
  const item = objects[index];
  function choose(i: number) { setIndex((i + objects.length) % objects.length); setMode('render'); }
  return <main id="main" className="observatory">
    <div className="night-paint" /><LivingSky />
    <div className="observatory-layout">
      <section className="observatory-copy">
        <p className="folio-label">The celestial observatory</p>
        <h1>Caelum</h1>
        <p className="sky-intro">{t('welcome.title')}</p>
        <a href="#/onboarding" className="enter-observatory">{t('welcome.begin')} <span aria-hidden="true">↗</span></a>
        {!STATIC_PAGES && <a href="#/auth">{t('welcome.signin')}</a>}
      </section>
      <section className="cabinet" aria-label="Observatory collection">
        <div className="cabinet-stage">
          <div className="engraving" aria-hidden="true" />
          {mode === 'instrument' ? <Armillary /> :
            <img key={item.id + mode} className="exhibit" src={'/assets/collection/' + item.id + (mode === 'clay' && item.clay ? '-clay' : '') + '.png'} alt={item.name} />}
        </div>
        <div className="exhibit-title"><button type="button" onClick={() => choose(index-1)} aria-label="Previous object">←</button>
          <h2 aria-live="polite">{item.name}</h2><button type="button" onClick={() => choose(index+1)} aria-label="Next object">→</button></div>
        <div className="cabinet-controls">
          <button onClick={() => setMode('render')} aria-pressed={mode === 'render'}>Study</button>
          {item.clay && <button onClick={() => setMode('clay')} aria-pressed={mode === 'clay'}>Clay study</button>}
          {index === 0 && <button onClick={() => setMode('instrument')} aria-pressed={mode === 'instrument'}>Rotate instrument</button>}
        </div>
      </section>
    </div>
    <nav className="collection-strip" aria-label="Choose a collection object">
      {objects.map((o,i) => <button key={o.id} onClick={() => choose(i)} aria-pressed={i===index}>
        <img src={'/assets/collection/'+o.id+'.png'} alt="" /><span>{o.name}</span>
      </button>)}
    </nav>
  </main>;
}
