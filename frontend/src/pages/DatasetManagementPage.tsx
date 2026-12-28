import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Upload, Trash2, CheckCircle2, AlertTriangle, Database } from 'lucide-react';
import { api, LOCATION_LABEL } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { PageHeader, ProvenanceBadge, DisclosureBanner } from '../components/UIPrimitives';

export function DatasetManagementPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState('');
  const [category, setCategory] = useState('competitors');
  const [sourceName, setSourceName] = useState('Internal Survey');
  const [vintage, setVintage] = useState('2026');
  const [classification, setClassification] = useState('USER-UPLOADED DATA');
  const [preview, setPreview] = useState<any | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const { data } = useQuery({
    queryKey: ['datasets'],
    queryFn: async () => (await api.get('/datasets')).data,
  });

  const uploadMutation = useMutation({
    mutationFn: async (previewOnly: boolean) => {
      if (!file) throw new Error('Please choose a CSV, Excel, GeoJSON, or Shapefile ZIP file.');
      const fd = new FormData();
      fd.append('file', file);
      fd.append('name', name || file.name);
      fd.append('category', category);
      fd.append('data_classification', classification);
      fd.append('source_name', sourceName);
      fd.append('dataset_vintage', vintage);
      fd.append('preview_only', String(previewOnly));
      return (await api.post('/datasets/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })).data;
    },
    onSuccess: (res, previewOnly) => {
      setPreview(res.validation_summary);
      if (previewOnly) {
        setMsg(`Preview validated! Quality score: ${res.quality_score}/100. Out-of-Bengaluru rows rejected: ${res.validation_summary.outside_bengaluru_rejected}.`);
      } else {
        setMsg(`Dataset "${res.name}" imported successfully (${res.ingested_records} records ingested).`);
        qc.invalidateQueries({ queryKey: ['datasets'] });
      }
    },
    onError: (e: any) => setMsg(e?.response?.data?.detail || e.message || 'Upload failed (sign in as Administrator or Analyst).'),
  });

  const delMutation = useMutation({
    mutationFn: async (id: number) => api.delete(`/datasets/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['datasets'] }),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dataset Management & Validation"
        description="Upload CSV, Excel (.xlsx), GeoJSON, or Shapefile ZIP datasets. Every import runs CRS detection, duplicate & missing-value checks, invalid geometry repair, and strict Bengaluru boundary filtering."
        badge={LOCATION_LABEL}
      />

      {!user && (
        <DisclosureBanner title="Analyst / Admin Access" message="Sign in as Administrator or Analyst to upload, validate, or delete datasets. System baseline datasets are read-only." />
      )}

      {/* Upload & Validation Card */}
      <div className="sitesphere-card p-6 space-y-4">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2">
          <Upload className="w-4 h-4 text-[#3267DB]" /> Upload & Validate Bengaluru Dataset
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-3">
          <input type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="Dataset Name" className="h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs" />
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium">
            <option value="competitors">Competitors</option>
            <option value="business_pois">Business POIs</option>
            <option value="stores">Own-Brand Stores</option>
            <option value="sales">Anonymized Sales CSV</option>
            <option value="demographics">Demographics</option>
          </select>
          <select value={classification} onChange={(e) => setClassification(e.target.value)} className="h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium">
            <option value="USER-UPLOADED DATA">USER-UPLOADED DATA</option>
            <option value="THIRD-PARTY DATA">THIRD-PARTY DATA</option>
            <option value="OPEN DATA">OPEN DATA</option>
            <option value="OFFICIAL DATA">OFFICIAL DATA</option>
          </select>
          <input type="text" value={sourceName} onChange={(e) => setSourceName(e.target.value)} placeholder="Source Name" className="h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs" />
          <input type="text" value={vintage} onChange={(e) => setVintage(e.target.value)} placeholder="Vintage (e.g. 2026)" className="h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs" />
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <input
            type="file"
            accept=".csv,.xlsx,.xls,.geojson,.json,.zip"
            onChange={(e) => {
              setFile(e.target.files?.[0] || null);
              setPreview(null);
            }}
            className="text-xs file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-[#EAF1FF] file:text-[#3267DB] file:font-semibold hover:file:bg-[#DCE8FF]"
          />
          <button onClick={() => uploadMutation.mutate(true)} disabled={!file || uploadMutation.isPending} className="h-9 px-4 rounded-xl border border-[#3267DB] text-[#3267DB] text-xs font-semibold hover:bg-[#EAF1FF] disabled:opacity-50">
            Validate Preview
          </button>
          <button onClick={() => uploadMutation.mutate(false)} disabled={!file || uploadMutation.isPending} className="h-9 px-4 rounded-xl bg-[#3267DB] text-white text-xs font-semibold hover:bg-[#2755BD] disabled:opacity-50">
            Import to Database
          </button>
        </div>
        {msg && <div className="p-3 rounded-xl bg-[#EAF1FF] text-[#1E3F8A] text-xs font-medium">{msg}</div>}

        {preview && (
          <div className="p-4 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] space-y-2 text-xs">
            <div className="font-bold text-[#17243A] flex items-center gap-2">
              {preview.outside_bengaluru_rejected === 0 ? <CheckCircle2 className="w-4 h-4 text-[#20A779]" /> : <AlertTriangle className="w-4 h-4 text-[#F2A541]" />}
              Validation Report — {preview.bengaluru_boundary_check}
            </div>
            <div className="grid grid-cols-2 md:grid-cols-6 gap-2 text-[11px]">
              <div className="bg-white p-2 rounded-lg border border-[#E5EAF1]">Total: <b>{preview.total_rows}</b></div>
              <div className="bg-white p-2 rounded-lg border border-[#E5EAF1]">Valid: <b className="text-[#20A779]">{preview.valid_rows}</b></div>
              <div className="bg-white p-2 rounded-lg border border-[#E5EAF1]">Out of BLR: <b className="text-[#E65B6A]">{preview.outside_bengaluru_rejected}</b></div>
              <div className="bg-white p-2 rounded-lg border border-[#E5EAF1]">Duplicates: <b>{preview.duplicates_found}</b></div>
              <div className="bg-white p-2 rounded-lg border border-[#E5EAF1]">Missing: <b>{preview.missing_values_found}</b></div>
              <div className="bg-white p-2 rounded-lg border border-[#E5EAF1]">CRS: <b>{preview.detected_crs}</b></div>
            </div>
          </div>
        )}
      </div>

      {/* Dataset Catalog */}
      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3 flex items-center gap-2">
          <Database className="w-4 h-4 text-[#3267DB]" /> Registered Datasets ({data?.items?.length || 0})
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="border-b border-[#E5EAF1] text-left uppercase text-[#78869B]">
              <tr>
                <th className="py-2.5 px-3">Dataset Name</th>
                <th className="py-2.5 px-3">Format</th>
                <th className="py-2.5 px-3">Classification</th>
                <th className="py-2.5 px-3">Vintage</th>
                <th className="py-2.5 px-3 text-right">Valid / Total</th>
                <th className="py-2.5 px-3 text-right">Quality</th>
                <th className="py-2.5 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items || []).map((d: any) => (
                <tr key={d.id} className="border-b border-[#F1F5F9] hover:bg-[#F7F9FC]">
                  <td className="py-2.5 px-3">
                    <div className="font-semibold text-[#17243A]">{d.name}</div>
                    <div className="text-[10.5px] text-[#78869B]">{d.source_name}</div>
                  </td>
                  <td className="py-2.5 px-3 font-mono text-[11px]">{d.file_format}</td>
                  <td className="py-2.5 px-3"><ProvenanceBadge classification={d.data_classification} /></td>
                  <td className="py-2.5 px-3 text-[#526074]">{d.dataset_vintage}</td>
                  <td className="py-2.5 px-3 text-right">{d.valid_record_count} / {d.record_count}</td>
                  <td className="py-2.5 px-3 text-right font-semibold text-[#20A779]">{d.quality_score ?? 'N/A'}%</td>
                  <td className="py-2.5 px-3 text-right">
                    {!d.is_system_dataset && user && ['Administrator', 'Analyst'].includes(user.role) ? (
                      <button onClick={() => delMutation.mutate(d.id)} className="text-[#E65B6A] hover:underline inline-flex items-center gap-1">
                        <Trash2 className="w-3.5 h-3.5" /> Delete
                      </button>
                    ) : (
                      <span className="text-[10px] text-[#78869B]">Protected</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Import History Logs */}
      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Dataset Import Audit Logs</h3>
        <div className="overflow-x-auto max-h-[260px]">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-white border-b border-[#E5EAF1] text-left uppercase text-[#78869B]">
              <tr>
                <th className="py-2 px-3">Dataset ID</th>
                <th className="py-2 px-3">Action</th>
                <th className="py-2 px-3">Status</th>
                <th className="py-2 px-3 text-right">Accepted</th>
                <th className="py-2 px-3 text-right">Rejected</th>
                <th className="py-2 px-3 text-right">Out-of-BLR</th>
                <th className="py-2 px-3">Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {(data?.import_logs || []).map((l: any) => (
                <tr key={l.id} className="border-b border-[#F1F5F9]">
                  <td className="py-2 px-3 font-mono">#{l.dataset_id}</td>
                  <td className="py-2 px-3 capitalize">{l.action}</td>
                  <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${l.status === 'success' ? 'bg-[#E8F7F2] text-[#20A779]' : 'bg-[#FFF5E6] text-[#B87314]'}`}>{l.status}</span></td>
                  <td className="py-2 px-3 text-right">{l.rows_accepted}</td>
                  <td className="py-2 px-3 text-right">{l.rows_rejected}</td>
                  <td className="py-2 px-3 text-right">{l.outside_bengaluru_rejected}</td>
                  <td className="py-2 px-3 text-[#78869B]">{l.created_at?.slice(0, 16).replace('T', ' ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
