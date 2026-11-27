import type { RouteStop } from "../../lib/api";

interface RouteMapPreviewProps {
  stops: RouteStop[];
}

export function RouteMapPreview({ stops }: RouteMapPreviewProps) {
  const geoStops = stops.filter(
    (s): s is RouteStop & { latitude: number; longitude: number } =>
      s.latitude !== null && s.longitude !== null
  );

  if (geoStops.length < 2) {
    return null;
  }

  const lats = geoStops.map((s) => s.latitude);
  const lngs = geoStops.map((s) => s.longitude);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLng = Math.min(...lngs);
  const maxLng = Math.max(...lngs);

  const width = 320;
  const height = 180;
  const pad = 24;
  const latSpan = Math.max(maxLat - minLat, 0.001);
  const lngSpan = Math.max(maxLng - minLng, 0.001);

  const project = (lat: number, lng: number) => ({
    x: pad + ((lng - minLng) / lngSpan) * (width - pad * 2),
    y: height - pad - ((lat - minLat) / latSpan) * (height - pad * 2),
  });

  const points = geoStops.map((s) => ({
    stop: s,
    ...project(s.latitude, s.longitude),
  }));

  const polylinePoints = points.map((p) => `${p.x},${p.y}`).join(" ");

  return (
    <div className="mt-3 overflow-hidden rounded-xl border border-slate-200 bg-slate-100">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-44 w-full"
        role="img"
        aria-label="Peta urutan rute pengantaran"
      >
        <polyline
          fill="none"
          stroke="#047857"
          strokeWidth="2.5"
          strokeDasharray="4 3"
          points={polylinePoints}
        />
        {points.map((p) => {
          const fill = p.stop.is_depot
            ? "#0f172a"
            : p.stop.stop_status === "completed"
              ? "#059669"
              : p.stop.stop_status === "failed"
                ? "#e11d48"
                : "#0284c7";
          return (
            <g key={p.stop.id}>
              <circle cx={p.x} cy={p.y} r="10" fill={fill} />
              <text
                x={p.x}
                y={p.y + 3.5}
                textAnchor="middle"
                fill="#ffffff"
                fontSize="10"
                fontWeight="bold"
              >
                {p.stop.sequence_number}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
