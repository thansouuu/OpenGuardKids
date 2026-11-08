// File: src/components/Charts.jsx
// FE-09: chart.js nặng nên tách riêng, ParentPortal chỉ tải file này khi cần vẽ biểu đồ (import động)
import {
  Chart as ChartJS,
  ArcElement,
  Tooltip,
  Legend,
  CategoryScale,
  LinearScale,
  BarElement,
} from 'chart.js';

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement);

export { Doughnut, Bar } from 'react-chartjs-2';
