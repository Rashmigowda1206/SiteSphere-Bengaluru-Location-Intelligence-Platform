import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Crosshair, MapPin, ShieldCheck, AlertTriangle } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { api, fmtNumber, LOCATION_LABEL } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { useAuth } from '../contexts/AuthContext';
import { PageHeader, KpiCard, DisclosureBanner, SkeletonGrid, ErrorState } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

export function CompetitionAnalysisPage() {
  const { selectedZone } = useLocationContext();
  const { user } = useAuth();
  const qc = useQueryClient();
  const [category, setCategory] = useState('all_retail');
  const [mapMode, setMapMode] = useState<'competitors' | 'competitor_heatmap'>('competitors');

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['competition', category, selectedZone],
    queryFn: async () => (await api.get('/competition', { params: { category, zone: selectedZone, limit: 350 } })).data,
  });

  const { data: clusters } = useQuery({
    queryKey: ['competition-clusters'],
    queryFn: async () => (await api.get('/competition/clusters')).data,
  });

  const { data: density } = useQuery({
    queryKey: ['competition-density', category],
    queryFn: async () => (await api.get('/competition/density', { params: { category } })).data,
  });

  const { data: mapPts } = useQuery({
    queryKey: ['comp-map-pts', mapMode, category, selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: mapMode, category, zone: selectedZone, limit: 1200 } })).data,
  });

  const verifyMutation = useMutation({
    mutationFn: async ({ id, status }: { id: number; status: string }) =>
      api.patch(`/competition/${id}/verify`, null, { params: { status } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['competition'] }),
  });

  if (isLoading) return <div className="space-y-5"><PageHeader title="Competition Analysis" description="Mapping Bengaluru retail competitors..." /><SkeletonGrid /></div>;
  if (isError || !data) return <ErrorState message="Failed to load competition intelligence." onRetry={() => refetch()} />;

  const densItems = density?.items || [];
  const underserved = densItems.filter((i: any) => i.intensity.includes('Low')).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Competition Analysis"
        description="Competitor density, nearest-competitor distances, DBSCAN spatial hotspot clustering (EPSG:32643), and underserved ward detection across Bengaluru."
        badge={LOCATION_LABEL}
        actions={
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="h-9 px-3 rounded-xl bg-white border border-[#E5EAF1] text-xs font-semibold text-[#17243A]"
          >
            <option value="all_retail">All Retail Categories</option>
            {data.categories.map((c: any) => (
              <option key={c.slug} value={c.slug}>{c.name} ({c.competitor_count})</option>
            ))}
          </select>
        }
      />

      <DisclosureBanner tone="warning" title="POI Verification Caveat" message={data.caveat} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Mapped Competitor Outlets" value={fmtNumber(data.total)} subtext={category === 'all_retail' ? 'All retail categories' : category} icon={Crosshair} accent="critical" />
        <KpiCard label="DBSCAN Hotspot Clusters" value={fmtNumber(clusters?.num_clusters)} subtext={`${fmtNumber(clusters?.total_clustered_pois)} clustered POIs`} icon={MapPin} accent="purple" />
        <KpiCard label="Isolated / Noise POIs" value={fmtNumber(clusters?.noise_pois)} subtext="Outside dense 600m clusters" icon={AlertTriangle} accent="warning" />
        <KpiCard label="Low-Density Wards" value={fmtNumber(underserved)} subtext="< 4 mapped outlets per km²" icon={ShieldCheck} accent="green" />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 sitesphere-card p-4">
          <div className="flex items-center justify-between mb-2 px-1">
            <div>
              <h3 className="text-[15px] font-bold font-display text-[#17243A]">Competitor Distribution & Hotspot Map</h3>
              <p className="text-xs text-[#78869B]">Red = DBSCAN Cluster Member | Amber = Isolated Outlet</p>
            </div>
            <div className="flex gap-1.5">
              <button onClick={() => setMapMode('competitors')} className={`px-2.5 py-1 rounded-lg text-xs font-medium ${mapMode === 'competitors' ? 'bg-[#3267DB] text-white' : 'bg-[#F7F9FC] text-[#526074]'}`}>Points</button>
              <button onClick={() => setMapMode('competitor_heatmap')} className={`px-2.5 py-1 rounded-lg text-xs font-medium ${mapMode === 'competitor_heatmap' ? 'bg-[#3267DB] text-white' : 'bg-[#F7F9FC] text-[#526074]'}`}>KDE Heatmap</button>
            </div>
          </div>
          <BengaluruInteractiveMap
            height="430px"
            activeLayer={mapMode === 'competitor_heatmap' ? 'competitor_heatmap' : 'suitability_score'}
            pointsData={mapMode === 'competitors' ? mapPts : undefined}
            heatmapPoints={mapMode === 'competitor_heatmap' ? mapPts?.points : undefined}
          />
        </div>

        <div className="xl:col-span-5 sitesphere-card p-5">
          <h3 className="text-[15px] font-bold font-display text-[#17243A]">Top Saturated Wards (Outlets / km²)</h3>
          <p className="text-xs text-[#78869B] mb-3">Computed using true EPSG:32643 BBMP ward areas</p>
          <ResponsiveContainer width="100%" height={360}>
            <BarChart data={densItems.slice(0, 12)} layout="vertical" margin={{ left: 20, right: 12 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis type="number" tick={{ fontSize: 10 }} />
              <YAxis type="category" dataKey="name" width={100} tick={{ fontSize: 10 }} />
              <Tooltip />
              <Bar dataKey="density_per_sq_km" name="Competitors / km²" fill="#E65B6A" radius={[0, 5, 5, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* DBSCAN Cluster Summary */}
      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-1">Largest DBSCAN Competitor Clusters</h3>
        <p className="text-xs text-[#78869B] mb-3">{clusters?.method}</p>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          {(clusters?.clusters || []).slice(0, 8).map((cl: any) => (
            <div key={cl.cluster_id} className="p-3.5 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#17243A]">Cluster #{cl.cluster_id}</span>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-[#FDECEF] text-[#E65B6A]">{cl.size} POIs</span>
              </div>
              <div className="text-[11px] text-[#526074] mt-1">{cl.dominant_zone} • <span className="capitalize">{cl.dominant_category.replace(/_/g, ' ')}</span></div>
              <div className="text-[10.5px] text-[#78869B] mt-1.5 truncate">{cl.sample_names.slice(0, 3).join(', ')}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Competitor Directory with Verification Actions */}
      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Competitor POI Directory (Sample {data.returned} of {fmtNumber(data.total)})</h3>
        <div className="overflow-x-auto max-h-[380px]">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-white border-b border-[#E5EAF1] text-left uppercase tracking-wider text-[#78869B]">
              <tr>
                <th className="py-2.5 px-3">Business Name</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Ward</th>
                <th className="py-2.5 px-3">Zone</th>
                <th className="py-2.5 px-3">Cluster</th>
                <th className="py-2.5 px-3">Status</th>
                {user && ['Administrator', 'Analyst'].includes(user.role) && <th className="py-2.5 px-3 text-right">Verify</th>}
              </tr>
            </thead>
            <tbody>
              {data.items.slice(0, 60).map((c: any) => (
                <tr key={c.id} className="border-b border-[#F1F5F9] hover:bg-[#F7F9FC]">
                  <td className="py-2 px-3 font-semibold text-[#17243A]">{c.name}</td>
                  <td className="py-2 px-3 capitalize text-[#526074]">{c.category_slug.replace(/_/g, ' ')}</td>
                  <td className="py-2 px-3 text-[#526074]">{c.neighbourhood_name}</td>
                  <td className="py-2 px-3 text-[#526074]">{c.zone}</td>
                  <td className="py-2 px-3">{c.cluster_id !== null && c.cluster_id >= 0 ? `#${c.cluster_id}` : 'Isolated'}</td>
                  <td className="py-2 px-3">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${c.verification_status === 'verified' ? 'bg-[#E8F7F2] text-[#20A779]' : c.verification_status === 'closed_reported' ? 'bg-[#FDECEF] text-[#E65B6A]' : 'bg-[#F1F5F9] text-[#526074]'}`}>
                      {c.verification_status}
                    </span>
                  </td>
                  {user && ['Administrator', 'Analyst'].includes(user.role) && (
                    <td className="py-2 px-3 text-right">
                      <button
                        onClick={() => verifyMutation.mutate({ id: c.id, status: c.verification_status === 'verified' ? 'unverified_osm' : 'verified' })}
                        className="text-[11px] font-semibold text-[#3267DB] hover:underline"
                      >
                        {c.verification_status === 'verified' ? 'Unmark' : 'Verify'}
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
