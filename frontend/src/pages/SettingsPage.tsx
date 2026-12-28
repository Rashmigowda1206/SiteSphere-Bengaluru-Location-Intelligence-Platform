import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Settings as SettingsIcon, Server, Shield, MapPin } from 'lucide-react';
import { api, LOCATION_LABEL } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { PageHeader, DisclosureBanner } from '../components/UIPrimitives';

export function SettingsPage() {
  const { user } = useAuth();
  const [auditOpen, setAuditOpen] = useState(false);

  const { data } = useQuery({
    queryKey: ['app-settings'],
    queryFn: async () => (await api.get('/settings')).data,
  });

  const { data: auditRes } = useQuery({
    queryKey: ['audit-logs'],
    queryFn: async () => (await api.get('/audit-logs')).data,
    enabled: auditOpen && !!user && ['Administrator', 'Analyst'].includes(user.role),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Platform Settings & System Info"
        description="Geographical locks, coordinate reference systems, database runtime mode, scoring defaults, and audit logging."
        badge={LOCATION_LABEL}
      />

      <DisclosureBanner
        title="Single-City Geographical Scope"
        message="SiteSphere v1.0 is architecturally locked to Bengaluru, Karnataka, India (default centre 12.9716°N, 77.5946°E, zoom 11). Non-Bengaluru coordinates are rejected at ingestion."
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="sitesphere-card p-5 space-y-3">
          <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2">
            <Server className="w-4 h-4 text-[#3267DB]" /> Runtime Environment
          </h3>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-2 border-b border-[#F1F5F9]">
              <span className="text-[#78869B]">Database Engine</span>
              <span className="font-semibold text-[#17243A]">{data?.runtime?.database_engine}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#F1F5F9]">
              <span className="text-[#78869B]">Supported City</span>
              <span className="font-semibold text-[#3267DB]">{data?.runtime?.supported_city}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#F1F5F9]">
              <span className="text-[#78869B]">Default Map Centre</span>
              <span className="font-mono font-semibold text-[#17243A]">{data?.runtime?.default_center?.join(', ')}</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-[#78869B]">Default Zoom</span>
              <span className="font-semibold text-[#17243A]">{data?.runtime?.default_zoom}</span>
            </div>
          </div>
        </div>

        <div className="sitesphere-card p-5 space-y-3">
          <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2">
            <MapPin className="w-4 h-4 text-[#37B99B]" /> Active Configuration Keys
          </h3>
          <div className="space-y-2.5 max-h-60 overflow-y-auto">
            {Object.entries(data?.settings || {}).map(([k, v]: [string, any]) => (
              <div key={k} className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
                <div className="text-xs font-bold font-mono text-[#17243A]">{k}</div>
                <div className="text-[11px] text-[#78869B] mt-0.5">{v.description}</div>
                <pre className="text-[10.5px] text-[#3267DB] mt-1.5 overflow-x-auto">{JSON.stringify(v.value)}</pre>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="sitesphere-card p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-[15px] font-bold font-display text-[#17243A] flex items-center gap-2">
            <Shield className="w-4 h-4 text-[#6B4CE6]" /> Security Audit Logs
          </h3>
          {user && ['Administrator', 'Analyst'].includes(user.role) && (
            <button onClick={() => setAuditOpen(!auditOpen)} className="text-xs font-semibold text-[#3267DB] hover:underline">
              {auditOpen ? 'Hide Logs' : 'Load Audit Logs'}
            </button>
          )}
        </div>
        {!user || !['Administrator', 'Analyst'].includes(user.role) ? (
          <p className="text-xs text-[#78869B]">Sign in as Administrator or Analyst to inspect security audit events.</p>
        ) : auditOpen ? (
          <div className="overflow-x-auto max-h-64">
            <table className="w-full text-xs">
              <thead className="border-b border-[#E5EAF1] text-left text-[#78869B] uppercase">
                <tr><th className="py-2 px-3">Action</th><th className="py-2 px-3">User</th><th className="py-2 px-3">Resource</th><th className="py-2 px-3">Time</th></tr>
              </thead>
              <tbody>
                {(auditRes?.items || []).map((a: any) => (
                  <tr key={a.id} className="border-b border-[#F1F5F9]">
                    <td className="py-2 px-3 font-mono font-semibold text-[#17243A]">{a.action}</td>
                    <td className="py-2 px-3 text-[#526074]">{a.user_email || 'anonymous'}</td>
                    <td className="py-2 px-3 text-[#78869B]">{a.resource_type} {a.resource_id}</td>
                    <td className="py-2 px-3 text-[#78869B]">{a.created_at?.slice(0, 16).replace('T', ' ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-xs text-[#78869B] flex items-center gap-1.5"><SettingsIcon className="w-3.5 h-3.5" /> Click &ldquo;Load Audit Logs&rdquo; to inspect recent logins, uploads, and scoring runs.</p>
        )}
      </div>
    </div>
  );
}
