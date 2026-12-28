import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from './contexts/AuthContext';
import { LocationProvider } from './contexts/LocationContext';
import { AppLayout } from './components/AppLayout';
import { OverviewPage } from './pages/OverviewPage';
import { BengaluruMapPage } from './pages/BengaluruMapPage';
import { MarketAnalysisPage } from './pages/MarketAnalysisPage';
import { DemographicIntelligencePage } from './pages/DemographicIntelligencePage';
import { CompetitionAnalysisPage } from './pages/CompetitionAnalysisPage';
import { DemandAnalysisPage } from './pages/DemandAnalysisPage';
import { LocationScoringPage } from './pages/LocationScoringPage';
import { ExpansionOpportunitiesPage } from './pages/ExpansionOpportunitiesPage';
import { SiteComparisonPage } from './pages/SiteComparisonPage';
import { ReportsPage } from './pages/ReportsPage';
import { DatasetManagementPage } from './pages/DatasetManagementPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { SettingsPage } from './pages/SettingsPage';
import { AuthPage } from './pages/AuthPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <LocationProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/auth" element={<AuthPage />} />
              <Route
                path="/*"
                element={
                  <AppLayout>
                    <Routes>
                      <Route path="/" element={<OverviewPage />} />
                      <Route path="/map" element={<BengaluruMapPage />} />
                      <Route path="/market-analysis" element={<MarketAnalysisPage />} />
                      <Route path="/demographics" element={<DemographicIntelligencePage />} />
                      <Route path="/competition" element={<CompetitionAnalysisPage />} />
                      <Route path="/demand" element={<DemandAnalysisPage />} />
                      <Route path="/scoring" element={<LocationScoringPage />} />
                      <Route path="/expansion" element={<ExpansionOpportunitiesPage />} />
                      <Route path="/comparison" element={<SiteComparisonPage />} />
                      <Route path="/reports" element={<ReportsPage />} />
                      <Route path="/datasets" element={<DatasetManagementPage />} />
                      <Route path="/data-sources" element={<DataSourcesPage />} />
                      <Route path="/settings" element={<SettingsPage />} />
                      <Route path="*" element={<Navigate to="/" replace />} />
                    </Routes>
                  </AppLayout>
                }
              />
            </Routes>
          </BrowserRouter>
        </LocationProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
