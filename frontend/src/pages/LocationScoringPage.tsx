import React, { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Award, Sliders, Cpu, CheckCircle2, Clock } from 'lucide-react';
import { api, LOCATION_LABEL, suitabilityColor } from '../lib/api';
import { useLocationContext } from '../contexts/LocationContext';
import { useAuth } from '../contexts/AuthContext';
import { PageHeader, DisclosureBanner, SkeletonGrid, ErrorState } from '../components/UIPrimitives';

const WEIGHT_LABELS: Record<string, string> = {
  population: 'Population Potential',
  purchasing_power: 'Purchasing Power Proxy',
  competition_opportunity: 'Competition Opportunity',
  accessibility: 'Accessibility (Metro/Bus)',
  commercial_activity: 'Commercial Activity',
  demand: 'Estimated Demand Score',
  network_expansion: 'Network Expansion',
};

export function LocationScoringPage() {
  const { selectedZone } = useLocationContext();
  const { user } = useAuth();
  const qc = useQueryClient();
  const [classFilter, setClassFilter] = useState('All');
  const [weights, setWeights] = useState<Record<string, number>>({
    population: 20, purchasing_power: 20, competition_opportunity: 15,
    accessibility: 15, commercial_activity: 10, demand: 15, network_expansion: 5,
  });
  const [selectedRow, setSelectedRow] = useState<any | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['scoring-rankings', selectedZone, classFilter],
    queryFn: async () => (await api.get('/scoring/rankings', { params: { zone: selectedZone, classification: classFilter } })).data,
  });

  const { data: mlModels } = useQuery({
    queryKey: ['ml-models'],
    queryFn: async () => (await api.get('/ml/models')).data,
  });

  useEffect(() => {
    if (data?.active_weights) {
      const pct: Record<string, number> = {};
      Object.entries(data.active_weights).forEach(([k, v]: [string, any]) => {
        pct[k] = Math.round(Number(v) * 100);
      });
      setWeights(pct);
    }
  }, [data?.active_weights]);

  const recalcMutation = useMutation({
    mutationFn: async (persist: boolean) => {
      const payload = {
        category_slug: 'all_retail',
        weights: Object.fromEntries(Object.entries(weights).map(([k, v]) => [k, v / 100])),
        persist_default: persist,
      };
      return (await api.post('/scoring/calculate', payload)).data;
    },
    onSuccess: (res) => {
      setMsg(`Recalculated ${res.scored_count} Bengaluru wards. Top site: ${res.top_location} (${res.top_score}/100).`);
      qc.invalidateQueries({ queryKey: ['scoring-rankings'] });
      qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
      qc.invalidateQueries({ queryKey: ['expansion'] });
    },
    onError: (err: any) => setMsg(err?.response?.data?.detail || 'Sign in as Administrator or Analyst to recalculate scores.'),
  });

  if (isLoading) return <div className="space-y-5"><PageHeader title="Location Scoring" description="Loading explainable suitability scores..." /><SkeletonGrid /></div>;
  if (isError || !data) return <ErrorState message="Failed to load scoring rankings." onRetry={() => refetch()} />;

  const sumWeights = Object.values(weights).reduce((a, b) => a + b, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Location Suitability Scoring & ML Registry"
        description="Transparent multi-criteria weighted index (0–100) evaluating every Bengaluru BBMP ward with factor-level explainability and honest ML governance."
        badge={LOCATION_LABEL}
        actions={
          <select value={classFilter} onChange={(e) => setClassFilter(e.target.value)} className="h-9 px-3 rounded-xl bg-white border border-[#E5EAF1] text-xs font-semibold">
            <option value="All">All Opportunity Tiers</option>
            <option value="Excellent Opportunity">Excellent (80–100)</option>
            <option value="High Potential">High Potential (65–79)</option>
            <option value="Moderate Potential">Moderate (45–64)</option>
            <option value="Low Potential">Low (0–44)</option>
          </select>
        }
      />

      <DisclosureBanner
        title="Analytical Classification Notice"
        message="Suitability categories are analytical indicators derived from normalized public datasets — NOT guarantees of retail store profitability. Supervised ML models (Random Forest, XGBoost) remain disabled until verified store outcome labels are uploaded."
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Weight Configurator */}
        <div className="xl:col-span-4 sitesphere-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#3267DB]" /> Scoring Weights
            </h3>
            <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${sumWeights === 100 ? 'bg-[#E8F7F2] text-[#20A779]' : 'bg-[#FFF5E6] text-[#B87314]'}`}>
              Sum: {sumWeights}%
            </span>
          </div>
          <div className="space-y-3">
            {Object.entries(WEIGHT_LABELS).map(([k, lbl]) => (
              <div key={k}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-[#526074]">{lbl}</span>
                  <span className="font-bold text-[#17243A]">{weights[k]}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={45}
                  value={weights[k]}
                  onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })}
                  className="w-full accent-[#3267DB]"
                />
              </div>
            ))}
          </div>
          <div className="flex flex-col gap-2 pt-2">
            <button
              disabled={recalcMutation.isPending}
              onClick={() => recalcMutation.mutate(user?.role === 'Administrator')}
              className="h-10 rounded-xl bg-[#3267DB] text-white text-xs font-semibold hover:bg-[#2755BD] disabled:opacity-60 transition"
            >
              {recalcMutation.isPending ? 'Recalculating Bengaluru Wards...' : 'Recalculate Suitability Scores'}
            </button>
            <p className="text-[10.5px] text-[#78869B]">
              {user && ['Administrator', 'Analyst'].includes(user.role)
                ? `Signed in as ${user.role}. Weights auto-normalize before scoring.`
                : 'Sign in as Administrator or Analyst to persist custom scoring weights.'}
            </p>
            {msg && <div className="p-2.5 rounded-lg bg-[#EAF1FF] text-[#1E3F8A] text-xs">{msg}</div>}
          </div>
        </div>

        {/* Rankings Table + Explainability Drawer */}
        <div className="xl:col-span-8 sitesphere-card p-5">
          <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Suitability Rankings ({data.total} Wards)</h3>
          <div className="overflow-x-auto max-h-[420px]">
            <table className="w-full text-xs">
              <thead className="sticky top-0 bg-white border-b border-[#E5EAF1] text-left uppercase tracking-wider text-[#78869B]">
                <tr>
                  <th className="py-2.5 px-2.5">#</th>
                  <th className="py-2.5 px-2.5">Ward</th>
                  <th className="py-2.5 px-2.5">Zone</th>
                  <th className="py-2.5 px-2.5 text-right">Pop</th>
                  <th className="py-2.5 px-2.5 text-right">Purch</th>
                  <th className="py-2.5 px-2.5 text-right">Comp Opp</th>
                  <th className="py-2.5 px-2.5 text-right">Access</th>
                  <th className="py-2.5 px-2.5 text-right">Demand</th>
                  <th className="py-2.5 px-2.5 text-right">Score</th>
                </tr>
              </thead>
              <tbody>
                {data.items.slice(0, 80).map((r: any) => (
                  <tr
                    key={r.neighbourhood_id}
                    onClick={() => setSelectedRow(r)}
                    className={`border-b border-[#F1F5F9] cursor-pointer hover:bg-[#EAF1FF]/40 ${selectedRow?.neighbourhood_id === r.neighbourhood_id ? 'bg-[#EAF1FF]/60' : ''}`}
                  >
                    <td className="py-2 px-2.5 text-[#78869B] font-semibold">{r.rank}</td>
                    <td className="py-2 px-2.5 font-semibold text-[#17243A]">{r.name}</td>
                    <td className="py-2 px-2.5 text-[#526074]">{r.zone.replace(' Bengaluru', '')}</td>
                    <td className="py-2 px-2.5 text-right">{r.population_score.toFixed(0)}</td>
                    <td className="py-2 px-2.5 text-right">{r.purchasing_power_score.toFixed(0)}</td>
                    <td className="py-2 px-2.5 text-right">{r.competition_opportunity_score.toFixed(0)}</td>
                    <td className="py-2 px-2.5 text-right">{r.accessibility_score.toFixed(0)}</td>
                    <td className="py-2 px-2.5 text-right">{r.demand_score.toFixed(0)}</td>
                    <td className="py-2 px-2.5 text-right font-bold" style={{ color: suitabilityColor(r.total_score) }}>
                      {r.total_score.toFixed(1)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedRow && (
            <div className="mt-4 p-4 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
              <div className="flex items-center justify-between mb-2">
                <div className="font-bold text-sm text-[#17243A] flex items-center gap-2">
                  <Award className="w-4 h-4 text-[#3267DB]" /> {selectedRow.name} — {selectedRow.total_score}/100 ({selectedRow.category_label})
                </div>
                <span className="text-[11px] text-[#78869B]">{selectedRow.market_segment}</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div>
                  <div className="font-semibold text-[#20A779] mb-1">Weighted Point Contributions</div>
                  <div className="grid grid-cols-2 gap-1 text-[11px] text-[#526074]">
                    {Object.entries(selectedRow.contributions).map(([k, v]: [string, any]) => (
                      <div key={k} className="capitalize">{k.replace(/_/g, ' ')}: <b>+{v}</b></div>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="font-semibold text-[#17243A] mb-1">Strengths & Weaknesses</div>
                  <ul className="list-disc list-inside text-[11px] text-[#20A779]">
                    {selectedRow.strengths.map((s: string, i: number) => <li key={i}>{s}</li>)}
                  </ul>
                  <ul className="list-disc list-inside text-[11px] text-[#B87314] mt-1">
                    {selectedRow.weaknesses.map((w: string, i: number) => <li key={i}>{w}</li>)}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ML Model Registry */}
      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2 mb-1">
          <Cpu className="w-4 h-4 text-[#6B4CE6]" /> Machine Learning Model Registry & Governance
        </h3>
        <p className="text-xs text-[#78869B] mb-4">Only verified metrics from actual runs are displayed. No accuracy is fabricated without labelled store-outcome ground truth.</p>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {(mlModels?.models || []).map((m: any) => (
            <div key={m.id} className="p-4 rounded-xl border border-[#E5EAF1] bg-[#F7F9FC]/60">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[13px] font-bold text-[#17243A]">{m.model_name}</div>
                  <div className="text-[11px] text-[#78869B]">{m.model_type} • {m.version}</div>
                </div>
                <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold shrink-0 ${m.status === 'active' ? 'bg-[#E8F7F2] text-[#20A779]' : 'bg-[#FFF5E6] text-[#B87314]'}`}>
                  {m.status === 'active' ? <CheckCircle2 className="w-3 h-3" /> : <Clock className="w-3 h-3" />}
                  {m.status === 'active' ? 'Active' : 'Standby'}
                </span>
              </div>
              <p className="text-[11.5px] text-[#526074] mt-2 leading-relaxed">{m.purpose}</p>
              <div className="mt-3 pt-2.5 border-t border-[#E5EAF1] space-y-1">
                {m.metrics.map((mt: any, i: number) => (
                  <div key={i} className="flex justify-between text-[11px]">
                    <span className="text-[#78869B]">{mt.name}</span>
                    <span className="font-bold text-[#17243A]">{mt.value ?? 'N/A'} {mt.unit !== '[-1, 1]' ? mt.unit : ''}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
