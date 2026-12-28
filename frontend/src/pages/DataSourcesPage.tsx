import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { ShieldCheck, ExternalLink, AlertTriangle } from 'lucide-react';
import { api, LOCATION_LABEL } from '../lib/api';
import { PageHeader, ProvenanceBadge, DisclosureBanner } from '../components/UIPrimitives';

export function DataSourcesPage() {
  const { data } = useQuery({
    queryKey: ['datasets-sources'],
    queryFn: async () => (await api.get('/datasets')).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Sources & Provenance Governance"
        description="Full transparency on every dataset powering SiteSphere — source, vintage, licence, CRS, processing pipeline, and known geographical or analytical limitations."
        badge={LOCATION_LABEL}
      />

      <DisclosureBanner
        tone="warning"
        title="Key Data Integrity Commitments"
        message="SiteSphere never presents Census 2011 as current population, never fabricates INR household income, never claims crowd-mapped OpenStreetMap POIs are exhaustive, and never merges BBMP 198-ward (2012) and 243-ward (2022) systems solely by ward number."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {(data?.items || []).map((d: any) => (
          <div key={d.id} className="sitesphere-card p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-[#3267DB] shrink-0" />
                  {d.name}
                </h3>
                <p className="text-xs text-[#78869B] mt-0.5">{d.source_name}</p>
              </div>
              <ProvenanceBadge classification={d.data_classification} />
            </div>

            <p className="text-xs text-[#526074] leading-relaxed">{d.description}</p>

            <div className="grid grid-cols-2 gap-2 text-[11px] bg-[#F7F9FC] p-3 rounded-xl border border-[#E5EAF1]">
              <div><span className="text-[#78869B]">Vintage:</span> <b>{d.dataset_vintage}</b></div>
              <div><span className="text-[#78869B]">CRS:</span> <b>{d.crs}</b></div>
              <div><span className="text-[#78869B]">Licence:</span> <b>{d.licence || 'N/A'}</b></div>
              <div><span className="text-[#78869B]">Records:</span> <b>{d.valid_record_count} valid</b></div>
            </div>

            <div className="text-[11.5px] text-[#526074]">
              <span className="font-semibold text-[#17243A]">Processing: </span>{d.processing_method}
            </div>

            {d.limitations && (
              <div className="p-2.5 rounded-lg bg-[#FFF8EB] border border-[#F6DAB0] text-[11px] text-[#7A4B0A] flex items-start gap-2">
                <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                <span>{d.limitations}</span>
              </div>
            )}

            {d.source_url && (
              <a href={d.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-[#3267DB] hover:underline">
                Open Original Source <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
