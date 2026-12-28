import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { FileBarChart2, Download, FileSpreadsheet, FileText } from 'lucide-react';
import { api, BENGALURU_ZONES, LOCATION_LABEL } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { PageHeader, DisclosureBanner } from '../components/UIPrimitives';

export function ReportsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [reportType, setReportType] = useState('bengaluru_market_analysis');
  const [exportFormat, setExportFormat] = useState('pdf');
  const [zone, setZone] = useState('All');
  const [customTitle, setCustomTitle] = useState('');
  const [msg, setMsg] = useState<string | null>(null);

  const { data: typesRes } = useQuery({
    queryKey: ['report-types'],
    queryFn: async () => (await api.get('/reports/types')).data,
  });

  const { data: reportsRes } = useQuery({
    queryKey: ['reports-list'],
    queryFn: async () => (await api.get('/reports')).data,
  });

  const genMutation = useMutation({
    mutationFn: async () =>
      (await api.post('/reports/generate', { report_type: reportType, export_format: exportFormat, zone, title: customTitle })).data,
    onSuccess: (res) => {
      setMsg(`Report "${res.title}" generated (${res.export_format.toUpperCase()}, ${(res.file_size_bytes / 1024).toFixed(1)} KB).`);
      qc.invalidateQueries({ queryKey: ['reports-list'] });
    },
    onError: (e: any) => setMsg(e?.response?.data?.detail || 'Please sign in to generate downloadable reports.'),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Exports"
        description="Generate publication-ready Bengaluru PDF, Excel (.xlsx), and CSV analytical exports including methodology notes and active dataset citations."
        badge={LOCATION_LABEL}
      />

      {!user && (
        <DisclosureBanner title="Authentication Required" message="Sign in from the top right (or Settings / Sign In) to generate new PDF, Excel, or CSV reports. Existing generated reports can be downloaded below." />
      )}

      <div className="sitesphere-card p-6">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-4 flex items-center gap-2">
          <FileBarChart2 className="w-4 h-4 text-[#3267DB]" /> Generate New Analytical Report
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-[11px] font-semibold uppercase text-[#78869B] mb-1">Report Type</label>
            <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="w-full h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium">
              {(typesRes?.types || []).map((t: any) => (
                <option key={t.key} value={t.key}>{t.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-[#78869B] mb-1">Export Format</label>
            <select value={exportFormat} onChange={(e) => setExportFormat(e.target.value)} className="w-full h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium">
              <option value="pdf">PDF Summary (ReportLab)</option>
              <option value="xlsx">Excel Workbook (.xlsx)</option>
              <option value="csv">CSV Data Export</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-[#78869B] mb-1">Bengaluru Zone Scope</label>
            <select value={zone} onChange={(e) => setZone(e.target.value)} className="w-full h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs font-medium">
              {BENGALURU_ZONES.map((z) => (
                <option key={z} value={z}>{z === 'All' ? 'All Bengaluru (198 Wards)' : z}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-[#78869B] mb-1">Custom Title (Optional)</label>
            <input value={customTitle} onChange={(e) => setCustomTitle(e.target.value)} placeholder="Q4 East Bengaluru Review" className="w-full h-10 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-xs" />
          </div>
        </div>
        <div className="mt-4 flex items-center gap-3 flex-wrap">
          <button
            disabled={genMutation.isPending}
            onClick={() => genMutation.mutate()}
            className="h-10 px-5 rounded-xl bg-[#3267DB] text-white text-xs font-semibold hover:bg-[#2755BD] disabled:opacity-60"
          >
            {genMutation.isPending ? 'Generating Report...' : `Generate ${exportFormat.toUpperCase()} Report`}
          </button>
          {msg && <span className="text-xs font-medium text-[#3267DB]">{msg}</span>}
        </div>
      </div>

      <div className="sitesphere-card p-5">
        <h3 className="text-[15px] font-bold font-display text-[#17243A] mb-3">Generated Report Library</h3>
        {(reportsRes?.items || []).length === 0 ? (
          <p className="text-xs text-[#78869B] py-6 text-center">No reports generated yet. Use the generator above to export your first PDF, Excel, or CSV report.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="border-b border-[#E5EAF1] text-left uppercase text-[#78869B]">
                <tr>
                  <th className="py-2.5 px-3">Title</th>
                  <th className="py-2.5 px-3">Type</th>
                  <th className="py-2.5 px-3">Format</th>
                  <th className="py-2.5 px-3">Size</th>
                  <th className="py-2.5 px-3">Created</th>
                  <th className="py-2.5 px-3 text-right">Download</th>
                </tr>
              </thead>
              <tbody>
                {reportsRes.items.map((r: any) => (
                  <tr key={r.id} className="border-b border-[#F1F5F9] hover:bg-[#F7F9FC]">
                    <td className="py-2.5 px-3 font-semibold text-[#17243A]">{r.title}</td>
                    <td className="py-2.5 px-3 text-[#526074]">{r.report_label}</td>
                    <td className="py-2.5 px-3 uppercase font-semibold inline-flex items-center gap-1">
                      {r.export_format === 'xlsx' ? <FileSpreadsheet className="w-3.5 h-3.5 text-[#20A779]" /> : <FileText className="w-3.5 h-3.5 text-[#3267DB]" />}
                      {r.export_format}
                    </td>
                    <td className="py-2.5 px-3 text-[#78869B]">{(r.file_size_bytes / 1024).toFixed(1)} KB</td>
                    <td className="py-2.5 px-3 text-[#78869B]">{r.created_at?.slice(0, 16).replace('T', ' ')}</td>
                    <td className="py-2.5 px-3 text-right">
                      <a href={r.download_url} className="inline-flex items-center gap-1 text-[#3267DB] font-semibold hover:underline">
                        <Download className="w-3.5 h-3.5" /> Download
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
