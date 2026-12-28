import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { GitCompare, Save, Trophy, X } from 'lucide-react';
import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  Legend,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
} from 'recharts';
import { api, fmtNumber, LOCATION_LABEL, suitabilityColor } from '../lib/api';
import { PageHeader, EmptyState } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

const SITE_COLORS = ['#3267DB', '#20A779', '#6B4CE6', '#F2A541', '#E65B6A'];

export function SiteComparisonPage() {
  const [params] = useSearchParams();
  const qc = useQueryClient();
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [title, setTitle] = useState('Bengaluru Shortlist Comparison');
  const [savedResult, setSavedResult] = useState<any | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const { data: nbhds } = useQuery({
    queryKey: ['nbhds-all-select'],
    queryFn: async () => (await api.get('/geo/neighbourhoods', { params: { limit: 220 } })).data,
  });

  const { data: savedList } = useQuery({
    queryKey: ['comparisons-list'],
    queryFn: async () => (await api.get('/comparison')).data,
  });

  useEffect(() => {
    const addParam = params.get('add');
    if (addParam && nbhds?.items?.length) {
      const idNum = Number(addParam);
      if (idNum && !selectedIds.includes(idNum)) {
        setSelectedIds((prev) => [...prev, idNum].slice(0, 5));
      }
    } else if (selectedIds.length === 0 && nbhds?.items?.length >= 3) {
      // Pre-select 3 famous Bengaluru wards if available for immediate visual clarity
      const hubs = nbhds.items.filter((i: any) =>
        ['Koramangala', 'Indiranagar', 'Whitefield', 'Jayanagar', 'HSR Layout'].some((h) => i.name.toLowerCase().includes(h.toLowerCase()))
      );
      if (hubs.length >= 2) {
        setSelectedIds(hubs.slice(0, 3).map((h: any) => h.id));
      } else {
        setSelectedIds(nbhds.items.slice(0, 3).map((h: any) => h.id));
      }
    }
  }, [params, nbhds?.items?.length]);

  const saveMutation = useMutation({
    mutationFn: async () => (await api.post('/comparison', { title, location_ids: selectedIds })).data,
    onSuccess: (res) => {
      setSavedResult(res);
      setMsg(`Comparison "${res.title}" saved to database (ID #${res.id}).`);
      qc.invalidateQueries({ queryKey: ['comparisons-list'] });
    },
    onError: (e: any) => setMsg(e?.response?.data?.detail || 'Could not save comparison.'),
  });

  const activeSites = (nbhds?.items || []).filter((i: any) => selectedIds.includes(i.id)).sort((a: any, b: any) => (b.suitability_score || 0) - (a.suitability_score || 0));

  const radarData = [
    { factor: 'Population' },
    { factor: 'Purch. Proxy' },
    { factor: 'Accessibility' },
    { factor: 'Demand' },
    { factor: 'Suitability' },
  ].map((row) => {
    const out: any = { factor: row.factor };
    activeSites.forEach((s: any) => {
      if (row.factor === 'Population') out[s.name] = Math.min(100, Math.round((s.population_density_2011 || 0) / 600));
      if (row.factor === 'Purch. Proxy') out[s.name] = Number((s.purchasing_power_proxy || 0).toFixed(1));
      if (row.factor === 'Accessibility') out[s.name] = Number((s.accessibility_score || 0).toFixed(1));
      if (row.factor === 'Demand') out[s.name] = Number((s.estimated_demand_score || 0).toFixed(1));
      if (row.factor === 'Suitability') out[s.name] = Number((s.suitability_score || 0).toFixed(1));
    });
    return out;
  });

  const markerFC = {
    layer: 'recommended_sites',
    features: activeSites.map((s: any, idx: number) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [s.centroid_lon, s.centroid_lat] },
      properties: { id: s.id, rank: idx + 1, name: s.name, zone: s.zone, score: s.suitability_score, opportunity_type: s.suitability_category, site_name: s.name },
    })),
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Site Comparison"
        description="Compare up to five candidate Bengaluru locations side-by-side across demographics, purchasing proxy, accessibility, competition, demand, and suitability."
        badge={LOCATION_LABEL}
      />

      {/* Selector Bar */}
      <div className="sitesphere-card p-4 space-y-3">
        <div className="flex flex-col md:flex-row gap-3 md:items-center justify-between">
          <div className="flex items-center gap-2 flex-wrap flex-1">
            <select
              onChange={(e) => {
                const val = Number(e.target.value);
                if (val && !selectedIds.includes(val) && selectedIds.length < 5) {
                  setSelectedIds([...selectedIds, val]);
                }
                e.target.value = '';
              }}
              className="h-9 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium min-w-[240px]"
            >
              <option value="">+ Add Bengaluru Ward ({selectedIds.length}/5 selected)</option>
              {(nbhds?.items || []).map((n: any) => (
                <option key={n.id} value={n.id}>{n.name} — {n.zone} ({n.suitability_score?.toFixed(1)})</option>
              ))}
            </select>

            {activeSites.map((s: any, i: number) => (
              <span key={s.id} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold text-white" style={{ backgroundColor: SITE_COLORS[i % SITE_COLORS.length] }}>
                {s.name}
                <button onClick={() => setSelectedIds(selectedIds.filter((id) => id !== s.id))}><X className="w-3 h-3" /></button>
              </span>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Comparison title"
              className="h-9 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs w-52"
            />
            <button
              disabled={selectedIds.length < 2 || saveMutation.isPending}
              onClick={() => saveMutation.mutate()}
              className="h-9 px-3.5 rounded-xl bg-[#3267DB] text-white text-xs font-semibold flex items-center gap-1.5 hover:bg-[#2755BD] disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" /> Save Comparison
            </button>
          </div>
        </div>
        {msg && <div className="text-xs text-[#3267DB] font-medium">{msg}</div>}
      </div>

      {activeSites.length < 2 ? (
        <EmptyState title="Select at Least 2 Bengaluru Locations" description="Choose up to 5 wards above to render radar, bar, map, and ranking comparisons." />
      ) : (
        <>
          {/* Winner Banner */}
          <div className="sitesphere-card p-4 bg-[#E8F7F2]/60 border-[#BFE8D8] flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-[#20A779] text-white flex items-center justify-center">
                <Trophy className="w-5 h-5" />
              </div>
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#20A779]">Top Ranked in Shortlist</div>
                <div className="text-lg font-bold font-display text-[#17243A]">
                  {activeSites[0].name} <span className="text-sm font-medium text-[#526074]">({activeSites[0].zone})</span>
                </div>
              </div>
            </div>
            <div className="text-2xl font-extrabold font-display" style={{ color: suitabilityColor(activeSites[0].suitability_score) }}>
              {activeSites[0].suitability_score?.toFixed(1)}/100
            </div>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
            <div className="sitesphere-card p-5">
              <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-2">Multi-Factor Radar Chart</h3>
              <ResponsiveContainer width="100%" height={290}>
                <RadarChart data={radarData}>
                  <PolarGrid stroke="#E5EAF1" />
                  <PolarAngleAxis dataKey="factor" tick={{ fontSize: 11, fill: '#526074' }} />
                  <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 9 }} />
                  {activeSites.map((s: any, i: number) => (
                    <Radar key={s.id} name={s.name} dataKey={s.name} stroke={SITE_COLORS[i % SITE_COLORS.length]} fill={SITE_COLORS[i % SITE_COLORS.length]} fillOpacity={0.18} />
                  ))}
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Tooltip />
                </RadarChart>
              </ResponsiveContainer>
            </div>

            <div className="sitesphere-card p-5">
              <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-2">Suitability & Demand Bar Chart</h3>
              <ResponsiveContainer width="100%" height={290}>
                <BarChart data={activeSites}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="suitability_score" name="Suitability" fill="#3267DB" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="estimated_demand_score" name="Est. Demand" fill="#37B99B" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="accessibility_score" name="Accessibility" fill="#6B4CE6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="sitesphere-card p-3">
              <div className="text-xs font-bold text-[#17243A] px-1 mb-1.5">Spatial Comparison Map</div>
              <BengaluruInteractiveMap height="285px" activeLayer="suitability_score" overlayRecommended={markerFC} />
            </div>
          </div>

          <div className="sitesphere-card p-5 overflow-x-auto">
            <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Side-by-Side Comparison Matrix</h3>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[#E5EAF1] text-left text-[#78869B] uppercase">
                  <th className="py-2.5 px-3">Metric</th>
                  {activeSites.map((s: any, i: number) => (
                    <th key={s.id} className="py-2.5 px-3 text-right" style={{ color: SITE_COLORS[i % SITE_COLORS.length] }}>
                      #{i + 1} {s.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  ['Zone', (s: any) => s.zone],
                  ['Area (km²)', (s: any) => s.area_sq_km?.toFixed(2)],
                  ['Pop 2011 (Hist.)', (s: any) => fmtNumber(s.population_2011)],
                  ['Pop Density (/km²)', (s: any) => fmtNumber(s.population_density_2011)],
                  ['Purchasing Power Proxy', (s: any) => `${s.purchasing_power_proxy?.toFixed(1)}/100`],
                  ['Competitor POIs', (s: any) => s.competitor_count],
                  ['All Nearby Businesses', (s: any) => s.business_count],
                  ['Nearest Metro (km)', (s: any) => s.nearest_metro_km ?? 'N/A'],
                  ['BMTC Stops (1 km)', (s: any) => s.bus_stops_1km],
                  ['Est. Demand Score', (s: any) => `${s.estimated_demand_score?.toFixed(1)}/100`],
                  ['Data Quality Score', (s: any) => `${s.data_quality_score?.toFixed(0)}/100`],
                  ['Suitability Score', (s: any) => `${s.suitability_score?.toFixed(1)}/100`],
                ].map(([label, fn]: any) => (
                  <tr key={label} className="border-b border-[#F1F5F9]">
                    <td className="py-2.5 px-3 font-medium text-[#526074]">{label}</td>
                    {activeSites.map((s: any) => (
                      <td key={s.id} className={`py-2.5 px-3 text-right ${label === 'Suitability Score' ? 'font-extrabold text-[#17243A]' : ''}`}>
                        {fn(s)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {(savedList?.items || []).length > 0 && (
        <div className="sitesphere-card p-5">
          <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3 flex items-center gap-2"><GitCompare className="w-4 h-4 text-[#3267DB]" /> Saved Comparisons</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {savedList.items.slice(0, 6).map((c: any) => (
              <div key={c.id} className="p-3.5 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
                <div className="text-xs font-bold text-[#17243A]">{c.title}</div>
                <div className="text-[11px] text-[#78869B] mt-1">{c.sites?.map((s: any) => s.name).join(' vs ')}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
