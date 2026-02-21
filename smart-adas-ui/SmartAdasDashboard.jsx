import React, { useState, useEffect } from 'react';
import { GoogleMap, LoadScript, Marker } from '@react-google-maps/api';

const GOOGLE_MAPS_API_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY;

const mapContainerStyle = {
  width: '100%',
  height: '100%'
};

const mapOptions = {
  disableDefaultUI: true,
  zoomControl: false,
  mapTypeControl: false,
  streetViewControl: false,
  fullscreenControl: false,
  styles: [
    { elementType: "geometry", stylers: [{ color: "#0d0d0d" }] },
    { elementType: "labels.text.stroke", stylers: [{ color: "#0d0d0d" }] },
    { elementType: "labels.text.fill", stylers: [{ color: "#4a5568" }] },
    { featureType: "road", elementType: "geometry", stylers: [{ color: "#1a1a1a" }] },
    { featureType: "road", elementType: "geometry.stroke", stylers: [{ color: "#2d3748" }] },
    { featureType: "road.highway", elementType: "geometry", stylers: [{ color: "#1f2937" }] },
    { featureType: "road.highway", elementType: "geometry.stroke", stylers: [{ color: "#374151" }] },
    { featureType: "water", elementType: "geometry", stylers: [{ color: "#0a0a0a" }] },
    { featureType: "poi", elementType: "labels", stylers: [{ visibility: "off" }] }
  ]
};

function App() {
  const [gpsData, setGpsData] = useState({
    lat: 37.7749,
    lng: -122.4194,
    speed: 0
  });

  const [metrics, setMetrics] = useState({
    speed: 0,
    collisionRisk: 0,
    laneDeparture: 0,
    driverDrowsiness: 0,
    environmentRisk: 0,
    v2vRisk: 0
  });

  const [overallRisk, setOverallRisk] = useState(0);
  const [alerts, setAlerts] = useState([]);
  const [systemStatus, setSystemStatus] = useState({
    cameraStatus: 'ON',
    adasStatus: 'ACTIVE',
    gpsStatus: 'CONNECTED',
    latency: 0,
    mode: 'SAFE'
  });

  useEffect(() => {
    const interval = setInterval(() => {
      const newSpeed = Math.floor(Math.random() * 120);
      const newLat = gpsData.lat + (Math.random() - 0.5) * 0.0008;
      const newLng = gpsData.lng + (Math.random() - 0.5) * 0.0008;

      setGpsData({
        lat: newLat,
        lng: newLng,
        speed: newSpeed
      });

      const collision = Math.random();
      const lane = Math.random();
      const drowsiness = Math.random();
      const environment = Math.random();
      const v2v = Math.random();

      setMetrics({
        speed: newSpeed,
        collisionRisk: collision,
        laneDeparture: lane,
        driverDrowsiness: drowsiness,
        environmentRisk: environment,
        v2vRisk: v2v
      });

      const avgRisk = (collision + lane + drowsiness + environment + v2v) / 5;
      setOverallRisk(avgRisk);

      const newAlerts = [];
      
      if (collision > 0.75) {
        newAlerts.push({ level: 'DANGER', message: 'Imminent collision detected', icon: '⚠' });
      }
      if (lane > 0.7) {
        newAlerts.push({ level: 'WARNING', message: 'Lane departure detected', icon: '⟂' });
      }
      if (drowsiness > 0.75) {
        newAlerts.push({ level: 'DANGER', message: 'Critical driver fatigue', icon: '😴' });
      } else if (drowsiness > 0.6) {
        newAlerts.push({ level: 'WARNING', message: 'Driver attention reduced', icon: '👁' });
      }
      if (environment > 0.7) {
        newAlerts.push({ level: 'WARNING', message: 'Adverse conditions detected', icon: '🌧' });
      }
      if (v2v > 0.7) {
        newAlerts.push({ level: 'WARNING', message: 'Vehicle proximity alert', icon: '🚗' });
      }
      
      if (newAlerts.length === 0) {
        newAlerts.push({ level: 'SAFE', message: 'All systems nominal', icon: '✓' });
      }

      setAlerts(newAlerts);

      const mode = avgRisk < 0.3 ? 'SAFE' : avgRisk < 0.6 ? 'ASSIST' : 'EMERGENCY';

      setSystemStatus({
        cameraStatus: 'ON',
        adasStatus: 'ACTIVE',
        gpsStatus: 'CONNECTED',
        latency: Math.floor(Math.random() * 40) + 15,
        mode: mode
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [gpsData.lat, gpsData.lng]);

  const getRiskColor = (value) => {
    if (value < 0.3) return 'text-green-400 border-green-500/50';
    if (value < 0.6) return 'text-yellow-400 border-yellow-500/50';
    return 'text-red-400 border-red-500/50';
  };

  const getRiskBg = (value) => {
    if (value < 0.3) return 'bg-green-500/5';
    if (value < 0.6) return 'bg-yellow-500/5';
    return 'bg-red-500/5';
  };

  const getGaugeColor = (value) => {
    if (value < 0.3) return '#22c55e';
    if (value < 0.6) return '#eab308';
    return '#ef4444';
  };

  const MetricCard = ({ title, value, isPercentage, unit }) => {
    const displayValue = isPercentage ? (value * 100).toFixed(0) : value;
    const colorClass = isPercentage ? getRiskColor(value) : 'text-cyan-400 border-cyan-500/50';
    const bgClass = isPercentage ? getRiskBg(value) : 'bg-cyan-500/5';

    return (
      <div className={`${bgClass} border ${colorClass} rounded-xl p-4 backdrop-blur-sm transition-all duration-500`}>
        <div className="text-gray-500 text-[10px] uppercase tracking-[0.15em] font-medium mb-2">{title}</div>
        <div className={`${colorClass.split(' ')[0]} text-2xl font-light tracking-tight tabular-nums`}>
          {displayValue}
          <span className="text-base ml-1 opacity-60">{isPercentage ? '%' : unit || ''}</span>
        </div>
      </div>
    );
  };

  return (
    <div className="w-full h-screen bg-black text-white overflow-hidden flex flex-col font-sans antialiased">
      <div className="bg-gradient-to-b from-gray-900/95 to-black/95 backdrop-blur-xl border-b border-gray-800/50 px-8 py-4 flex items-center justify-between shadow-2xl">
        <div className="flex items-center space-x-12">
          <div className="text-xl font-extralight tracking-[0.3em] text-cyan-400 uppercase">ADAS Command</div>
          <div className="flex items-center space-x-8 text-xs">
            <div className="flex items-center space-x-2">
              <div className={`w-1.5 h-1.5 rounded-full ${systemStatus.cameraStatus === 'ON' ? 'bg-green-400 shadow-lg shadow-green-400/50' : 'bg-red-400'} animate-pulse`}></div>
              <span className="text-gray-400 uppercase tracking-wider">Camera</span>
              <span className="text-white font-medium">{systemStatus.cameraStatus}</span>
            </div>
            <div className="flex items-center space-x-2">
              <div className={`w-1.5 h-1.5 rounded-full ${systemStatus.adasStatus === 'ACTIVE' ? 'bg-green-400 shadow-lg shadow-green-400/50' : 'bg-red-400'} animate-pulse`}></div>
              <span className="text-gray-400 uppercase tracking-wider">ADAS</span>
              <span className="text-white font-medium">{systemStatus.adasStatus}</span>
            </div>
            <div className="flex items-center space-x-2">
              <div className={`w-1.5 h-1.5 rounded-full ${systemStatus.gpsStatus === 'CONNECTED' ? 'bg-green-400 shadow-lg shadow-green-400/50' : 'bg-red-400'} animate-pulse`}></div>
              <span className="text-gray-400 uppercase tracking-wider">GPS</span>
              <span className="text-white font-medium">{systemStatus.gpsStatus}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center space-x-8 text-xs">
          <div className="text-gray-400 uppercase tracking-wider">
            Latency <span className="text-cyan-400 font-mono font-medium ml-2">{systemStatus.latency}ms</span>
          </div>
          <div className={`px-5 py-1.5 rounded-full font-medium tracking-[0.15em] uppercase text-xs shadow-lg transition-all duration-300 ${
            systemStatus.mode === 'SAFE' ? 'bg-green-500/20 text-green-400 border border-green-500/30 shadow-green-500/20' :
            systemStatus.mode === 'ASSIST' ? 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 shadow-yellow-500/20' :
            'bg-red-500/20 text-red-400 border border-red-500/30 shadow-red-500/20'
          }`}>
            {systemStatus.mode}
          </div>
        </div>
      </div>

      <div className="flex-1 grid grid-cols-12 gap-5 p-5 overflow-hidden">
        <div className="col-span-8 grid grid-rows-2 gap-5">
          <div className="bg-gray-900/50 rounded-2xl overflow-hidden border border-gray-800/50 backdrop-blur-sm shadow-2xl">
            <LoadScript googleMapsApiKey={GOOGLE_MAPS_API_KEY}>
              <GoogleMap
                mapContainerStyle={mapContainerStyle}
                center={{ lat: gpsData.lat, lng: gpsData.lng }}
                zoom={16}
                options={mapOptions}
              >
                <Marker
                  position={{ lat: gpsData.lat, lng: gpsData.lng }}
                  icon={{
                    path: window.google?.maps?.SymbolPath?.CIRCLE || 0,
                    fillColor: '#22c55e',
                    fillOpacity: 1,
                    strokeColor: '#ffffff',
                    strokeWeight: 3,
                    scale: 10
                  }}
                />
              </GoogleMap>
            </LoadScript>
            <div className="absolute top-4 left-4 bg-black/80 backdrop-blur-md border border-gray-700/50 rounded-lg px-4 py-2">
              <div className="text-[10px] text-gray-400 uppercase tracking-wider mb-1">Live Position</div>
              <div className="text-xs font-mono text-green-400">{gpsData.lat.toFixed(6)}, {gpsData.lng.toFixed(6)}</div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-5">
            <div className="bg-gray-900/50 rounded-2xl overflow-hidden border border-gray-800/50 backdrop-blur-sm shadow-2xl relative group">
              <img
                src="http://localhost:8000/exterior_feed"
                alt="Exterior"
                className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black via-black/20 to-transparent"></div>
              <div className="absolute bottom-0 left-0 right-0 p-5">
                <div className="text-[10px] text-gray-400 uppercase tracking-[0.15em] mb-1">Exterior Camera</div>
                <div className="text-sm text-cyan-400 font-light tracking-wide">Hazard Detection</div>
              </div>
              <div className="absolute top-3 right-3 w-2 h-2 bg-red-500 rounded-full animate-pulse shadow-lg shadow-red-500/50"></div>
            </div>

            <div className="bg-gray-900/50 rounded-2xl overflow-hidden border border-gray-800/50 backdrop-blur-sm shadow-2xl relative group">
              <img
                src="http://localhost:8000/interior_feed"
                alt="Interior"
                className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black via-black/20 to-transparent"></div>
              <div className="absolute bottom-0 left-0 right-0 p-5">
                <div className="text-[10px] text-gray-400 uppercase tracking-[0.15em] mb-1">Interior Camera</div>
                <div className="text-sm text-cyan-400 font-light tracking-wide">Driver Monitoring</div>
              </div>
              <div className="absolute top-3 right-3 w-2 h-2 bg-red-500 rounded-full animate-pulse shadow-lg shadow-red-500/50"></div>
            </div>
          </div>
        </div>

        <div className="col-span-4 flex flex-col gap-5">
          <div className="bg-gradient-to-br from-gray-900/80 to-black/80 rounded-2xl border border-gray-800/50 backdrop-blur-sm shadow-2xl p-6 flex flex-col items-center justify-center">
            <div className="text-[10px] text-gray-400 uppercase tracking-[0.2em] mb-4">Overall Risk Level</div>
            <div className="relative w-44 h-44">
              <svg className="transform -rotate-90 w-44 h-44" viewBox="0 0 176 176">
                <circle
                  cx="88"
                  cy="88"
                  r="80"
                  stroke="#1a1a1a"
                  strokeWidth="8"
                  fill="none"
                />
                <circle
                  cx="88"
                  cy="88"
                  r="80"
                  stroke={getGaugeColor(overallRisk)}
                  strokeWidth="8"
                  fill="none"
                  strokeDasharray={`${overallRisk * 502.65} 502.65`}
                  strokeLinecap="round"
                  className="transition-all duration-700 ease-out"
                  style={{ filter: `drop-shadow(0 0 8px ${getGaugeColor(overallRisk)}40)` }}
                />
              </svg>
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="text-center">
                  <div className={`text-5xl font-extralight tracking-tight tabular-nums ${getRiskColor(overallRisk).split(' ')[0]}`}>
                    {(overallRisk * 100).toFixed(0)}
                  </div>
                  <div className="text-[10px] text-gray-500 uppercase tracking-[0.2em] mt-1">Risk Score</div>
                </div>
              </div>
            </div>
          </div>

          <div className="bg-gradient-to-br from-gray-900/80 to-black/80 rounded-2xl border border-gray-800/50 backdrop-blur-sm shadow-2xl p-5 flex-1 overflow-hidden flex flex-col">
            <div className="text-[10px] text-gray-400 uppercase tracking-[0.2em] mb-4">Active Alerts</div>
            <div className="space-y-2.5 overflow-y-auto flex-1 pr-2 scrollbar-thin scrollbar-thumb-gray-700 scrollbar-track-transparent">
              {alerts.map((alert, index) => (
                <div
                  key={index}
                  className={`rounded-xl p-3.5 border transition-all duration-300 backdrop-blur-sm ${
                    alert.level === 'SAFE' ? 'bg-green-500/10 border-green-500/30' :
                    alert.level === 'WARNING' ? 'bg-yellow-500/10 border-yellow-500/30' :
                    'bg-red-500/10 border-red-500/30'
                  }`}
                >
                  <div className="flex items-start space-x-3">
                    <div className={`text-xl ${
                      alert.level === 'SAFE' ? 'text-green-400' :
                      alert.level === 'WARNING' ? 'text-yellow-400' :
                      'text-red-400'
                    }`}>
                      {alert.icon}
                    </div>
                    <div className="flex-1">
                      <div className={`text-[10px] font-medium uppercase tracking-wider mb-1 ${
                        alert.level === 'SAFE' ? 'text-green-400' :
                        alert.level === 'WARNING' ? 'text-yellow-400' :
                        'text-red-400'
                      }`}>
                        {alert.level}
                      </div>
                      <div className="text-xs text-gray-300 font-light leading-relaxed">{alert.message}</div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="col-span-12 grid grid-cols-6 gap-4">
          <MetricCard title="Vehicle Speed" value={metrics.speed} isPercentage={false} unit="km/h" />
          <MetricCard title="Collision Risk" value={metrics.collisionRisk} isPercentage={true} />
          <MetricCard title="Lane Departure" value={metrics.laneDeparture} isPercentage={true} />
          <MetricCard title="Driver Drowsiness" value={metrics.driverDrowsiness} isPercentage={true} />
          <MetricCard title="Environment Risk" value={metrics.environmentRisk} isPercentage={true} />
          <MetricCard title="V2V Risk" value={metrics.v2vRisk} isPercentage={true} />
        </div>
      </div>
    </div>
  );
}

export default App;