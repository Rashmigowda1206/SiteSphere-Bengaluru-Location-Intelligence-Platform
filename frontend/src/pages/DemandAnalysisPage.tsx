import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { TrendingUp, Activity, Upload, BarChart3 } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { api, LOCATION_LABEL } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { PageHeader, KpiCard, DisclosureBanner, ProvenanceBadge, SkeletonGrid, ErrorState } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

export function DemandAnalysisPage() {
  const { selectedZone } = useLocationContext();
  const navigate = useNavigate();

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['demand', selectedZone],
    queryFn: async () => (await api.get('/demand', { params: { zone: selectedZone } })).data,
  });

  const { data: demandLayer } = useQuery({
    queryKey: ['map-demand', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'demand_potential', zone: selectedZone } })).data,
  });

  if (isLoading) return <div className="space-y-5"><PageHeader title="Demand Analysis" description="Estimating market demand indices..." /><SkeletonGrid /></div>;
  if (isError || !data) return <ErrorState message="Failed to load demand analysis." onRetry={() => refetch()} />;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Demand Analysis"
        description="Composite Estimated Demand Index distinguishing measured sales demand from open-data demographic and commercial proxy estimates."
        badge={LOCATION_LABEL}
        actions={
          <button onClick={() => navigate('/datasets')} className="h-9 px-3.5 rounded-xl bg-[#3267DB] text-white text-xs font-semibold flex items-center gap-1.5 hover:bg-[#2755BD]">
            <Upload className="w-3.5 h-3.5" /> Upload Sales Data
          </button>
        }
      />

      <DisclosureBanner tone="warning" title="Estimated vs. Measured Demand" message={data.disclosure} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Areas Evaluated" value={s.areas_analysed} subtext="BBMP 198-ward coverage" icon={BarChart3} accent="blue" />
        <KpiCard label="Measured Demand Areas" value={s.measured_demand_areas} subtext={s.measured_demand_areas === 0 ? 'Upload sales CSV to enable' : 'Backed by uploaded sales'} icon={Activity} accent="green" />
        <KpiCard label="Avg Est. Demand Index" value={`${s.avg_estimated_demand}/100`} subtext="Proxy index (Not INR sales)" icon={TrendingUp} accent="teal" />
        <KpiCard label="Avg Demand Gap Score" value={`${s.avg_demand_gap}/100`} subtext="Demand relative to saturation" icon={TrendingUp} accent="purple" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-6 sitesphere-card p-4">
          <h3 className="text-[15px] font-bold font-display text-[#17243A] px-1">Demand Potential Choropleth (Estimated)</h3>
          <p className="text-xs text-[#78869B] px-1 mb-2">0.35×Pop + 0.30×Purchasing Proxy + 0.20×Commercial + 0.15×Transit</p>
          <BengaluruInteractiveMap height="410px" activeLayer="demand_potential" choroplethData={demandLayer} />
        </div>
        <div className="xl:col-span-6 sitesphere-card p-5">
          <h3 className="text-[15px] font-bold font-display text-[#17243A]">Demand Driver Decomposition (Top 10 Wards)</h3>
          <p className="text-xs text-[#78869B] mb-3">Factor inputs contributing to the Estimated Demand Index</p>
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={data.top_areas.slice(0, 10)} margin={{ bottom: 28, left: -12 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis dataKey="name" tick={{ fontSize: 10 }} angle={-22} textAnchor="end" interval={0} />
              <YAxis tick={{ fontSize: 10 }} domain={[0, 100]} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11, paddingTop: 10 }} />
              <Bar dataKey="population_factor" name="Population" fill="#5A8DEE" radius={[3, 3, 0, 0]} />
              <Bar dataKey="purchasing_proxy_factor" name="Purchasing Proxy" fill="#6B4CE6" radius={[3, 3, 0, 0]} />
              <Bar dataKey="commercial_activity_factor" name="Commercial" fill="#37B99B" radius={[3, 3, 0, 0]} />
              <Bar dataKey="accessibility_factor" name="Accessibility" fill="#F2A541" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Estimated Demand Rankings</h3>
        <div className="overflow-x-auto max-h-[420px]">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-white border-b border-[#E5EAF1] text-left uppercase tracking-wider text-[#78869B]">
              <tr>
                <th className="py-2.5 px-3">Ward</th>
                <th className="py-2.5 px-3">Zone</th>
                <th className="py-2.5 px-3">Demand Type</th>
                <th className="py-2.5 px-3 text-right">Est. Demand</th>
                <th className="py-2.5 px-3 text-right">Measured</th>
                <th className="py-2.5 px-3 text-right">Demand Gap</th>
                <th className="py-2.5 px-3">Affluence Proxy Tier</th>
              </tr>
            </thead>
            <tbody>
              {data.top_areas.slice(0, 75).map((r: any) => (
                <tr key={r.neighbourhood_id} className="border-b border-[#F1F5F9] hover:bg-[#F7F9FC]">
                  <td className="py-2 px-3 font-semibold text-[#17243A]">{r.name}</td>
                  <td className="py-2 px-3 text-[#526074]">{r.zone}</td>
                  <td className="py-2 px-3"><ProvenanceBadge classification={r.classification} /></td>
                  <td className="py-2 px-3 text-right font-bold text-[#3267DB]">{r.estimated_demand_score}</td>
                  <td className="py-2 px-3 text-right text-[#78869B]">{r.measured_demand_score ?? 'N/A'}</td>
                  <td className="py-2 px-3 text-right font-semibold text-[#20A779]">{r.demand_gap_score}</td>
                  <td className="py-2 px-3 text-[#526074]">{r.affluence_tier}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
