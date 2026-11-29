import { LivingSky } from './LivingSky';
export function PaintedAstrologer({ thinking = false }: { thinking?: boolean }) {
 return <figure className={`painted-astrologer ${thinking ? 'is-thinking' : ''}`} aria-label="Painted celestial astrologer">
   <div className="portrait-sky"/><LivingSky />
   <div className="portrait-aureole"/>
   <img className="portrait-figure" src="/assets/art/astrologer-layer.webp" alt="Renaissance noblewoman in embroidered celestial robes" />
   <div className="portrait-vignette"/>
 </figure>;
}
