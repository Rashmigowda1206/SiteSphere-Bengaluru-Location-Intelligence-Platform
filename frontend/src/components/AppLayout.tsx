import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Map,
  Store,
  Users,
  Crosshair,
  TrendingUp,
  Award,
  Sparkles,
  GitCompare,
  FileBarChart2,
  Database,
  ShieldCheck,
  Settings,
  Search,
  MapPin,
  Bell,
  Calendar,
  LogOut,
  LogIn,
  Menu,
  X,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api, BENGALURU_ZONES, LOCATION_LABEL } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { useLocationContext } from '../contexts/LocationContext';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/map', label: 'Bengaluru Map', icon: Map },
  { to: '/market-analysis', label: 'Market Analysis', icon: Store },
  { to: '/demographics', label: 'Demographic Intelligence', icon: Users },
  { to: '/competition', label: 'Competition Analysis', icon: Crosshair },
  { to: '/demand', label: 'Demand Analysis', icon: TrendingUp },
  { to: '/scoring', label: 'Location Scoring', icon: Award },
  { to: '/expansion', label: 'Expansion Opportunities', icon: Sparkles },
  { to: '/comparison', label: 'Site Comparison', icon: GitCompare },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
  { to: '/datasets', label: 'Dataset Management', icon: Database },
  { to: '/data-sources', label: 'Data Sources', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { selectedZone, setSelectedZone, setSelectedPlace, dateRange, setDateRange } = useLocationContext();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: searchRes } = useQuery({
    queryKey: ['geo-search', searchTerm],
    queryFn: async () => (await api.get('/geo/search', { params: { q: searchTerm, limit: 8 } })).data,
    enabled: searchTerm.trim().length >= 2,
  });

  const { data: notifRes, refetch: refetchNotifs } = useQuery({
    queryKey: ['notifications'],
    queryFn: async () => (await api.get('/notifications')).data,
  });

  const markRead = async (id: number, link?: string) => {
    await api.patch(`/notifications/${id}/read`);
    refetchNotifs();
    if (link) {
      setNotifOpen(false);
      navigate(link);
    }
  };

  return (
    <div className="min-h-screen flex bg-[#F7F9FC] text-[#17243A]">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-[#17243A]/30 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Fixed Left Sidebar */}
      <aside
        className={`fixed top-0 left-0 z-50 h-screen w-[256px] bg-white border-r border-[#E5EAF1] flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-[68px] px-5 flex items-center justify-between border-b border-[#E5EAF1]">
          <div className="flex items-center gap-2.5 cursor-pointer" onClick={() => navigate('/')}>
            <div className="w-9 h-9 rounded-xl bg-[#3267DB] flex items-center justify-center shadow-sm">
              <MapPin className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="text-[16px] font-extrabold font-display tracking-tight text-[#17243A] leading-none">
                Site<span className="text-[#3267DB]">Sphere</span>
              </div>
              <div className="text-[10px] font-semibold tracking-wider text-[#37B99B] uppercase mt-0.5">
                Bengaluru GIS
              </div>
            </div>
          </div>
          <button className="lg:hidden p-1 text-[#78869B]" onClick={() => setSidebarOpen(false)}>
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-[13px] font-medium transition-colors ${
                  isActive
                    ? 'bg-[#EAF1FF] text-[#3267DB] font-semibold'
                    : 'text-[#526074] hover:bg-[#F7F9FC] hover:text-[#17243A]'
                }`
              }
            >
              <Icon className="w-[17px] h-[17px] shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-[#E5EAF1]">
          <div className="p-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
            <div className="text-[10px] font-bold tracking-wider text-[#3267DB] uppercase">
              Study Area Lock
            </div>
            <div className="text-[11px] font-semibold text-[#17243A] mt-0.5">
              {LOCATION_LABEL}
            </div>
            <div className="text-[10px] text-[#78869B] mt-0.5">
              BBMP 198 Wards • 12.9716°N, 77.5946°E
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-[256px] flex flex-col min-w-0">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 h-[68px] bg-white/95 backdrop-blur border-b border-[#E5EAF1] px-4 lg:px-7 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 flex-1 max-w-xl relative">
            <button
              className="lg:hidden p-2 rounded-lg border border-[#E5EAF1] text-[#17243A]"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="w-5 h-5" />
            </button>

            <div className="relative flex-1">
              <Search className="w-4 h-4 text-[#78869B] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchTerm}
                onFocus={() => setSearchOpen(true)}
                onBlur={() => setTimeout(() => setSearchOpen(false), 180)}
                onChange={(e) => {
                  setSearchTerm(e.target.value);
                  setSearchOpen(true);
                }}
                placeholder="Search Bengaluru areas (Koramangala, Indiranagar, Whitefield...)"
                className="w-full h-10 pl-10 pr-4 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] text-[13px] text-[#17243A] placeholder-[#78869B] focus:outline-none focus:border-[#3267DB] focus:bg-white transition"
              />
              {searchOpen && searchTerm.trim().length >= 2 && (
                <div className="absolute left-0 right-0 top-12 bg-white rounded-xl border border-[#E5EAF1] shadow-lg overflow-hidden z-50">
                  <div className="px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider bg-[#F7F9FC] text-[#78869B] border-b border-[#E5EAF1]">
                    Restricted to {LOCATION_LABEL}
                  </div>
                  {(searchRes?.results || []).length === 0 ? (
                    <div className="px-4 py-3 text-xs text-[#78869B]">
                      No Bengaluru locality matched &ldquo;{searchTerm}&rdquo;.
                    </div>
                  ) : (
                    searchRes.results.map((r: any, idx: number) => (
                      <button
                        key={idx}
                        type="button"
                        onMouseDown={() => {
                          setSelectedPlace({
                            neighbourhood_id: r.neighbourhood_id,
                            name: r.label,
                            lat: r.lat,
                            lon: r.lon,
                            zone: r.zone,
                          });
                          setSearchTerm('');
                          setSearchOpen(false);
                          navigate('/map');
                        }}
                        className="w-full px-4 py-2.5 text-left hover:bg-[#EAF1FF]/60 flex items-center justify-between gap-3 border-b last:border-b-0 border-[#F1F5F9]"
                      >
                        <div>
                          <div className="text-[13px] font-medium text-[#17243A]">{r.label}</div>
                          <div className="text-[11px] text-[#78869B]">{r.zone} • {r.city}</div>
                        </div>
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-[#EAF1FF] text-[#3267DB]">
                          {r.type === 'locality_hub' ? 'Hub' : `Ward ${r.ward_no || ''}`}
                        </span>
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {/* Bengaluru Zone Selector */}
            <div className="hidden md:flex items-center gap-1.5 h-9 px-3 rounded-xl bg-[#EAF1FF]/70 border border-[#CFE0FF]">
              <MapPin className="w-3.5 h-3.5 text-[#3267DB]" />
              <select
                aria-label="Bengaluru Zone Filter"
                value={selectedZone}
                onChange={(e) => setSelectedZone(e.target.value)}
                className="bg-transparent text-[12px] font-semibold text-[#17243A] focus:outline-none cursor-pointer"
              >
                {BENGALURU_ZONES.map((z) => (
                  <option key={z} value={z}>{z === 'All' ? 'All Bengaluru' : z}</option>
                ))}
              </select>
            </div>

            {/* Reporting Period / Vintage Selector */}
            <div className="hidden xl:flex items-center gap-1.5 h-9 px-3 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1]">
              <Calendar className="w-3.5 h-3.5 text-[#78869B]" />
              <select
                aria-label="Dataset Vintage"
                value={dateRange}
                onChange={(e) => setDateRange(e.target.value)}
                className="bg-transparent text-[12px] font-medium text-[#526074] focus:outline-none cursor-pointer"
              >
                <option value="Census 2011 Baseline + OSM 2026">Census 2011 + OSM 2026</option>
                <option value="Census 2001–2011 Growth">Census 2001–2011 Growth</option>
              </select>
            </div>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => setNotifOpen(!notifOpen)}
                className="w-9 h-9 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] flex items-center justify-center text-[#526074] hover:text-[#3267DB] hover:border-[#3267DB] transition relative"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {(notifRes?.unread_count || 0) > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#E65B6A] text-white text-[9px] font-bold flex items-center justify-center">
                    {notifRes.unread_count}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 top-12 w-80 bg-white rounded-xl border border-[#E5EAF1] shadow-xl overflow-hidden z-50">
                  <div className="px-4 py-2.5 border-b border-[#E5EAF1] flex items-center justify-between">
                    <span className="text-xs font-bold text-[#17243A]">Notifications</span>
                    <span className="text-[11px] text-[#78869B]">{notifRes?.unread_count || 0} unread</span>
                  </div>
                  <div className="max-h-72 overflow-y-auto">
                    {(notifRes?.items || []).slice(0, 6).map((n: any) => (
                      <div
                        key={n.id}
                        onClick={() => markRead(n.id, n.link_path)}
                        className={`px-4 py-3 border-b last:border-b-0 border-[#F1F5F9] cursor-pointer hover:bg-[#F7F9FC] ${!n.is_read ? 'bg-[#EAF1FF]/35' : ''}`}
                      >
                        <div className="text-xs font-semibold text-[#17243A]">{n.title}</div>
                        <div className="text-[11px] text-[#78869B] mt-0.5 leading-snug">{n.message}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Profile / Auth */}
            {user ? (
              <div className="flex items-center gap-2 pl-2 border-l border-[#E5EAF1]">
                <div className="hidden sm:block text-right">
                  <div className="text-[12px] font-semibold text-[#17243A] leading-tight">{user.full_name}</div>
                  <div className="text-[10px] font-medium text-[#3267DB]">{user.role}</div>
                </div>
                <button
                  onClick={logout}
                  title="Sign out"
                  className="w-9 h-9 rounded-xl bg-[#F7F9FC] border border-[#E5EAF1] flex items-center justify-center text-[#526074] hover:text-[#E65B6A] transition"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => navigate('/auth')}
                className="h-9 px-3.5 rounded-xl bg-[#3267DB] text-white text-[12px] font-semibold flex items-center gap-1.5 hover:bg-[#2755BD] transition"
              >
                <LogIn className="w-3.5 h-3.5" />
                <span>Sign In</span>
              </button>
            )}
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 p-4 md:p-6 lg:p-7 max-w-[1600px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
