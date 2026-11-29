import { useState } from "react";
import { LocationPickerMap } from "./LocationPickerMap";
import { RouteMapPreview } from "./RouteMapPreview";
import {
  apiRequest,
  type DeliveryStop,
  type PackageItem,
  type PackageValidationItem,
  type RouteVersion,
  type ValidateAddressesResponse,
} from "../../lib/api";

interface RoutePlannerPanelProps {
  manifestId: string;
  packages: PackageItem[];
  stops: DeliveryStop[];
  route: RouteVersion | null;
  onUpdateStatus: (
    packageId: string,
    status: "delivered" | "failed",
    note: string | null
  ) => Promise<void>;
  onRefresh: () => Promise<void>;
}

export function RoutePlannerPanel({
  manifestId,
  packages,
  stops,
  route,
  onUpdateStatus,
  onRefresh,
}: RoutePlannerPanelProps) {
  const [validationResults, setValidationResults] = useState<
    PackageValidationItem[]
  >([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pickerFor, setPickerFor] = useState<string | null>(null);
  const [picked, setPicked] = useState<{ latitude: number; longitude: number } | null>(
    null
  );

  const handleValidateAddresses = async () => {
    setBusy(true);
    setError(null);
    try {
      const resp = await apiRequest<ValidateAddressesResponse>(
        `/manifests/${manifestId}/validate-addresses`,
        { method: "POST", body: JSON.stringify({}) }
      );
      setValidationResults(resp.results);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validasi alamat gagal");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmCandidate = async (
    packageId: string,
    formattedAddress: string,
    latitude: number,
    longitude: number
  ) => {
    setBusy(true);
    setError(null);
    try {
      await apiRequest(`/packages/${packageId}/confirm-location`, {
        method: "POST",
        body: JSON.stringify({
          normalized_address: formattedAddress,
          latitude,
          longitude,
        }),
      });
      setValidationResults((prev) =>
        prev.filter((item) => item.package_id !== packageId)
      );
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal konfirmasi lokasi");
    } finally {
      setBusy(false);
    }
  };

  const handleOptimize = async () => {
    setBusy(true);
    setError(null);
    try {
      await apiRequest<RouteVersion>(`/manifests/${manifestId}/optimize`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Optimasi rute gagal");
    } finally {
      setBusy(false);
    }
  };

  const issueItems = validationResults.filter((r) => r.status !== "valid");

  return (
    <div className="flex flex-col gap-4">
      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleValidateAddresses()}
            className="rounded-xl bg-slate-900 px-3 py-2.5 text-xs font-semibold text-white disabled:opacity-60"
          >
            1. Validasi Alamat
          </button>
          <button
            type="button"
            disabled={busy || stops.length === 0}
            onClick={() => void handleOptimize()}
            className="rounded-xl bg-emerald-700 px-3 py-2.5 text-xs font-semibold text-white disabled:opacity-60"
          >
            2. Optimasi Rute
          </button>
        </div>

        {error && (
          <p className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">
            {error}
          </p>
        )}

        {issueItems.length > 0 && (
          <div className="mt-3 flex flex-col gap-2 rounded-xl bg-amber-50 p-3 ring-1 ring-amber-200">
            <p className="text-xs font-semibold text-amber-900">
              Alamat perlu konfirmasi ({issueItems.length}):
            </p>
            {issueItems.map((item) => (
              <div key={item.package_id} className="text-xs text-amber-900">
                <p className="font-medium">
                  Status: {item.status} — {item.error_message}
                </p>
                {item.candidates.length > 0 && (
                  <div className="mt-1 flex flex-col gap-1">
                    {item.candidates.map((c, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() =>
                          void handleConfirmCandidate(
                            item.package_id,
                            c.formatted_address,
                            c.latitude,
                            c.longitude
                          )
                        }
                        className="rounded-lg bg-white px-2.5 py-1.5 text-left text-xs text-slate-800 ring-1 ring-amber-300"
                      >
                        Pilih: {c.formatted_address}
                      </button>
                    ))}
                  </div>
                )}
                <div className="mt-2">
                  {pickerFor !== item.package_id ? (
                    <button
                      type="button"
                      onClick={() => {
                        setPickerFor(item.package_id);
                        setPicked(null);
                      }}
                      className="rounded-lg bg-amber-600 px-2.5 py-1.5 text-xs font-semibold text-white"
                    >
                      Atur pin manual di peta
                    </button>
                  ) : (
                    <div className="flex flex-col gap-2">
                      <LocationPickerMap
                        initialLatitude={
                          item.candidates[0]?.latitude ??
                          packages.find((p) => p.id === item.package_id)?.latitude ??
                          stops[0]?.latitude ??
                          null
                        }
                        initialLongitude={
                          item.candidates[0]?.longitude ??
                          packages.find((p) => p.id === item.package_id)?.longitude ??
                          stops[0]?.longitude ??
                          null
                        }
                        onLocationChange={(latitude, longitude) =>
                          setPicked({ latitude, longitude })
                        }
                      />
                      <p className="text-[11px] text-amber-900">
                        Ketuk peta atau geser pin ke lokasi yang benar
                        {picked &&
                          ` (${picked.latitude.toFixed(5)}, ${picked.longitude.toFixed(5)})`}
                        , lalu simpan.
                      </p>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          disabled={busy || !picked}
                          onClick={() => {
                            const pkg = packages.find(
                              (p) => p.id === item.package_id
                            );
                            if (!picked || !pkg) return;
                            void handleConfirmCandidate(
                              item.package_id,
                              pkg.address_text,
                              picked.latitude,
                              picked.longitude
                            ).then(() => setPickerFor(null));
                          }}
                          className="rounded-lg bg-emerald-700 px-2.5 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                        >
                          Simpan pin ini
                        </button>
                        <button
                          type="button"
                          onClick={() => setPickerFor(null)}
                          className="rounded-lg bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 ring-1 ring-amber-300"
                        >
                          Batal
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900">
            Urutan Rute &amp; Pengantaran
          </h3>
          {route && (
            <span className="text-[11px] font-medium text-slate-600">
              v{route.version_number} •{" "}
              {route.traffic_aware ? "Traffic-aware" : "Tanpa data lalu lintas"}
            </span>
          )}
        </div>

        {route?.total_duration_seconds !== null &&
          route?.total_duration_seconds !== undefined && (
            <p className="mt-1 text-xs text-emerald-700 font-medium">
              Estimasi total perjalanan:{" "}
              {Math.round(route.total_duration_seconds / 60)} menit (
              {route.provider || "N/A"})
            </p>
          )}

        {!route ? (
          <p className="mt-3 text-xs text-slate-500">
            Validasi alamat lalu jalankan Optimasi Rute untuk melihat urutan stop.
            Saat ini terdapat {stops.length} delivery stop terkelompok.
          </p>
        ) : (
          <>
            <RouteMapPreview stops={route.stops} />
            <ol className="mt-3 flex flex-col gap-3">
            {route.stops.map((rs) => {
              const stopPackages = rs.delivery_stop_id
                ? packages.filter((p) => p.delivery_stop_id === rs.delivery_stop_id)
                : [];
              const navUrl =
                rs.latitude !== null && rs.longitude !== null
                  ? `https://www.google.com/maps/dir/?api=1&destination=${rs.latitude},${rs.longitude}`
                  : null;

              return (
                <li
                  key={rs.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-bold uppercase text-emerald-700">
                        #{rs.sequence_number} {rs.is_depot ? "Depot" : "Stop"}
                      </p>
                      <p className="mt-0.5 font-medium text-slate-900">
                        {rs.address_text || "Alamat tidak tersedia"}
                      </p>
                      {rs.estimated_duration_seconds !== null && (
                        <p className="text-xs text-slate-500">
                          Leg: ~{Math.round(rs.estimated_duration_seconds / 60)} mnt
                        </p>
                      )}
                    </div>
                    {navUrl && (
                      <a
                        href={navUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-white"
                      >
                        Navigasi
                      </a>
                    )}
                  </div>

                  {stopPackages.length > 0 && (
                    <div className="mt-2.5 flex flex-col gap-2 border-t border-slate-200 pt-2">
                      {stopPackages.map((pkg) => (
                        <div
                          key={pkg.id}
                          className="flex items-center justify-between gap-2 rounded-lg bg-white p-2 text-xs"
                        >
                          <div>
                            <p className="font-semibold text-slate-900">
                              {pkg.recipient_name}
                            </p>
                            <p className="text-slate-500">{pkg.delivery_status}</p>
                          </div>
                          <div className="flex gap-1.5">
                            <button
                              type="button"
                              onClick={() =>
                                void onUpdateStatus(pkg.id, "delivered", null)
                              }
                              className="rounded-lg bg-emerald-700 px-2.5 py-1.5 font-semibold text-white"
                            >
                              Terkirim
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                const note = window.prompt(
                                  "Alasan gagal antar (opsional):"
                                );
                                void onUpdateStatus(
                                  pkg.id,
                                  "failed",
                                  note || null
                                );
                              }}
                              className="rounded-lg bg-rose-700 px-2.5 py-1.5 font-semibold text-white"
                            >
                              Gagal
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
            </ol>
          </>
        )}
      </section>
    </div>
  );
}
