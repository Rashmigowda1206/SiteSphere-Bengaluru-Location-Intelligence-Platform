import axios from 'axios';

export const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('sitesphere_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err?.response?.status === 401 && localStorage.getItem('sitesphere_token')) {
      localStorage.removeItem('sitesphere_token');
      localStorage.removeItem('sitesphere_user');
    }
    return Promise.reject(err);
  }
);

export const LOCATION_LABEL = 'BENGALURU | KARNATAKA | INDIA';
export const BENGALURU_CENTER: [number, number] = [12.9716, 77.5946];
export const BENGALURU_ZOOM = 11;
export const BENGALURU_ZONES = [
  'All',
  'Central Bengaluru',
  'East Bengaluru',
  'South Bengaluru',
  'North Bengaluru',
  'West Bengaluru',
];

export const CLASSIFICATION_BADGE_STYLES: Record<string, string> = {
  'OFFICIAL DATA': 'bg-[#E8F7F2] text-[#20A779] border-[#BFE8D8]',
  'OPEN DATA': 'bg-[#EAF1FF] text-[#3267DB] border-[#C6DAFF]',
  'THIRD-PARTY DATA': 'bg-[#F0EDFF] text-[#6B4CE6] border-[#D7CEFF]',
  'USER-UPLOADED DATA': 'bg-[#FFF5E6] text-[#B87314] border-[#F6DAB0]',
  'ESTIMATED DATA': 'bg-[#FEF3C7]/60 text-[#92400E] border-[#FDE68A]',
  'SYNTHETIC DEMONSTRATION DATA': 'bg-[#FDECEF] text-[#E65B6A] border-[#F8C6CD]',
};

export function suitabilityColor(score: number | null | undefined): string {
  const s = score ?? 0;
  if (s >= 80) return '#20A779';
  if (s >= 65) return '#3267DB';
  if (s >= 45) return '#F2A541';
  return '#E65B6A';
}

export function fmtNumber(val: number | null | undefined, digits = 0): string {
  if (val === null || val === undefined || Number.isNaN(val)) return 'N/A';
  return val.toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function choroplethColor(val: number, min: number, max: number, layer: string): string {
  const t = max > min ? Math.max(0, Math.min(1, (val - min) / (max - min))) : 0.5;
  if (layer === 'market_saturation') {
    const stops = ['#E8F7F2', '#FDE68A', '#F2A541', '#EB7F63', '#E65B6A'];
    return stops[Math.min(4, Math.floor(t * 5))];
  }
  if (layer === 'population_density') {
    const stops = ['#EAF1FF', '#BFD4FA', '#7BA4F0', '#3267DB', '#1B3F99'];
    return stops[Math.min(4, Math.floor(t * 5))];
  }
  if (layer === 'income_affluence') {
    const stops = ['#F0EDFF', '#D2C8FB', '#A08DF2', '#6B4CE6', '#4629B3'];
    return stops[Math.min(4, Math.floor(t * 5))];
  }
  const stops = ['#E65B6A', '#F2A541', '#5A8DEE', '#37B99B', '#20A779'];
  return stops[Math.min(4, Math.floor(t * 5))];
}
