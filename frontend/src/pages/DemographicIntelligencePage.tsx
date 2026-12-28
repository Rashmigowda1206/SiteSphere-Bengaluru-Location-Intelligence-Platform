import React from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { Users, Home, TrendingUp, Maximize2 } from 'lucide-react';
import { api, fmtNumber, LOCATION_LABEL } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { PageHeader, KpiCard, DisclosureBanner, ProvenanceBadge, SkeletonGrid, ErrorState } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

export function DemographicIntelligencePage() {
  const { selectedZone } = useLocationContext();

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['demographics', selectedZone],
    queryFn: async () => (await api.get('/demographics', { params: { zone: selectedZone } })).data,
  });

  const { data: zonePop } = useQuery({
    queryKey: ['demographics-zone'],
    queryFn: async () => (await api.get('/demographics/population')).data,
  });

  const { data: popLayer } = useQuery({
    queryKey: ['map-pop-density', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'population_density', zone: selectedZone } })).data,
  });

  if (isLoading) return <div className="space-y-5"><PageHeader title="Demographic Intelligence" description="Loading Census 2011 records..." /><SkeletonGrid /></div>;
  if (isError || !data) return <ErrorState message="Failed to load demographic data." onRetry={() => refetch()} />;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Demographic Intelligence"
        description="Official historical Census 2011 & 2001 ward-level population, households, density, and decadal growth across Bengaluru BBMP 198 wards."
        badge={LOCATION_LABEL}
        actions={<ProvenanceBadge classification="OFFICIAL DATA" />}
      />

      <DisclosureBanner tone="warning" title="Historical Census Disclosure" message={data.vintage_disclosure} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Population (Census 2011)" value={fmtNumber(s.total_population_2011)} subtext={`Up from ${fmtNumber(s.total_population_2001)} in 2001`} icon={Users} accent="blue" />
        <KpiCard label="Households (Census 2011)" value={fmtNumber(s.total_households_2011)} subtext={`Avg ${s.avg_household_size} persons / household`} icon={Home} accent="teal" />
        <KpiCard label="Decadal Growth (2001–11)" value={`+${s.decadal_growth_pct}%`} subtext="Historical municipal baseline" icon={TrendingUp} accent="green" />
        <KpiCard label="Mean Pop Density (2011)" value={`${fmtNumber(s.mean_density_per_sq_km)}/km²`} subtext={`Recomputed using EPSG:32643 areas`} icon={Maximize2} accent="purple" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 sitesphere-card p-4">
          <div className="mb-2 px-1">
            <h3 className="text-[15px] font-bold font-display text-[#17243A]">Population Density Choropleth (People / km², Census 2011)</h3>
            <p className="text-xs text-[#78869B]">Hover or click any BBMP 198-ward polygon for exact historical figures</p>
          </div>
          <BengaluruInteractiveMap height="430px" activeLayer="population_density" choroplethData={popLayer} />
        </div>

        <div className="xl:col-span-5 sitesphere-card p-5 flex flex-col gap-4">
          <div>
            <h3 className="text-[15px] font-bold font-display text-[#17243A]">2001 vs. 2011 Population by Zone</h3>
            <p className="text-xs text-[#78869B] mb-2">BBMP municipal ward aggregation</p>
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={(zonePop?.zones || []).map((z: any) => ({ ...z, short: z.zone.replace(' Bengaluru', '') }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
                <XAxis dataKey="short" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 10 }} tickFormatter={(v) => `${(v / 1_000_000).toFixed(1)}M`} />
                <Tooltip formatter={(v: any) => fmtNumber(Number(v))} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="population_2001" name="Census 2001" fill="#BFD4FA" radius={[4, 4, 0, 0]} />
                <Bar dataKey="population_2011" name="Census 2011" fill="#3267DB" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="p-3.5 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
            <h4 className="text-xs font-bold text-[#17243A] mb-1.5">Transparently Unavailable Demographic Fields</h4>
            <ul className="text-[11.5px] text-[#526074] list-disc list-inside space-y-1">
              {data.unavailable_fields.map((u: string, idx: number) => (
                <li key={idx}>{u}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Ward Demographic Breakdown (Sorted by 2011 Density)</h3>
        <div className="overflow-x-auto max-h-[420px]">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-white border-b border-[#E5EAF1] text-left uppercase tracking-wider text-[#78869B]">
              <tr>
                <th className="py-2.5 px-3">Ward</th>
                <th className="py-2.5 px-3">Zone</th>
                <th className="py-2.5 px-3 text-right">Area (km²)</th>
                <th className="py-2.5 px-3 text-right">Pop 2011</th>
                <th className="py-2.5 px-3 text-right">Growth 01–11</th>
                <th className="py-2.5 px-3 text-right">Households</th>
                <th className="py-2.5 px-3 text-right">Density /km²</th>
                <th className="py-2.5 px-3 text-right">Purch. Proxy</th>
                <th className="py-2.5 px-3 text-right">Income INR</th>
              </tr>
            </thead>
            <tbody>
              {data.items.slice(0, 80).map((r: any) => (
                <tr key={r.neighbourhood_id} className="border-b border-[#F1F5F9] hover:bg-[#F7F9FC]">
                  <td className="py-2 px-3 font-semibold text-[#17243A]">{r.name}</td>
                  <td className="py-2 px-3 text-[#526074]">{r.zone}</td>
                  <td className="py-2 px-3 text-right">{r.area_sq_km}</td>
                  <td className="py-2 px-3 text-right font-medium">{fmtNumber(r.population_2011)}</td>
                  <td className="py-2 px-3 text-right text-[#20A779]">+{r.growth_2001_2011_pct ?? 0}%</td>
                  <td className="py-2 px-3 text-right">{fmtNumber(r.households_2011)}</td>
                  <td className="py-2 px-3 text-right font-semibold text-[#3267DB]">{fmtNumber(r.density_2011)}</td>
                  <td className="py-2 px-3 text-right">{r.purchasing_power_proxy?.toFixed(1)}</td>
                  <td className="py-2 px-3 text-right text-[#78869B]">N/A</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
