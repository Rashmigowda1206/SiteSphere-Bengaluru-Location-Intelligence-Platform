import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  MapPin,
  Sparkles,
  Store,
  TrendingUp,
  Crosshair,
  Award,
  Layers,
  Globe,
  ArrowRight,
  AlertTriangle,
  CheckCircle2,
  Info,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
  ComposedChart,
  Line,
} from 'recharts';
import { api, fmtNumber, LOCATION_LABEL } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { PageHeader, KpiCard, DisclosureBanner, SkeletonGrid, ErrorState } from '../components/UIPrimitives';
import { BengaluruInteractiveMap } from '../components/BengaluruInteractiveMap';

export function OverviewPage() {
  const { selectedZone, setSelectedPlace } = useLocationContext();
  const navigate = useNavigate();

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['dashboard-overview', selectedZone],
    queryFn: async () => (await api.get('/dashboard/overview', { params: { zone: selectedZone } })).data,
  });

  const { data: insightsData } = useQuery({
    queryKey: ['dashboard-insights', selectedZone],
    queryFn: async () => (await api.get('/dashboard/insights', { params: { zone: selectedZone } })).data,
  });

  const { data: mapLayer } = useQuery({
    queryKey: ['overview-map-suitability', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'suitability_score', zone: selectedZone } })).data,
  });

  const { data: recLayer } = useQuery({
    queryKey: ['overview-map-rec', selectedZone],
    queryFn: async () => (await api.get('/geo/layers', { params: { layer: 'recommended_sites', zone: selectedZone } })).data,
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Executive Overview" description="Loading Bengaluru spatial intelligence KPIs..." badge={LOCATION_LABEL} />
        <SkeletonGrid count={8} />
      </div>
    );
  }

  if (isError || !data) {
    return <ErrorState message="Could not reach the SiteSphere analytics backend. Ensure FastAPI is running on port 8000." onRetry={() => refetch()} />;
  }

  const k = data.kpis;
  const c = data.charts;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Overview"
        description="Find the Right Location. Build the Next Successful Store. Geospatial intelligence derived from BBMP 198-ward boundaries, historical Census 2011, Namma Metro, and OpenStreetMap POIs."
        badge={selectedZone === 'All' ? LOCATION_LABEL : `${selectedZone.toUpperCase()} • BENGALURU`}
        actions={
          <button
            onClick={() => navigate('/map')}
            className="h-10 px-4 rounded-xl bg-[#3267DB] text-white text-sm font-semibold flex items-center gap-2 hover:bg-[#2755BD] transition"
          >
            <span>Explore Interactive Map</span>
            <ArrowRight className="w-4 h-4" />
          </button>
        }
      />

      <DisclosureBanner
        tone="warning"
        title="Data Vintage Disclosure"
        message={`Population metrics reflect historical Census 2011 (${fmtNumber(k.historical_pop_2011)} residents, ${fmtNumber(k.historical_hh_2011)} households across ${k.total_analysed_locations} BBMP wards) — NOT 2026 current population. Purchasing power & demand indices are transparent open-data proxies (0–100).`}
      />

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard label="Total Analysed Locations" value={fmtNumber(k.total_analysed_locations)} subtext={data.boundary_vintage} icon={MapPin} accent="blue" onClick={() => navigate('/map')} />
        <KpiCard label="High-Potential Areas (65+)" value={fmtNumber(k.high_potential_areas)} subtext={`${k.excellent_opportunity_areas} rated Excellent (80+)`} icon={Sparkles} accent="green" onClick={() => navigate('/expansion')} />
        <KpiCard label="Existing Competitor Stores" value={fmtNumber(k.existing_competitor_stores)} subtext={`${fmtNumber(k.total_mapped_pois)} total OSM POIs mapped`} icon={Store} accent="critical" onClick={() => navigate('/competition')} />
        <KpiCard label="Avg Market Demand Score" value={`${k.avg_market_demand_score}/100`} subtext="Estimated composite demand proxy" icon={TrendingUp} accent="teal" onClick={() => navigate('/demand')} />
        <KpiCard label="Avg Competition Score" value={`${k.avg_competition_score}/100`} subtext="Mapped retail saturation intensity" icon={Crosshair} accent="warning" onClick={() => navigate('/competition')} />
        <KpiCard label="Top Recommended Location" value={k.top_recommended_location} subtext={`${k.top_recommended_score}/100 • ${k.top_recommended_zone}`} icon={Award} accent="purple" onClick={() => navigate('/scoring')} />
        <KpiCard label="Potential Expansion Opps" value={fmtNumber(k.potential_expansion_opportunities)} subtext="Ranked Bengaluru candidate wards" icon={Layers} accent="blue" onClick={() => navigate('/expansion')} />
        <KpiCard label="Analysed Bengaluru Coverage" value={`${fmtNumber(k.analysed_bengaluru_coverage_sq_km, 1)} km²`} subtext="True EPSG:32643 (UTM 43N) area" icon={Globe} accent="green" onClick={() => navigate('/data-sources')} />
      </div>

      {/* Centrepiece Map + Insights Strip */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 sitesphere-card p-4">
          <div className="flex items-center justify-between mb-3 px-1">
            <div>
              <h2 className="text-[16px] font-bold text-[#17243A] font-display">Bengaluru Suitability Map</h2>
              <p className="text-xs text-[#78869B]">Click any BBMP ward or recommended marker to inspect detailed location intelligence.</p>
            </div>
            <button
              onClick={() => navigate('/map')}
              className="text-xs font-semibold text-[#3267DB] hover:underline flex items-center gap-1"
            >
              Full GIS Explorer <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
          <BengaluruInteractiveMap
            height="420px"
            activeLayer="suitability_score"
            choroplethData={mapLayer}
            overlayRecommended={recLayer}
            onSelectWard={(wardId, props) => {
              setSelectedPlace({
                neighbourhood_id: wardId,
                name: props?.name || 'Bengaluru Ward',
                lat: props?.centroid_lat || 12.9716,
                lon: props?.centroid_lon || 77.5946,
                zone: props?.zone,
              });
              navigate('/map');
            }}
          />
        </div>

        <div className="sitesphere-card p-5 flex flex-col">
          <h2 className="text-[16px] font-bold text-[#17243A] font-display">Live Analytical Insights</h2>
          <p className="text-xs text-[#78869B] mt-0.5 mb-4">Generated dynamically from PostgreSQL/SQLite records</p>
          <div className="space-y-3 flex-1 overflow-y-auto">
            {(insightsData?.insights || []).map((ins: any, idx: number) => {
              const Icon = ins.severity === 'success' ? CheckCircle2 : ins.severity === 'warning' ? AlertTriangle : Info;
              const tone =
                ins.severity === 'success'
                  ? 'bg-[#E8F7F2] text-[#20A779]'
                  : ins.severity === 'warning'
                  ? 'bg-[#FFF5E6] text-[#D98218]'
                  : 'bg-[#EAF1FF] text-[#3267DB]';
              return (
                <div
                  key={idx}
                  onClick={() => ins.neighbourhood_id && navigate('/map')}
                  className={`p-3.5 rounded-xl border border-[#E5EAF1] bg-[#F7F9FC]/70 ${ins.neighbourhood_id ? 'cursor-pointer hover:border-[#3267DB]' : ''} transition`}
                >
                  <div className="flex items-start gap-2.5">
                    <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${tone}`}>
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[12.5px] font-semibold text-[#17243A] leading-snug">{ins.title}</span>
                      </div>
                      <p className="text-[11.5px] text-[#526074] mt-1 leading-relaxed">{ins.description}</p>
                      <span className="inline-block mt-1.5 text-[10.5px] font-semibold px-2 py-0.5 rounded bg-white border border-[#E5EAF1] text-[#17243A]">
                        {ins.metric}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Charts Row 1: A, B, C */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="sitesphere-card p-5">
          <h3 className="text-[15px] font-bold text-[#17243A] font-display">A. Location Opportunity Distribution</h3>
          <p className="text-xs text-[#78869B] mb-3">Wards grouped by Suitability Score bands</p>
          <ResponsiveContainer width="100%" height={240}>
            <PieChart>
              <Pie data={c.opportunity_distribution} dataKey="count" nameKey="name" innerRadius={56} outerRadius={86} paddingAngle={3}>
                {c.opportunity_distribution.map((entry: any, i: number) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="sitesphere-card p-5 lg:col-span-2">
          <h3 className="text-[15px] font-bold text-[#17243A] font-display">B. Neighbourhood Demand vs. Competition</h3>
          <p className="text-xs text-[#78869B] mb-3">Top 12 Bengaluru wards ranked by Location Suitability Score</p>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={c.neighbourhood_comparison} margin={{ top: 5, right: 12, left: -12, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#526074' }} angle={-22} textAnchor="end" interval={0} />
              <YAxis tick={{ fontSize: 11, fill: '#78869B' }} domain={[0, 100]} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11, paddingTop: 12 }} />
              <Bar dataKey="demand" name="Est. Demand" fill="#3267DB" radius={[5, 5, 0, 0]} />
              <Bar dataKey="competition_intensity" name="Competition Intensity" fill="#F2A541" radius={[5, 5, 0, 0]} />
              <Bar dataKey="suitability" name="Suitability" fill="#37B99B" radius={[5, 5, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Charts Row 2: C, D, E */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="sitesphere-card p-5">
          <h3 className="text-[15px] font-bold text-[#17243A] font-display">C. Population by Bengaluru Zone</h3>
          <p className="text-xs text-[#78869B] mb-3">Historical Census 2011 ward totals</p>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={c.population_distribution} margin={{ left: 0, right: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis dataKey="zone" tick={{ fontSize: 11, fill: '#526074' }} />
              <YAxis tick={{ fontSize: 10, fill: '#78869B' }} tickFormatter={(v) => `${(v / 1_000_000).toFixed(1)}M`} />
              <Tooltip formatter={(v: any) => fmtNumber(Number(v))} />
              <Bar dataKey="population_2011" name="Pop 2011 (Hist.)" fill="#5A8DEE" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="sitesphere-card p-5">
          <h3 className="text-[15px] font-bold text-[#17243A] font-display">D. Competition Distribution</h3>
          <p className="text-xs text-[#78869B] mb-3">Wards with highest mapped OSM competitors</p>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={c.competition_distribution} layout="vertical" margin={{ left: 20, right: 12 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis type="number" tick={{ fontSize: 10, fill: '#78869B' }} />
              <YAxis type="category" dataKey="name" width={100} tick={{ fontSize: 10, fill: '#526074' }} />
              <Tooltip />
              <Bar dataKey="competitors" name="Mapped Outlets" fill="#E65B6A" radius={[0, 5, 5, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="sitesphere-card p-5">
          <h3 className="text-[15px] font-bold text-[#17243A] font-display">
            F. {c.demand_trends.status === 'measured' ? 'Uploaded Sales Trends' : 'Decadal Growth Baseline'}
          </h3>
          <p className="text-xs text-[#78869B] mb-3">
            {c.demand_trends.status === 'measured'
              ? 'From user-uploaded transaction records'
              : 'Census 2001 → 2011 % growth (no sales CSV uploaded yet)'}
          </p>
          <ResponsiveContainer width="100%" height={250}>
            <ComposedChart data={c.demand_trends.records} margin={{ left: -10, right: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF1" />
              <XAxis dataKey="period" tick={{ fontSize: 10, fill: '#526074' }} />
              <YAxis tick={{ fontSize: 10, fill: '#78869B' }} />
              <Tooltip />
              {c.demand_trends.status === 'measured' ? (
                <Bar dataKey="sales_inr" name="Sales (INR)" fill="#37B99B" radius={[6, 6, 0, 0]} />
              ) : (
                <>
                  <Bar dataKey="growth_pct" name="2001–2011 Growth %" fill="#24AFA5" radius={[6, 6, 0, 0]} />
                  <Line type="monotone" dataKey="growth_pct" stroke="#3267DB" strokeWidth={2} dot={{ r: 3 }} />
                </>
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* E. Top Suitability Ranking Table */}
      <div className="sitesphere-card p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-[15px] font-bold text-[#17243A] font-display">E. Top Bengaluru Location Suitability Ranking</h3>
            <p className="text-xs text-[#78869B]">Weighted scoring across 7 normalized geospatial and proxy demand factors</p>
          </div>
          <button onClick={() => navigate('/scoring')} className="text-xs font-semibold text-[#3267DB] hover:underline">
            Adjust Weights & Inspect All →
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-[11px] uppercase tracking-wider text-[#78869B] border-b border-[#E5EAF1]">
                <th className="py-2.5 px-3">Rank</th>
                <th className="py-2.5 px-3">Bengaluru Ward</th>
                <th className="py-2.5 px-3">Zone</th>
                <th className="py-2.5 px-3">Market Segment (K-Means)</th>
                <th className="py-2.5 px-3">Classification</th>
                <th className="py-2.5 px-3 text-right">Suitability Score</th>
              </tr>
            </thead>
            <tbody>
              {c.suitability_ranking.map((row: any, idx: number) => (
                <tr
                  key={row.neighbourhood_id}
                  onClick={() => {
                    setSelectedPlace({ neighbourhood_id: row.neighbourhood_id, name: row.name, lat: 12.9716, lon: 77.5946, zone: row.zone });
                    navigate('/map');
                  }}
                  className="border-b last:border-b-0 border-[#F1F5F9] hover:bg-[#EAF1FF]/40 cursor-pointer transition"
                >
                  <td className="py-2.5 px-3 font-semibold text-[#78869B]">#{idx + 1}</td>
                  <td className="py-2.5 px-3 font-semibold text-[#17243A]">{row.name}</td>
                  <td className="py-2.5 px-3 text-[#526074]">{row.zone}</td>
                  <td className="py-2.5 px-3 text-xs text-[#526074]">{row.segment}</td>
                  <td className="py-2.5 px-3">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${row.score >= 80 ? 'bg-[#E8F7F2] text-[#20A779]' : row.score >= 65 ? 'bg-[#EAF1FF] text-[#3267DB]' : 'bg-[#FFF5E6] text-[#D98218]'}`}>
                      {row.category}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-right font-bold font-display text-[#17243A]">{row.score}/100</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
