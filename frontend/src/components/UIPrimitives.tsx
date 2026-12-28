import React from 'react';
import { AlertCircle, Database, Info } from 'lucide-react';
import { CLASSIFICATION_BADGE_STYLES } from '../lib/api';

export function PageHeader({
  title,
  description,
  actions,
  badge,
}: {
  title: string;
  description: string;
  actions?: React.ReactNode;
  badge?: string;
}) {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between mb-6">
      <div>
        <div className="flex items-center gap-2.5 flex-wrap">
          <h1 className="text-[22px] md:text-[26px] font-bold tracking-tight text-[#17243A] font-display">
            {title}
          </h1>
          {badge && (
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#EAF1FF] text-[#3267DB] border border-[#C6DAFF]">
              {badge}
            </span>
          )}
        </div>
        <p className="text-sm text-[#78869B] mt-1 max-w-3xl">{description}</p>
      </div>
      {actions && <div className="flex items-center gap-2.5 flex-wrap shrink-0">{actions}</div>}
    </div>
  );
}

export function KpiCard({
  label,
  value,
  subtext,
  icon: Icon,
  accent = 'blue',
  onClick,
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon: React.ComponentType<{ className?: string }>;
  accent?: 'blue' | 'green' | 'teal' | 'purple' | 'warning' | 'critical';
  onClick?: () => void;
}) {
  const styles = {
    blue: 'bg-[#EAF1FF] text-[#3267DB]',
    green: 'bg-[#E8F7F2] text-[#20A779]',
    teal: 'bg-[#E6F8F6] text-[#24AFA5]',
    purple: 'bg-[#F0EDFF] text-[#6B4CE6]',
    warning: 'bg-[#FFF5E6] text-[#D98218]',
    critical: 'bg-[#FDECEF] text-[#E65B6A]',
  }[accent];

  return (
    <div
      onClick={onClick}
      className={`sitesphere-card p-5 flex flex-col justify-between ${onClick ? 'cursor-pointer' : ''}`}
    >
      <div className="flex items-start justify-between gap-3">
        <span className="text-[12.5px] font-medium text-[#78869B] leading-snug">{label}</span>
        <div className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${styles}`}>
          <Icon className="w-[18px] h-[18px]" />
        </div>
      </div>
      <div className="mt-3">
        <div className="text-[24px] font-bold text-[#17243A] font-display tracking-tight leading-none truncate">
          {value}
        </div>
        {subtext && <p className="text-[12px] text-[#78869B] mt-1.5 truncate">{subtext}</p>}
      </div>
    </div>
  );
}

export function ProvenanceBadge({ classification }: { classification: string }) {
  const cls = CLASSIFICATION_BADGE_STYLES[classification] || 'bg-[#F1F5F9] text-[#475569] border-[#E2E8F0]';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-semibold uppercase tracking-wide border ${cls}`}>
      {classification}
    </span>
  );
}

export function DisclosureBanner({ title, message, tone = 'info' }: { title?: string; message: string; tone?: 'info' | 'warning' }) {
  const box =
    tone === 'warning'
      ? 'bg-[#FFF8EB] border-[#F6DAB0] text-[#7A4B0A]'
      : 'bg-[#EAF1FF]/70 border-[#CFE0FF] text-[#1E3F8A]';
  return (
    <div className={`flex items-start gap-3 p-3.5 rounded-[12px] border text-[12.5px] leading-relaxed ${box}`}>
      <Info className="w-4 h-4 mt-0.5 shrink-0" />
      <div>
        {title && <span className="font-semibold mr-1.5">{title}:</span>}
        <span>{message}</span>
      </div>
    </div>
  );
}

export function SkeletonGrid({ count = 4 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="sitesphere-card p-5 animate-pulse">
          <div className="flex justify-between items-center">
            <div className="h-3.5 w-28 bg-[#E5EAF1] rounded" />
            <div className="h-9 w-9 bg-[#EAF1FF] rounded-xl" />
          </div>
          <div className="h-7 w-24 bg-[#E5EAF1] rounded mt-4" />
          <div className="h-3 w-36 bg-[#F1F5F9] rounded mt-2" />
        </div>
      ))}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="sitesphere-card p-8 flex flex-col items-center justify-center text-center">
      <div className="w-12 h-12 rounded-2xl bg-[#FDECEF] text-[#E65B6A] flex items-center justify-center mb-3">
        <AlertCircle className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold text-[#17243A]">Unable to Load Analytics</h3>
      <p className="text-sm text-[#78869B] mt-1 max-w-md">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-4 px-4 py-2 rounded-lg bg-[#3267DB] text-white text-sm font-medium hover:bg-[#2755BD] transition"
        >
          Retry Request
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, description, action }: { title: string; description: string; action?: React.ReactNode }) {
  return (
    <div className="sitesphere-card p-10 flex flex-col items-center justify-center text-center">
      <div className="w-12 h-12 rounded-2xl bg-[#EAF1FF] text-[#3267DB] flex items-center justify-center mb-3">
        <Database className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold text-[#17243A]">{title}</h3>
      <p className="text-sm text-[#78869B] mt-1 max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
