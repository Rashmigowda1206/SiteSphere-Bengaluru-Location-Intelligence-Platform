import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet.heat';
import {
  MapContainer,
  TileLayer,
  GeoJSON,
  CircleMarker,
  Popup,
  useMap,
} from 'react-leaflet';
import { BENGALURU_CENTER, BENGALURU_ZOOM, choroplethColor, fmtNumber, suitabilityColor } from '../lib/api';

function MapController({ center, zoom }: { center?: [number, number]; zoom?: number }) {
  const map = useMap();
  const initialized = useRef(false);
  useEffect(() => {
    if (!initialized.current) {
      initialized.current = true;
      return;
    }
    if (center) {
      map.flyTo(center, zoom ?? 13, { duration: 0.7 });
    }
  }, [center?.[0], center?.[1], zoom, map]);
  return null;
}

function HeatLayer({ points }: { points: number[][] }) {
  const map = useMap();
  useEffect(() => {
    if (!points || points.length === 0) return;
    const heatFn = (L as any).heatLayer;
    if (!heatFn) return;
    const layer = heatFn(points, {
      radius: 24,
      blur: 18,
      maxZoom: 15,
      gradient: { 0.2: '#5A8DEE', 0.5: '#37B99B', 0.75: '#F2A541', 1.0: '#E65B6A' },
    }).addTo(map);
    return () => {
      map.removeLayer(layer);
    };
  }, [points, map]);
  return null;
}

export interface BengaluruMapProps {
  height?: string;
  activeLayer: string;
  choroplethData?: any;
  pointsData?: any;
  overlayRecommended?: any;
  overlayMetro?: any;
  overlay243?: any;
  h3GridData?: any;
  heatmapPoints?: number[][];
  bufferPolygon?: any;
  focusCenter?: [number, number];
  focusZoom?: number;
  selectedWardId?: number | null;
  onSelectWard?: (wardId: number, featureProps?: any) => void;
  onMapClick?: (lat: number, lon: number) => void;
}

function ClickHandler({ onMapClick }: { onMapClick?: (lat: number, lon: number) => void }) {
  const map = useMap();
  useEffect(() => {
    if (!onMapClick) return;
    const handler = (e: any) => onMapClick(e.latlng.lat, e.latlng.lng);
    map.on('click', handler);
    return () => {
      map.off('click', handler);
    };
  }, [map, onMapClick]);
  return null;
}

export function BengaluruInteractiveMap({
  height = '560px',
  activeLayer,
  choroplethData,
  pointsData,
  overlayRecommended,
  overlayMetro,
  overlay243,
  h3GridData,
  heatmapPoints,
  bufferPolygon,
  focusCenter,
  focusZoom,
  selectedWardId,
  onSelectWard,
  onMapClick,
}: BengaluruMapProps) {
  const minVal = choroplethData?.meta?.min ?? 0;
  const maxVal = choroplethData?.meta?.max ?? 100;

  // Strict max bounds around Bengaluru metropolitan study area to prevent stray panning
  const bengaluruBounds: L.LatLngBoundsExpression = [
    [12.74, 77.36],
    [13.22, 77.88],
  ];

  const geoJsonKey = `${activeLayer}-${choroplethData?.features?.length || 0}-${selectedWardId || 0}-${minVal}-${maxVal}`;

  return (
    <div className="relative rounded-[14px] overflow-hidden border border-[#E5EAF1] bg-[#EEF2F7]" style={{ height }}>
      <MapContainer
        center={BENGALURU_CENTER}
        zoom={BENGALURU_ZOOM}
        minZoom={10}
        maxZoom={18}
        maxBounds={bengaluruBounds}
        maxBoundsViscosity={0.65}
        style={{ width: '100%', height: '100%' }}
        scrollWheelZoom={true}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; CARTO'
          url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
        />

        <MapController center={focusCenter} zoom={focusZoom} />
        <ClickHandler onMapClick={onMapClick} />

        {/* BBMP 198-ward Choropleth */}
        {choroplethData?.features?.length > 0 && (
          <GeoJSON
            key={geoJsonKey}
            data={choroplethData}
            style={(feature: any) => {
              const val = feature?.properties?.value ?? 0;
              const isSelected = selectedWardId && feature?.properties?.id === selectedWardId;
              return {
                fillColor: choroplethColor(val, minVal, maxVal, activeLayer),
                weight: isSelected ? 2.8 : 1,
                opacity: 1,
                color: isSelected ? '#17243A' : '#FFFFFF',
                fillOpacity: isSelected ? 0.78 : activeLayer === 'competitor_heatmap' ? 0.14 : 0.60,
              };
            }}
            onEachFeature={(feature: any, layer: any) => {
              const p = feature.properties;
              layer.bindTooltip(
                `<div style="font-family:Inter,sans-serif;font-size:12px;">
                  <strong>${p.name}</strong><br/>
                  <span style="color:#78869B;">${p.zone}</span><br/>
                  <span style="color:#3267DB;font-weight:600;">${fmtNumber(p.value, activeLayer === 'population_density' ? 0 : 1)} ${p.unit || ''}</span>
                </div>`,
                { sticky: true, direction: 'top' }
              );
              layer.on({
                click: () => onSelectWard?.(p.id, p),
                mouseover: (e: any) => {
                  if (p.id !== selectedWardId) {
                    e.target.setStyle({ weight: 2.2, color: '#3267DB', fillOpacity: 0.76 });
                  }
                },
                mouseout: (e: any) => {
                  if (p.id !== selectedWardId) {
                    e.target.setStyle({ weight: 1, color: '#FFFFFF', fillOpacity: activeLayer === 'competitor_heatmap' ? 0.14 : 0.60 });
                  }
                },
              });
            }}
          />
        )}

        {/* Optional BBMP 243-Ward (2022) Reference Overlay */}
        {overlay243?.features?.length > 0 && (
          <GeoJSON
            key={`bbmp243-${overlay243.features.length}`}
            data={overlay243}
            style={{ color: '#6B4CE6', weight: 1.1, dashArray: '4 3', fillOpacity: 0 }}
          />
        )}

        {/* Optional H3 Hexagonal Grid */}
        {h3GridData?.features?.length > 0 && (
          <GeoJSON
            key={`h3-${h3GridData.features.length}`}
            data={h3GridData}
            style={(feature: any) => ({
              fillColor: suitabilityColor(feature?.properties?.value ?? 50),
              color: '#17243A',
              weight: 0.8,
              fillOpacity: 0.45,
            })}
            onEachFeature={(feature: any, layer: any) => {
              const p = feature.properties;
              layer.bindPopup(
                `<div style="font-size:12px;">
                  <strong>H3 Cell ${p.h3_index.slice(0, 10)}...</strong><br/>
                  Zone: ${p.zone}<br/>
                  Suitability: <b>${p.value}/100</b><br/>
                  Businesses: ${p.business_count} | Competitors: ${p.competitor_count}<br/>
                  Area: ${p.area_sq_km} km²
                </div>`
              );
            }}
          />
        )}

        {/* Namma Metro Lines */}
        {overlayMetro?.features?.length > 0 && (
          <GeoJSON
            key={`metro-${overlayMetro.features.length}`}
            data={overlayMetro}
            style={(feature: any) => {
              const c = (feature?.properties?.color || '').toLowerCase();
              const color = c.includes('green') ? '#15803D' : c.includes('yellow') ? '#CA8A04' : c.includes('pink') ? '#DB2777' : c.includes('blue') ? '#2563EB' : '#7C3AED';
              return { color, weight: 3, opacity: 0.85 };
            }}
          />
        )}

        {/* Buffer Catchment Polygon */}
        {bufferPolygon && (
          <GeoJSON
            key={`buf-${JSON.stringify(bufferPolygon).slice(0, 40)}`}
            data={{ type: 'Feature', geometry: bufferPolygon, properties: {} } as any}
            style={{ color: '#3267DB', weight: 2, dashArray: '5 5', fillColor: '#3267DB', fillOpacity: 0.12 }}
          />
        )}

        {/* Gaussian KDE Heatmap */}
        {heatmapPoints && heatmapPoints.length > 0 && <HeatLayer points={heatmapPoints} />}

        {/* Point Layers (Competitors, Retail POIs, Shopping Centres, Commercial Anchors) */}
        {pointsData?.features?.map((f: any, i: number) => {
          const [lon, lat] = f.geometry.coordinates;
          const p = f.properties;
          const isClustered = p.cluster_id !== undefined && p.cluster_id !== null && p.cluster_id >= 0;
          const color =
            pointsData.layer === 'shopping_centres'
              ? '#6B4CE6'
              : pointsData.layer === 'commercial_areas'
              ? '#24AFA5'
              : pointsData.layer === 'competitors'
              ? isClustered
                ? '#E65B6A'
                : '#F2A541'
              : '#3267DB';
          return (
            <CircleMarker
              key={`${pointsData.layer}-${p.id || i}`}
              center={[lat, lon]}
              radius={pointsData.layer === 'shopping_centres' ? 7 : 4}
              pathOptions={{ color: '#FFFFFF', weight: 1, fillColor: color, fillOpacity: 0.85 }}
            >
              <Popup>
                <div className="text-xs leading-relaxed">
                  <div className="font-bold text-[#17243A]">{p.name}</div>
                  <div className="text-[#78869B] capitalize">{(p.category || '').replace(/_/g, ' ')} • {p.zone}</div>
                  {p.cluster_id !== undefined && p.cluster_id !== null && (
                    <div className="mt-1 text-[11px]">
                      DBSCAN Cluster: <b>{p.cluster_id >= 0 ? `#${p.cluster_id}` : 'Isolated (-1)'}</b>
                    </div>
                  )}
                  {p.verification_status && (
                    <div className="text-[11px] text-[#78869B]">Status: {p.verification_status}</div>
                  )}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}

        {/* Recommended Expansion Site Markers */}
        {overlayRecommended?.features?.map((f: any) => {
          const [lon, lat] = f.geometry.coordinates;
          const p = f.properties;
          return (
            <CircleMarker
              key={`rec-${p.rank}-${p.id}`}
              center={[lat, lon]}
              radius={p.rank <= 5 ? 9 : 6.5}
              pathOptions={{
                color: '#FFFFFF',
                weight: 2,
                fillColor: suitabilityColor(p.score),
                fillOpacity: 0.95,
              }}
              eventHandlers={{
                click: () => onSelectWard?.(p.id, p),
              }}
            >
              <Popup>
                <div className="text-xs max-w-[240px]">
                  <div className="font-bold text-[#17243A]">#{p.rank} {p.name}</div>
                  <div className="text-[#3267DB] font-semibold mt-0.5">Score: {p.score}/100 • {p.opportunity_type}</div>
                  <div className="text-[#78869B] mt-1">{p.site_name}</div>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>

      {/* Fixed UrbanScope Map Label Pill */}
      <div className="absolute top-3 left-14 z-[400] bg-white/95 backdrop-blur px-3 py-1.5 rounded-lg border border-[#E5EAF1] shadow-sm pointer-events-none">
        <div className="text-[10.5px] font-bold tracking-wider text-[#17243A]">
          BENGALURU <span className="text-[#3267DB]">|</span> KARNATAKA <span className="text-[#3267DB]">|</span> INDIA
        </div>
      </div>
    </div>
  );
}
