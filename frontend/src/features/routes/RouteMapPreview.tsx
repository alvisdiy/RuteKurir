import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { RouteStop } from "../../lib/api";

interface RouteMapPreviewProps {
  stops: RouteStop[];
}

function markerIcon(label: string, color: string) {
  return L.divIcon({
    className: "",
    html: `<div style="background:${color};color:#fff;border-radius:9999px;width:26px;height:26px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.35)">${label}</div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

export function RouteMapPreview({ stops }: RouteMapPreviewProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);

  const geoStops = stops.filter(
    (s): s is RouteStop & { latitude: number; longitude: number } =>
      s.latitude !== null && s.longitude !== null
  );

  useEffect(() => {
    if (!containerRef.current || geoStops.length < 1) return;
    if (!mapRef.current) {
      mapRef.current = L.map(containerRef.current, {
        scrollWheelZoom: false,
      });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(mapRef.current);
    }
    const map = mapRef.current;

    const layers: L.Layer[] = [];
    const latLngs = geoStops.map(
      (s) => [s.latitude, s.longitude] as [number, number]
    );
    if (latLngs.length >= 2) {
      layers.push(
        L.polyline(latLngs, { color: "#047857", weight: 3, dashArray: "6 4" }).addTo(map)
      );
    }
    for (const stop of geoStops) {
      const color = stop.is_depot
        ? "#0f172a"
        : stop.stop_status === "completed"
          ? "#059669"
          : stop.stop_status === "failed"
            ? "#e11d48"
            : "#0284c7";
      const marker = L.marker([stop.latitude, stop.longitude], {
        icon: markerIcon(String(stop.sequence_number), color),
      })
        .addTo(map)
        .bindPopup(
          `<strong>#${stop.sequence_number} ${stop.is_depot ? "Depot" : "Stop"}</strong><br/>${stop.address_text ?? ""}`
        );
      layers.push(marker);
    }
    if (latLngs.length === 1) {
      map.setView(latLngs[0], 15);
    } else {
      map.fitBounds(L.latLngBounds(latLngs), { padding: [28, 28] });
    }
    // Leaflet needs a size recalculation when mounted inside tabs.
    setTimeout(() => map.invalidateSize(), 0);

    return () => {
      for (const layer of layers) layer.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(geoStops.map((s) => [s.id, s.latitude, s.longitude, s.stop_status]))]);

  useEffect(() => {
    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  if (geoStops.length < 1) return null;

  return (
    <div className="mt-3 overflow-hidden rounded-xl border border-slate-200">
      <div
        ref={containerRef}
        className="h-56 w-full"
        role="img"
        aria-label="Peta urutan rute pengantaran (OpenStreetMap)"
      />
    </div>
  );
}
