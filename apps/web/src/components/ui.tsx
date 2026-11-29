import { useEffect, useRef, type ReactNode } from 'react';
import { useI18n } from '../i18n';

export function Spinner({ label }: { label?: string }) {
  const { t } = useI18n();
  return (
    <div className="spinner" role="status" aria-live="polite">
      <svg viewBox="0 0 40 40" width="28" height="28" aria-hidden="true">
        <circle cx="20" cy="20" r="15" className="spinner-orbit" />
        <circle cx="20" cy="5" r="2.6" className="spinner-body" />
      </svg>
      <span>{label ?? t('common.loading')}</span>
    </div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div className="note note-error" role="alert">
      <p>{message}</p>
      {onRetry && <button className="btn btn-quiet" onClick={onRetry}>{t('common.retry')}</button>}
    </div>
  );
}

export function Segmented<T extends string>({ value, options, onChange, label }:
  { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={value === o.value}
          className={value === o.value ? 'seg on' : 'seg'} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Card({ title, children, className, action }: { title?: string; children?: ReactNode; className?: string; action?: ReactNode }) {
  return (
    <section className={`card ${className ?? ''}`}>
      {(title || action) && (
        <header className="card-head">
          {title && <h2 className="card-title">{title}</h2>}
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function Field({ label, hint, children, id }: { label: string; hint?: string; children?: ReactNode; id: string }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {hint && <p className="hint" id={`${id}-hint`}>{hint}</p>}
    </div>
  );
}

export function Dialog({ open, title, children, onClose }: { open: boolean; title: string; children?: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement | null>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className="dialog" onClose={onClose} aria-labelledby="dlg-title">
      <h2 id="dlg-title" className="card-title">{title}</h2>
      {children}
    </dialog>
  );
}

/** Ornamental rule drawn in the engraving style. */
export function Rule() {
  return (
    <svg className="rule" viewBox="0 0 240 12" aria-hidden="true" preserveAspectRatio="none">
      <line x1="0" y1="6" x2="104" y2="6" />
      <path d="M120 1 L123 6 L120 11 L117 6 Z" />
      <circle cx="110" cy="6" r="1.4" /><circle cx="130" cy="6" r="1.4" />
      <line x1="136" y1="6" x2="240" y2="6" />
    </svg>
  );
}
