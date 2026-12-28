import React, { createContext, useContext, useState } from 'react';

interface SelectedPlace {
  neighbourhood_id: number;
  name: string;
  lat: number;
  lon: number;
  zone?: string;
}

interface LocationContextValue {
  selectedZone: string;
  setSelectedZone: (zone: string) => void;
  selectedPlace: SelectedPlace | null;
  setSelectedPlace: (p: SelectedPlace | null) => void;
  dateRange: string;
  setDateRange: (r: string) => void;
}

const LocationContext = createContext<LocationContextValue | null>(null);

export function LocationProvider({ children }: { children: React.ReactNode }) {
  const [selectedZone, setSelectedZone] = useState('All');
  const [selectedPlace, setSelectedPlace] = useState<SelectedPlace | null>(null);
  const [dateRange, setDateRange] = useState('Census 2011 Baseline + OSM 2026');

  return (
    <LocationContext.Provider value={{ selectedZone, setSelectedZone, selectedPlace, setSelectedPlace, dateRange, setDateRange }}>
      {children}
    </LocationContext.Provider>
  );
}

export function useLocationContext() {
  const ctx = useContext(LocationContext);
  if (!ctx) throw new Error('useLocationContext must be used inside LocationProvider');
  return ctx;
}
