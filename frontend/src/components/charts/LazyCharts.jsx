// File: src/components/LazyCharts.jsx
// chart.js nặng, chỉ tải khi có biểu đồ cần vẽ (FE-09)
import { lazy, Suspense } from 'react';

const LazyDoughnut = lazy(() => import('./Charts').then((m) => ({ default: m.Doughnut })));
const LazyBar = lazy(() => import('./Charts').then((m) => ({ default: m.Bar })));

export const Doughnut = (props) => (
  <Suspense fallback={null}>
    <LazyDoughnut {...props} />
  </Suspense>
);

export const Bar = (props) => (
  <Suspense fallback={null}>
    <LazyBar {...props} />
  </Suspense>
);
