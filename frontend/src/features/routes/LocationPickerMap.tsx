import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

interface LocationPickerMapProps {
  initialLatitude: number | null;
  initialLongitude: number | null;
  onLocationChange: (latitude: number, longitude: number) => void;
}

/**
 * Manual pin picker for addresses the free geocoder could not resolve.
 * Tap the map or drag the pin, then the parent saves the coordinates
 * through the existing confirm-location endpoint.
 */
export function LocationPickerMap({
  initialLatitude,
  initialLongitude,
  onLocationChange,
}: LocationPickerMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const onChangeRef = useRef(onLocationChange);
  onChangeRef.current = onLocationChange;

  useEffect(() => {
    if (!containerRef.current) return;
    const hasInitial = initialLatitude !== null && initialLongitude !== null;
    const center: [number, number] = hasInitial
      ? [initialLatitude, initialLongitude]
      : [-6.2088, 106.8456]; // Jakarta fallback
    const map = L.map(containerRef.current).setView(center, hasInitial ? 15 : 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);

    const marker = L.marker(center, { draggable: true }).addTo(map);
    const report = () => {
      const pos = marker.getLatLng();
      onChangeRef.current(pos.lat, pos.lng);
    };
    report();
    marker.on("dragend", report);
    map.on("click", (event: L.LeafletMouseEvent) => {
      marker.setLatLng(event.latlng);
      report();
    });
    setTimeout(() => map.invalidateSize(), 0);

    return () => {
      map.remove();
    };
    // Mount once per package picker; initial position is a starting point.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div
      ref={containerRef}
      className="h-48 w-full overflow-hidden rounded-lg border border-amber-300"
      role="img"
      aria-label="Peta untuk menaruh pin lokasi manual (OpenStreetMap)"
    />
  );
}
