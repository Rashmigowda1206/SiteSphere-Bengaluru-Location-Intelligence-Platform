import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  ZAxis,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import { Store, Layers, TrendingUp, Building2 } from 'lucide-react';
import { api, fmtNumber, LOCATION_LABEL } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { PageHeader, KpiCard, SkeletonGrid, ErrorState } from '../components/UIPrimitives';

const SEG_COLORS = ['#3267DB', '#37B99B', '#6B4CE6', '#F2A541', '#E65B6A', '#24AFA5'];

export function MarketAnalysisPage() {
  const { selectedZone } = useLocationContext();
  const [segmentFilter, setSegmentFilter] = useState('All');

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['market-analysis', selectedZone],
    queryFn: async () => (await api.get('/market/analysis', { params: { zone: selectedZone } })).data,
  });

  if (isLoading) return <div className="space-y-5"><PageHeader title="Market Analysis" description="Analysing Bengaluru retail concentration..." /><SkeletonGrid /></div>;
  if (isError || !data) return <ErrorState message="Failed to load market analysis." onRetry={() => refetch()} />;

  const items = data.items.filter((i: any) => segmentFilter === 'All' || i.market_segment === segmentFilter);
  const totalPois = data.items.reduce((acc: number, r: any) => acc + r.retail_poi_count, 0);
  const totalMalls = data.items.reduce((acc: number, r: any) => acc + r.shopping_centres, 0);
  const avgGap = (data.items.reduce((acc: number, r: any) => acc + r.demand_gap_score, 0) / Math.max(data.items.length, 1)).toFixed(1);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Bengaluru Market Analysis"
        description="Area-wise retail distribution, commercial concentration, K-Means market segmentation, saturation balance, and estimated demand gaps."
        badge={LOCATION_LABEL}
        actions={
          <select
            value={segmentFilter}
            onChange={(e) => setSegmentFilter(e.target.value)}
            className="h-9 px-3 rounded-xl bg-white border border-[#E5EAF1] text-xs font-semibold text-[#17243A]"
          >
            <option value="All">All K-Means Segments</option>
            {data.segments.map((s: any) => (
              <option key={s.segment} value={s.segment}>{s.segment} ({s.count})</option>
            ))}
          </select>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Wards Analysed" value={fmtNumber(items.length)} subtext="BBMP 198-ward spatial join" icon={Layers} accent="blue" />
        <KpiCard label="Mapped Commercial POIs" value={fmtNumber(totalPois)} subtext="OpenStreetMap extract" icon={Store} accent="teal" />
        <KpiCard label="Shopping Centres / Malls" value={fmtNumber(totalMalls)} subtext="Major retail plazas mapped" icon={Building2} accent="purple" />
        <KpiCard label="Avg Demand Gap Index" value={`${avgGap}/100`} subtext="Estimated demand minus saturation" icon={TrendingUp} accent="green" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="sitesphere-card p-5">
          <h3 className="text-[15px] font-bold font-display text-[#17243A]">K-Means Market Segments</h3>
          <p className="text-xs text-[#78869B] mb-3">Unsupervised ward segmentation (Scikit-learn)</p>
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={data.segments} dataKey="count" nameKey="segment" innerRadius={52} outerRadius={84} paddingAngle={2}>
                {data.segments.map((_: any, i: number) => (
                  <Cell key={i} fill={SEG_COLORS[i % SEG_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 10.5 }} />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="sitesphere-card p-5 lg:col-span-2">
          <h3 className="text-[15px] font-bold font-display text-[#17243A]">Retail Category Distribution (Bengaluru OSM)</h3>
          <p className="text-xs text-[#78869B] mb-3">Mapped business points across OpenStreetMap categories</p>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data.category_distribution.slice(0, 12)} margin={{ bottom: 26, left: -10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#526074' }} angle={-22} textAnchor="end" interval={0} />
              <YAxis tick={{ fontSize: 11, fill: '#78869B' }} />
              <Tooltip />
              <Bar dataKey="count" name="Mapped POIs" fill="#3267DB" radius={[5, 5, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A]">Estimated Demand vs. Market Saturation Matrix</h3>
        <p className="text-xs text-[#78869B] mb-3">Top-left quadrant highlights high estimated demand with lower mapped retail saturation</p>
        <ResponsiveContainer width="100%" height={300}>
          <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
            <XAxis type="number" dataKey="saturation_score" name="Saturation Score" domain={[0, 100]} tick={{ fontSize: 11 }} label={{ value: 'Market Saturation (0–100)', position: 'insideBottom', offset: -5, fontSize: 11 }} />
            <YAxis type="number" dataKey="estimated_demand" name="Est. Demand" domain={[0, 100]} tick={{ fontSize: 11 }} label={{ value: 'Est. Demand', angle: -90, position: 'insideLeft', fontSize: 11 }} />
            <ZAxis type="number" dataKey="retail_poi_count" range={[35, 320]} name="POIs" />
            <Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(v: any) => fmtNumber(Number(v), 1)} labelFormatter={(_, p) => p?.[0]?.payload?.name || ''} />
            <Scatter name="Bengaluru Wards" data={items.slice(0, 120)} fill="#37B99B" fillOpacity={0.75} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>

      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Ward-Level Demand Gap & Concentration Table</h3>
        <div className="overflow-x-auto max-h-[420px]">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-white border-b border-[#E5EAF1] text-left uppercase tracking-wider text-[#78869B]">
              <tr>
                <th className="py-2.5 px-3">Ward</th>
                <th className="py-2.5 px-3">Zone</th>
                <th className="py-2.5 px-3">Market Segment</th>
                <th className="py-2.5 px-3 text-right">POIs/km²</th>
                <th className="py-2.5 px-3 text-right">Comp./km²</th>
                <th className="py-2.5 px-3 text-right">Saturation</th>
                <th className="py-2.5 px-3 text-right">Demand Gap</th>
                <th className="py-2.5 px-3 text-right">Suitability</th>
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 60).map((r: any) => (
                <tr key={r.neighbourhood_id} className="border-b border-[#F1F5F9] hover:bg-[#F7F9FC]">
                  <td className="py-2 px-3 font-semibold text-[#17243A]">{r.name}</td>
                  <td className="py-2 px-3 text-[#526074]">{r.zone}</td>
                  <td className="py-2 px-3 text-[#526074]">{r.market_segment}</td>
                  <td className="py-2 px-3 text-right">{r.business_density}</td>
                  <td className="py-2 px-3 text-right">{r.competitor_density}</td>
                  <td className="py-2 px-3 text-right">{r.saturation_score}</td>
                  <td className="py-2 px-3 text-right font-semibold text-[#20A779]">{r.demand_gap_score}</td>
                  <td className="py-2 px-3 text-right font-bold text-[#3267DB]">{r.suitability_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
