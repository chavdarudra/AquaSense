import React from 'react';
import { MapContainer, TileLayer, Polygon, Polyline, Marker, Popup } from 'react-leaflet';
import L from 'leaflet';

interface Zone {
  id: string;
  name: string;
  boundary_geojson: {
    type: string;
    coordinates: number[][][];
  };
  leak_score?: number;
  status: string;
}

interface Pipe {
  id: string;
  geometry_geojson: {
    type: string;
    coordinates: number[][];
  };
  material: string;
  diameter_mm: number;
}

interface Sensor {
  id: string;
  device_id: string;
  sensor_type: string;
  location_geojson: {
    type: string;
    coordinates: number[];
  };
  status: string;
}

interface GISMapProps {
  zones: Zone[];
  pipes: Pipe[];
  sensors: Sensor[];
  onSelectZone: (zoneId: string) => void;
}

// Color coding mapping based on Leak Probability Score
const getZoneColor = (score: number = 0): string => {
  if (score >= 90) return '#d946ef'; // Critical (Fuchsia)
  if (score >= 80) return '#ef4444'; // High (Red)
  if (score >= 70) return '#f59e0b'; // Medium (Amber)
  return '#10b981'; // Low (Emerald)
};

// SVG DivIcons for Leaflet (solves Vite asset load issues and matches premium style)
const createMarkerIcon = (color: string, glowClass: string) => L.divIcon({
  html: `<div class="w-3.5 h-3.5 rounded-full border-2 border-slate-900 ${glowClass}" style="background-color: ${color};"></div>`,
  className: 'custom-leaflet-marker',
  iconSize: [14, 14],
  iconAnchor: [7, 7]
});

const activeSensorIcon = createMarkerIcon('#06b6d4', 'cyan-glow'); // Cyan
const offlineSensorIcon = createMarkerIcon('#64748b', ''); // Muted slate

export const GISMap: React.FC<GISMapProps> = ({ zones, pipes, sensors, onSelectZone }) => {
  // Center map on Sector 12 area (typical coordinates Ahmedabad/Mumbai region as standard default)
  const defaultCenter: [number, number] = [23.0225, 72.5714]; 

  return (
    <div className="w-full h-[550px] rounded-xl overflow-hidden border border-slate-800 relative z-10 shadow-2xl">
      <MapContainer
        center={defaultCenter}
        zoom={14}
        scrollWheelZoom={true}
        className="w-full h-full"
      >
        {/* Dark mode premium map tiles */}
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        />

        {/* 1. Render DMA Zone Boundaries */}
        {zones.map((zone) => {
          // GeoJSON coordinates are [lng, lat], Leaflet Polygon expects [lat, lng]
          const coords = zone.boundary_geojson.coordinates[0].map(
            (pt) => [pt[1], pt[0]] as [number, number]
          );
          
          const zoneColor = getZoneColor(zone.leak_score);

          return (
            <Polygon
              key={zone.id}
              positions={coords}
              eventHandlers={{
                click: () => onSelectZone(zone.id)
              }}
              pathOptions={{
                fillColor: zoneColor,
                fillOpacity: 0.25,
                color: zoneColor,
                weight: 2,
                dashArray: zone.leak_score && zone.leak_score >= 70 ? '4, 4' : undefined
              }}
            >
              <Popup>
                <div className="text-sm p-1">
                  <h4 className="font-bold text-base text-cyan-400 mb-1">{zone.name}</h4>
                  <div className="space-y-1">
                    <p><span className="text-slate-400">Leak Probability:</span> <span className="font-semibold text-slate-100">{zone.leak_score || 0}%</span></p>
                    <p><span className="text-slate-400">Status:</span> <span className={`capitalize font-semibold ${zone.status === 'active' ? 'text-emerald-400' : 'text-slate-400'}`}>{zone.status}</span></p>
                    <button 
                      onClick={() => onSelectZone(zone.id)}
                      className="mt-2 w-full text-center text-xs bg-slate-800 hover:bg-cyan-950 border border-slate-700 hover:border-cyan-800 text-cyan-400 font-semibold py-1 rounded transition duration-200"
                    >
                      View Analytics
                    </button>
                  </div>
                </div>
              </Popup>
            </Polygon>
          );
        })}

        {/* 2. Render Pipe Line Segments */}
        {pipes.map((pipe) => {
          const coords = pipe.geometry_geojson.coordinates.map(
            (pt) => [pt[1], pt[0]] as [number, number]
          );

          return (
            <Polyline
              key={pipe.id}
              positions={coords}
              pathOptions={{
                color: '#334155', // slate-700
                weight: 3,
                opacity: 0.8
              }}
            >
              <Popup>
                <div className="text-sm p-1">
                  <h4 className="font-bold text-slate-300 mb-1">Pipe Segment</h4>
                  <p><span className="text-slate-400">Material:</span> {pipe.material || 'Ductile Iron'}</p>
                  <p><span className="text-slate-400">Diameter:</span> {pipe.diameter_mm || 150} mm</p>
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {/* 3. Render IoT Sensors Markers */}
        {sensors.map((sensor) => {
          const coord = sensor.location_geojson.coordinates;
          const position: [number, number] = [coord[1], coord[0]];
          const icon = sensor.status === 'active' ? activeSensorIcon : offlineSensorIcon;

          return (
            <Marker
              key={sensor.id}
              position={position}
              icon={icon}
            >
              <Popup>
                <div className="text-sm p-1">
                  <h4 className="font-bold text-cyan-400 mb-1">{sensor.device_id}</h4>
                  <p><span className="text-slate-400">Type:</span> <span className="capitalize">{sensor.sensor_type}</span></p>
                  <p><span className="text-slate-400">Status:</span> <span className={`capitalize font-semibold ${sensor.status === 'active' ? 'text-emerald-400' : 'text-rose-400'}`}>{sensor.status}</span></p>
                </div>
              </Popup>
            </Marker>
          );
        })}
      </MapContainer>
    </div>
  );
};
