import { useEffect, useState } from 'react';
import type { BirthProfileInput, Chart, Tradition } from '../../../../packages/shared/src/types';
import { useI18n } from '../i18n';
import { ErrorNote, Segmented, Spinner } from '../components/ui';
import { ChartDetails } from './ChartPage';

export function BrowserChart({ birth, tradition, setTradition, back }: {
  birth: BirthProfileInput; tradition: Tradition; setTradition: (s: Tradition) => void; back: () => void;
}) {
  const { t } = useI18n();
  const [houseSystem, setHouseSystem] = useState<'placidus' | 'whole_sign' | 'equal'>('placidus');
  const [chart, setChart] = useState<Chart | null>(null);
  const [error, setError] = useState('');
  const [attempt, retry] = useState(0);
  useEffect(() => {
    setChart(null);
    setError('');
    const worker = new Worker(new URL('assets/engine/chart-worker.js', document.baseURI));
    worker.onmessage = ({data}) => {
      if (data.error) setError(data.error.split('\n').filter(Boolean).pop());
      else setChart(data.chart);
      worker.terminate();
    };
    worker.onerror = e => { setError(e.message || t('common.retry')); worker.terminate(); };
    worker.postMessage({tradition, houseSystem, birth: {
      date: birth.birth_date, time: birth.birth_time, latitude: birth.latitude, longitude: birth.longitude,
      timezone: birth.timezone, place_label: birth.place_label, time_accuracy: birth.time_accuracy,
      uncertainty_minutes: birth.uncertainty_minutes,
    }});
    return () => worker.terminate();
  }, [birth, tradition, houseSystem, attempt]);
  return <main className="page chart-page" id="main">
    <header className="page-head"><div><p className="eyebrow">{t('chart.title')}</p><h1 className="display-sm">{birth.name}</h1></div>
      <Segmented label={t('chat.tradition')} value={tradition} onChange={setTradition}
        options={[{value:'western', label:t('common.western')}, {value:'vedic', label:t('common.vedic')}]} />
    </header>
    {error ? <ErrorNote message={error} onRetry={() => retry(n => n + 1)} /> : chart
      ? <ChartDetails chart={chart} houseSystem={houseSystem} setHouseSystem={setHouseSystem} />
      : <Spinner />}
    <button className="btn btn-quiet" onClick={back}>{t('common.back')}</button>
  </main>;
}
