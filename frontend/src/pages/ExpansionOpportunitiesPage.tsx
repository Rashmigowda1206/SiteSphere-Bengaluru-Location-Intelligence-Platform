import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Sparkles, MapPin, TrainFront, Store, GitCompare, Award } from 'lucide-react';
import { api, fmtNumber, LOCATION_LABEL, suitabilityColor } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { PageHeader, DisclosureBanner, SkeletonGrid, ErrorState } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

export function ExpansionOpportunitiesPage() {
  const { selectedZone, setSelectedPlace } = useLocationContext();
  const navigate = useNavigate();
  const [oppFilter, setOppFilter] = useState('All');

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['expansion', selectedZone, oppFilter],
    queryFn: async () => (await api.get('/expansion/opportunities', { params: { zone: selectedZone, opportunity_type: oppFilter } })).data,
  });

  const { data: recLayer } = useQuery({
    queryKey: ['map-rec-layer', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'recommended_sites', zone: selectedZone } })).data,
  });

  const { data: suitLayer } = useQuery({
    queryKey: ['map-suit-exp', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'suitability_score', zone: selectedZone } })).data,
  });

  if (isLoading) return <div className="space-y-5"><PageHeader title="Expansion Opportunities" description="Ranking candidate Bengaluru store locations..." /><SkeletonGrid /></div>;
  if (isError || !data) return <ErrorState message="Failed to load expansion recommendations." onRetry={() => refetch()} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Expansion Opportunities"
        description="Ranked candidate store zones derived from real OSM commercial anchors and BBMP ward suitability scoring — explaining why each site stands out."
        badge={LOCATION_LABEL}
        actions={
          <select value={oppFilter} onChange={(e) => setOppFilter(e.target.value)} className="h-9 px-3 rounded-xl bg-white border border-[#E5EAF1] text-xs font-semibold">
            <option value="All">All Opportunity Types</option>
            <option value="High-Footfall Commercial Anchor">High-Footfall Commercial Anchor</option>
            <option value="Underserved High-Demand Growth">Underserved High-Demand Growth</option>
            <option value="Transit-Oriented Corridor">Transit-Oriented Corridor</option>
            <option value="Balanced Urban Expansion">Balanced Urban Expansion</option>
          </select>
        }
      />

      {data.own_stores_count === 0 && (
        <DisclosureBanner
          title="Cannibalization Check"
          message="No existing own-brand stores are currently uploaded (0 rows in store_locations). Upload your existing Bengaluru store list via Dataset Management to activate distance-based cannibalization risk scoring."
        />
      )}

      <div className="sitesphere-card p-4">
        <div className="mb-2 px-1">
          <h3 className="text-[15px] font-bold font-display text-[#17243A]">Recommended Expansion Sites Map</h3>
          <p className="text-xs text-[#78869B]">Top {data.total} candidate sites anchored to verified OSM commercial nodes inside Bengaluru</p>
        </div>
        <BengaluruInteractiveMap
          height="430px"
          activeLayer="suitability_score"
          choroplethData={suitLayer}
          overlayRecommended={recLayer}
          onSelectWard={(wid, p) => {
            setSelectedPlace({ neighbourhood_id: wid, name: p?.name || 'Ward', lat: p?.centroid_lat || 12.9716, lon: p?.centroid_lon || 77.5946, zone: p?.zone });
            navigate('/map');
          }}
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {data.items.slice(0, 18).map((r: any) => (
          <div key={r.id} className="sitesphere-card p-5 flex flex-col justify-between gap-3">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="w-7 h-7 rounded-lg bg-[#EAF1FF] text-[#3267DB] text-xs font-extrabold flex items-center justify-center shrink-0">
                    #{r.rank}
                  </span>
                  <div>
                    <h3 className="text-[15px] font-bold text-[#17243A] font-display leading-tight">{r.name}</h3>
                    <div className="text-[11px] text-[#78869B] flex items-center gap-1"><MapPin className="w-3 h-3" /> {r.zone}</div>
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-[20px] font-extrabold font-display leading-none" style={{ color: suitabilityColor(r.suitability_score) }}>
                    {r.suitability_score.toFixed(1)}
                  </div>
                  <div className="text-[10px] text-[#78869B]">/100</div>
                </div>
              </div>

              <div className="mt-2.5 flex items-center gap-1.5 flex-wrap">
                <span className="px-2 py-0.5 rounded-md bg-[#E8F7F2] text-[#20A779] text-[10.5px] font-semibold inline-flex items-center gap-1">
                  <Sparkles className="w-3 h-3" /> {r.opportunity_type}
                </span>
                <span className="px-2 py-0.5 rounded-md bg-[#F7F9FC] border border-[#E5EAF1] text-[#526074] text-[10px] font-medium">
                  Origin: {r.site_origin.replace(/_/g, ' ')}
                </span>
              </div>

              <p className="text-xs text-[#526074] mt-2.5 leading-relaxed">{r.rationale}</p>

              <div className="grid grid-cols-3 gap-2 mt-3 text-[11px]">
                <div className="bg-[#F7F9FC] rounded-lg p-2">
                  <div className="text-[#78869B]">Pop 2011</div>
                  <div className="font-bold text-[#17243A]">{fmtNumber(r.population_2011)}</div>
                </div>
                <div className="bg-[#F7F9FC] rounded-lg p-2">
                  <div className="text-[#78869B] flex items-center gap-0.5"><Store className="w-3 h-3" /> Comp.</div>
                  <div className="font-bold text-[#E65B6A]">{r.competitor_count}</div>
                </div>
                <div className="bg-[#F7F9FC] rounded-lg p-2">
                  <div className="text-[#78869B] flex items-center gap-0.5"><TrainFront className="w-3 h-3" /> Metro</div>
                  <div className="font-bold text-[#17243A]">{r.nearest_metro_km ?? 'N/A'} km</div>
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-[#F1F5F9] flex items-center justify-between gap-2">
              <span className="text-[10.5px] text-[#78869B] truncate">{r.cannibalization_risk}</span>
              <div className="flex gap-1.5 shrink-0">
                <button
                  onClick={() => navigate(`/comparison?add=${r.neighbourhood_id}`)}
                  className="h-8 px-2.5 rounded-lg bg-[#EAF1FF] text-[#3267DB] text-[11px] font-semibold flex items-center gap-1 hover:bg-[#DCE8FF]"
                >
                  <GitCompare className="w-3 h-3" /> Compare
                </button>
                <button
                  onClick={() => {
                    setSelectedPlace({ neighbourhood_id: r.neighbourhood_id, name: r.name, lat: r.lat, lon: r.lon, zone: r.zone });
                    navigate('/map');
                  }}
                  className="h-8 px-2.5 rounded-lg bg-[#3267DB] text-white text-[11px] font-semibold flex items-center gap-1 hover:bg-[#2755BD]"
                >
                  <Award className="w-3 h-3" /> Inspect
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
