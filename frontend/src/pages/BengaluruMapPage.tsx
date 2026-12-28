import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Layers,
  X,
  MapPin,
  TrainFront,
  Bus,
  Store,
  AlertTriangle,
  CheckCircle2,
  GitCompare,
  Crosshair,
  Info,
} from 'lucide-react';
import { api, fmtNumber, LOCATION_LABEL, suitabilityColor } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { PageHeader, ProvenanceBadge } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

const PRIMARY_LAYERS = [
  { key: 'suitability_score', label: 'Location Suitability Score' },
  { key: 'population_density', label: 'Population Density (2011)' },
  { key: 'income_affluence', label: 'Purchasing Power Proxy' },
  { key: 'demand_potential', label: 'Demand Potential (Est.)' },
  { key: 'market_saturation', label: 'Market Saturation' },
  { key: 'accessibility', label: 'Transit Accessibility' },
  { key: 'competitor_heatmap', label: 'Competitor KDE Heatmap' },
];

const OVERLAY_OPTIONS = [
  { key: 'recommended_sites', label: 'Recommended Expansion Sites' },
  { key: 'competitors', label: 'Competitor POIs & Clusters' },
  { key: 'existing_retail', label: 'All Existing Retail Stores' },
  { key: 'shopping_centres', label: 'Shopping Centres & Malls' },
  { key: 'commercial_areas', label: 'Commercial Anchors & Hubs' },
  { key: 'metro_lines', label: 'Namma Metro Lines' },
  { key: 'h3_grid', label: 'H3 Spatial Grid (Res 7)' },
  { key: 'bbmp_243_overlay', label: 'BBMP 243-Ward Ref (2022)' },
];

export function BengaluruMapPage() {
  const { selectedZone, selectedPlace, setSelectedPlace } = useLocationContext();
  const navigate = useNavigate();

  const [activeLayer, setActiveLayer] = useState('suitability_score');
  const [pointOverlay, setPointOverlay] = useState<string>('recommended_sites');
  const [showMetro, setShowMetro] = useState(true);
  const [show243, setShow243] = useState(false);
  const [showH3, setShowH3] = useState(false);
  const [category, setCategory] = useState('all_retail');
  const [selectedWardId, setSelectedWardId] = useState<number | null>(selectedPlace?.neighbourhood_id ?? null);
  const [focusCenter, setFocusCenter] = useState<[number, number] | undefined>(
    selectedPlace ? [selectedPlace.lat, selectedPlace.lon] : undefined
  );
  const [bufferMode, setBufferMode] = useState(false);
  const [bufferRadius, setBufferRadius] = useState(1.5);
  const [bufferCoords, setBufferCoords] = useState<{ lat: number; lon: number } | null>(null);

  useEffect(() => {
    if (selectedPlace) {
      setSelectedWardId(selectedPlace.neighbourhood_id);
      setFocusCenter([selectedPlace.lat, selectedPlace.lon]);
    }
  }, [selectedPlace]);

  const choroplethKey = activeLayer === 'competitor_heatmap' ? 'suitability_score' : activeLayer;

  const { data: choroplethData } = useQuery({
    queryKey: ['map-layer', choroplethKey, selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: choroplethKey, zone: selectedZone } })).data,
  });

  const { data: heatData } = useQuery({
    queryKey: ['map-heat', selectedZone, category],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'competitor_heatmap', zone: selectedZone, category } })).data,
    enabled: activeLayer === 'competitor_heatmap',
  });

  const { data: recData } = useQuery({
    queryKey: ['map-rec', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'recommended_sites', zone: selectedZone } })).data,
    enabled: pointOverlay === 'recommended_sites',
  });

  const { data: pointsData } = useQuery({
    queryKey: ['map-pts', pointOverlay, selectedZone, category],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: pointOverlay, zone: selectedZone, category, limit: 1200 } })).data,
    enabled: ['competitors', 'existing_retail', 'shopping_centres', 'commercial_areas'].includes(pointOverlay),
  });

  const { data: metroData } = useQuery({
    queryKey: ['map-metro'],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'metro_lines' } })).data,
    enabled: showMetro,
  });

  const { data: overlay243Data } = useQuery({
    queryKey: ['map-243'],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'bbmp_243_overlay' } })).data,
    enabled: show243,
  });

  const { data: h3Data } = useQuery({
    queryKey: ['map-h3'],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'h3_grid' } })).data,
    enabled: showH3,
  });

  const { data: bufferData } = useQuery({
    queryKey: ['map-buffer', bufferCoords?.lat, bufferCoords?.lon, bufferRadius, category],
    queryFn: async () =>
      (await api.get('/geo/buffer', { params: { lat: bufferCoords!.lat, lon: bufferCoords!.lon, radius_km: bufferRadius, category } })).data,
    enabled: !!bufferCoords && bufferMode,
  });

  const { data: detail, isFetching: loadingDetail } = useQuery({
    queryKey: ['ward-detail', selectedWardId],
    queryFn: async () => (await api.get(`/geo/neighbourhoods/${selectedWardId}`)).data,
    enabled: !!selectedWardId,
  });

  return (
    <div className="space-y-4">
      <PageHeader
        title="Bengaluru Interactive GIS Explorer"
        description="Click any BBMP ward (e.g., Koramangala, Indiranagar, Whitefield, Jayanagar, Hebbal) to inspect historical Census 2011 demographics, OSM competitors, transit accessibility, purchasing proxy, and suitability breakdown."
        badge={LOCATION_LABEL}
        actions={
          <button
            onClick={() => {
              setBufferMode(!bufferMode);
              if (bufferMode) setBufferCoords(null);
            }}
            className={`h-9 px-3.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 border transition ${
              bufferMode
                ? 'bg-[#3267DB] text-white border-[#3267DB]'
                : 'bg-white text-[#17243A] border-[#E5EAF1] hover:border-[#3267DB]'
            }`}
          >
            <Crosshair className="w-3.5 h-3.5" />
            <span>{bufferMode ? `Buffer Tool ON (${bufferRadius} km)` : 'Catchment Buffer Tool'}</span>
          </button>
        }
      />

      {/* Layer Toolbar */}
      <div className="sitesphere-card p-3.5 flex flex-col gap-3">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#78869B] flex items-center gap-1 mr-1">
            <Layers className="w-3.5 h-3.5" /> Primary Layer:
          </span>
          {PRIMARY_LAYERS.map((l) => (
            <button
              key={l.key}
              onClick={() => setActiveLayer(l.key)}
              className={`px-3 py-1.5 rounded-lg text-[12px] font-medium transition border ${
                activeLayer === l.key
                  ? 'bg-[#3267DB] text-white border-[#3267DB]'
                  : 'bg-[#F7F9FC] text-[#526074] border-[#E5EAF1] hover:border-[#3267DB]'
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>

        <div className="flex items-center justify-between gap-3 flex-wrap border-t border-[#F1F5F9] pt-2.5">
          <div className="flex items-center gap-2 flex-wrap">
            <select
              value={pointOverlay}
              onChange={(e) => setPointOverlay(e.target.value)}
              className="h-8 px-2.5 rounded-lg bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium text-[#17243A]"
            >
              <option value="none">No Point Overlay</option>
              {OVERLAY_OPTIONS.slice(0, 5).map((o) => (
                <option key={o.key} value={o.key}>{o.label}</option>
              ))}
            </select>

            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="h-8 px-2.5 rounded-lg bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium text-[#17243A]"
            >
              <option value="all_retail">All Retail Categories</option>
              <option value="supermarket">Supermarkets</option>
              <option value="grocery">Grocery Stores</option>
              <option value="cafe">Cafes</option>
              <option value="restaurant">Restaurants</option>
              <option value="pharmacy">Pharmacies</option>
              <option value="clothing">Clothing Stores</option>
              <option value="electronics">Electronics Stores</option>
              <option value="fitness">Fitness Centres</option>
            </select>

            <label className="inline-flex items-center gap-1.5 text-xs text-[#526074] cursor-pointer ml-1">
              <input type="checkbox" checked={showMetro} onChange={(e) => setShowMetro(e.target.checked)} className="accent-[#3267DB]" />
              Namma Metro
            </label>
            <label className="inline-flex items-center gap-1.5 text-xs text-[#526074] cursor-pointer">
              <input type="checkbox" checked={showH3} onChange={(e) => setShowH3(e.target.checked)} className="accent-[#3267DB]" />
              H3 Grid
            </label>
            <label className="inline-flex items-center gap-1.5 text-xs text-[#526074] cursor-pointer">
              <input type="checkbox" checked={show243} onChange={(e) => setShow243(e.target.checked)} className="accent-[#6B4CE6]" />
              BBMP 243 (2022)
            </label>
          </div>

          {bufferMode && (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-[#3267DB] font-medium">Click map for {bufferRadius} km ring:</span>
              <input
                type="range"
                min={0.5}
                max={4.0}
                step={0.5}
                value={bufferRadius}
                onChange={(e) => setBufferRadius(Number(e.target.value))}
                className="w-24 accent-[#3267DB]"
              />
            </div>
          )}
        </div>
      </div>

      {/* Map + Slide-over Location Inspector */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className={`${selectedWardId ? 'xl:col-span-8' : 'xl:col-span-12'} relative`}>
          <BengaluruInteractiveMap
            height="620px"
            activeLayer={activeLayer}
            choroplethData={choroplethData}
            heatmapPoints={activeLayer === 'competitor_heatmap' ? heatData?.points : undefined}
            overlayRecommended={pointOverlay === 'recommended_sites' ? recData : undefined}
            pointsData={['competitors', 'existing_retail', 'shopping_centres', 'commercial_areas'].includes(pointOverlay) ? pointsData : undefined}
            overlayMetro={showMetro ? metroData : undefined}
            overlay243={show243 ? overlay243Data : undefined}
            h3GridData={showH3 ? h3Data : undefined}
            bufferPolygon={bufferMode ? bufferData?.polygon : undefined}
            focusCenter={focusCenter}
            focusZoom={13}
            selectedWardId={selectedWardId}
            onSelectWard={(wid, props) => {
              if (bufferMode && props?.centroid_lat) {
                setBufferCoords({ lat: props.centroid_lat, lon: props.centroid_lon });
              }
              setSelectedWardId(wid);
            }}
            onMapClick={(lat, lon) => {
              if (bufferMode) setBufferCoords({ lat, lon });
            }}
          />

          {/* Compact Buffer Result Overlay */}
          {bufferMode && bufferData && (
            <div className="absolute bottom-4 left-4 z-[400] bg-white/95 backdrop-blur p-3.5 rounded-xl border border-[#E5EAF1] shadow-md max-w-xs">
              <div className="text-xs font-bold text-[#17243A] flex items-center gap-1.5">
                <Crosshair className="w-3.5 h-3.5 text-[#3267DB]" /> {bufferData.radius_km} km Straight-Line Catchment
              </div>
              <div className="grid grid-cols-2 gap-2 mt-2 text-xs">
                <div className="bg-[#F7F9FC] p-2 rounded-lg">
                  <div className="text-[#78869B] text-[10px]">Competitors</div>
                  <div className="font-bold text-[#E65B6A]">{bufferData.competitors_in_radius}</div>
                </div>
                <div className="bg-[#F7F9FC] p-2 rounded-lg">
                  <div className="text-[#78869B] text-[10px]">All OSM POIs</div>
                  <div className="font-bold text-[#3267DB]">{bufferData.all_businesses_in_radius}</div>
                </div>
              </div>
              <div className="text-[10.5px] text-[#78869B] mt-1.5">
                Nearest competitor: <b>{bufferData.nearest_competitor_km ?? 'N/A'} km</b> • EPSG:32643
              </div>
            </div>
          )}

          {/* Legend */}
          <div className="absolute bottom-4 right-4 z-[400] bg-white/95 backdrop-blur px-3.5 py-2.5 rounded-xl border border-[#E5EAF1] shadow-md text-[11px]">
            <div className="font-semibold text-[#17243A] mb-1">
              {PRIMARY_LAYERS.find((l) => l.key === activeLayer)?.label}
            </div>
            <div className="flex items-center gap-1">
              <span className="text-[#78869B]">{fmtNumber(choroplethData?.meta?.min ?? 0, 0)}</span>
              <div className="w-28 h-2.5 rounded-full" style={{
                background: activeLayer === 'population_density'
                  ? 'linear-gradient(90deg,#EAF1FF,#7BA4F0,#1B3F99)'
                  : activeLayer === 'income_affluence'
                  ? 'linear-gradient(90deg,#F0EDFF,#A08DF2,#4629B3)'
                  : activeLayer === 'market_saturation'
                  ? 'linear-gradient(90deg,#E8F7F2,#F2A541,#E65B6A)'
                  : 'linear-gradient(90deg,#E65B6A,#F2A541,#5A8DEE,#37B99B,#20A779)',
              }} />
              <span className="text-[#78869B]">{fmtNumber(choroplethData?.meta?.max ?? 100, 0)}</span>
            </div>
          </div>
        </div>

        {/* Location Inspector Panel */}
        {selectedWardId && (
          <div className="xl:col-span-4 sitesphere-card p-5 max-h-[620px] overflow-y-auto">
            {loadingDetail || !detail ? (
              <div className="animate-pulse space-y-3">
                <div className="h-6 w-48 bg-[#E5EAF1] rounded" />
                <div className="h-20 bg-[#F1F5F9] rounded-xl" />
                <div className="h-32 bg-[#F1F5F9] rounded-xl" />
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h2 className="text-[19px] font-bold font-display text-[#17243A]">{detail.neighbourhood.name}</h2>
                      <ProvenanceBadge classification="OPEN DATA" />
                    </div>
                    <p className="text-xs text-[#78869B] mt-0.5 flex items-center gap-1">
                      <MapPin className="w-3 h-3" /> {detail.neighbourhood.zone} • Ward {detail.neighbourhood.ward_no} • {detail.neighbourhood.area_sq_km.toFixed(2)} km²
                    </p>
                  </div>
                  <button
                    onClick={() => {
                      setSelectedWardId(null);
                      setSelectedPlace(null);
                    }}
                    className="p-1.5 rounded-lg hover:bg-[#F7F9FC] text-[#78869B]"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                {/* Suitability Score Banner */}
                {detail.suitability && (
                  <div className="p-4 rounded-xl border border-[#E5EAF1] bg-[#F7F9FC] flex items-center justify-between">
                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-[#78869B]">Suitability Score</div>
                      <div className="text-[28px] font-extrabold font-display leading-none mt-1" style={{ color: suitabilityColor(detail.suitability.total_score) }}>
                        {detail.suitability.total_score.toFixed(1)}<span className="text-sm text-[#78869B] font-medium">/100</span>
                      </div>
                      <div className="text-xs font-semibold text-[#17243A] mt-1">{detail.suitability.category_label}</div>
                    </div>
                    <button
                      onClick={() => navigate(`/comparison?add=${detail.neighbourhood.id}`)}
                      className="h-9 px-3 rounded-lg bg-[#EAF1FF] text-[#3267DB] text-xs font-semibold flex items-center gap-1.5 hover:bg-[#DCE8FF]"
                    >
                      <GitCompare className="w-3.5 h-3.5" /> Compare
                    </button>
                  </div>
                )}

                {/* Key Metrics Grid */}
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="p-3 rounded-xl border border-[#E5EAF1]">
                    <div className="text-[#78869B]">Pop 2011 (Hist.)</div>
                    <div className="text-sm font-bold text-[#17243A] mt-0.5">{fmtNumber(detail.population?.census_2011?.total)}</div>
                    <div className="text-[10.5px] text-[#20A779]">+{detail.population?.growth_2001_2011_pct ?? 0}% vs 2001</div>
                  </div>
                  <div className="p-3 rounded-xl border border-[#E5EAF1]">
                    <div className="text-[#78869B]">Purchasing Proxy</div>
                    <div className="text-sm font-bold text-[#6B4CE6] mt-0.5">{detail.purchasing_power?.proxy_score?.toFixed(1)}/100</div>
                    <div className="text-[10.5px] text-[#78869B]">Index (Not INR)</div>
                  </div>
                  <div className="p-3 rounded-xl border border-[#E5EAF1]">
                    <div className="text-[#78869B] flex items-center gap-1"><Store className="w-3 h-3" /> Competitors</div>
                    <div className="text-sm font-bold text-[#E65B6A] mt-0.5">{detail.total_competitors} POIs</div>
                    <div className="text-[10.5px] text-[#78869B]">{detail.total_businesses} total OSM POIs</div>
                  </div>
                  <div className="p-3 rounded-xl border border-[#E5EAF1]">
                    <div className="text-[#78869B] flex items-center gap-1"><TrainFront className="w-3 h-3" /> Metro Access</div>
                    <div className="text-sm font-bold text-[#17243A] mt-0.5">{detail.accessibility?.distance_to_nearest_metro_km ?? 'N/A'} km</div>
                    <div className="text-[10.5px] text-[#78869B] flex items-center gap-1"><Bus className="w-3 h-3" /> {detail.accessibility?.bus_stops_within_1km} stops/1km</div>
                  </div>
                </div>

                {/* Factor Score Bars */}
                {detail.suitability && (
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-wider text-[#78869B] mb-2">Factor Contributions</h3>
                    <div className="space-y-2">
                      {Object.entries(detail.suitability.factor_scores).map(([k, v]: [string, any]) => (
                        <div key={k}>
                          <div className="flex justify-between text-[11.5px] mb-0.5">
                            <span className="capitalize text-[#526074]">{k.replace(/_/g, ' ')}</span>
                            <span className="font-semibold text-[#17243A]">{Number(v).toFixed(0)}/100</span>
                          </div>
                          <div className="h-2 rounded-full bg-[#EEF2F7] overflow-hidden">
                            <div className="h-full rounded-full bg-[#3267DB]" style={{ width: `${Math.min(100, Number(v))}%` }} />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Strengths & Weaknesses */}
                {detail.suitability && (
                  <div className="space-y-2">
                    <div className="p-3 rounded-xl bg-[#E8F7F2]/70 border border-[#BFE8D8]">
                      <div className="text-[11px] font-bold text-[#20A779] flex items-center gap-1 mb-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Strengths
                      </div>
                      <ul className="text-[11.5px] text-[#17243A] space-y-0.5 list-disc list-inside">
                        {detail.suitability.strengths.map((s: string, i: number) => <li key={i}>{s}</li>)}
                      </ul>
                    </div>
                    <div className="p-3 rounded-xl bg-[#FFF8EB] border border-[#F6DAB0]">
                      <div className="text-[11px] font-bold text-[#B87314] flex items-center gap-1 mb-1">
                        <AlertTriangle className="w-3.5 h-3.5" /> Weaknesses & Cautions
                      </div>
                      <ul className="text-[11.5px] text-[#526074] space-y-0.5 list-disc list-inside">
                        {detail.suitability.weaknesses.map((w: string, i: number) => <li key={i}>{w}</li>)}
                      </ul>
                    </div>
                    <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-[10.5px] text-[#78869B] flex items-start gap-2">
                      <Info className="w-3.5 h-3.5 mt-0.5 shrink-0 text-[#3267DB]" />
                      <span>{detail.suitability.data_quality_warnings?.[0]} {detail.purchasing_power?.limitations_note}</span>
                    </div>
                  </div>
                )}

                {/* Localities Aliases */}
                {detail.neighbourhood.localities_aliases?.length > 0 && (
                  <div>
                    <div className="text-[11px] font-bold text-[#78869B] uppercase mb-1.5">Covered Localities</div>
                    <div className="flex flex-wrap gap-1.5">
                      {detail.neighbourhood.localities_aliases.slice(0, 10).map((a: string) => (
                        <span key={a} className="px-2 py-0.5 rounded-md bg-[#F7F9FC] border border-[#E5EAF1] text-[10.5px] text-[#526074]">
                          {a}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
