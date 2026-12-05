import "leaflet/dist/leaflet.css";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";

/** @param {{location: any}} props */
export default function LiveMap({ location }) {
  if (!location) return null;

  const center = [location.latitude, location.longitude];

  return (
    <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
      <div className="h-64 w-full">
        <MapContainer center={center} zoom={7} className="h-full w-full" scrollWheelZoom={false}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <CircleMarker center={center} radius={9} pathOptions={{ color: "#1e3a8a", fillColor: "#2563eb", fillOpacity: 0.9 }}>
            <Popup>
              <div className="text-xs">
                <strong>Train {location.train_no}</strong>
                <div>Mode: {location.mode}</div>
                {location.next_station && <div>Next: {location.next_station.name}</div>}
              </div>
            </Popup>
          </CircleMarker>
        </MapContainer>
      </div>
    </div>
  );
}
