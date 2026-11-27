import { useCallback, useEffect, useState } from "react";
import { AuthCard } from "../features/auth/AuthCard";
import { DepotManifestPanel } from "../features/manifests/DepotManifestPanel";
import { PackagesPanel } from "../features/packages/PackagesPanel";
import { RoutePlannerPanel } from "../features/routes/RoutePlannerPanel";
import {
  apiRequest,
  getAuthToken,
  setAuthToken,
  type DeliveryStop,
  type Depot,
  type Manifest,
  type PackageItem,
  type RouteVersion,
  type User,
} from "../lib/api";
import {
  enqueueStatusUpdate,
  listPendingStatusUpdates,
  loadManifestSnapshot,
  removePendingStatusUpdate,
  saveManifestSnapshot,
} from "../lib/offlineDb";

type MainTab = "manifests" | "packages" | "route";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [online, setOnline] = useState(navigator.onLine);
  const [pendingSyncCount, setPendingSyncCount] = useState(0);
  const [tab, setTab] = useState<MainTab>("manifests");

  const [depots, setDepots] = useState<Depot[]>([]);
  const [manifests, setManifests] = useState<Manifest[]>([]);
  const [selectedManifest, setSelectedManifest] = useState<Manifest | null>(
    null
  );
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [stops, setStops] = useState<DeliveryStop[]>([]);
  const [route, setRoute] = useState<RouteVersion | null>(null);
  const [bannerError, setBannerError] = useState<string | null>(null);

  const refreshPendingCount = useCallback(async () => {
    const items = await listPendingStatusUpdates();
    setPendingSyncCount(items.length);
  }, []);

  const syncOfflineQueue = useCallback(async () => {
    if (!navigator.onLine) return;
    const items = await listPendingStatusUpdates();
    for (const item of items) {
      if (item.id === undefined) continue;
      try {
        await apiRequest(`/packages/${item.packageId}/status`, {
          method: "POST",
          body: JSON.stringify({
            delivery_status: item.delivery_status,
            failure_note: item.failure_note,
          }),
        });
        await removePendingStatusUpdate(item.id);
      } catch {
        break;
      }
    }
    await refreshPendingCount();
  }, [refreshPendingCount]);

  const loadWorkspace = useCallback(async () => {
    setBannerError(null);
    try {
      const [depotList, manifestList] = await Promise.all([
        apiRequest<Depot[]>("/depots"),
        apiRequest<Manifest[]>("/manifests"),
      ]);
      setDepots(depotList);
      setManifests(manifestList);
      setSelectedManifest((prev) => {
        if (prev && manifestList.some((m) => m.id === prev.id)) {
          return manifestList.find((m) => m.id === prev.id) ?? prev;
        }
        return manifestList[0] ?? null;
      });
    } catch (err) {
      setBannerError(
        err instanceof Error ? err.message : "Gagal memuat data server"
      );
    }
  }, []);

  const loadManifestDetails = useCallback(async (manifest: Manifest | null) => {
    if (!manifest) {
      setPackages([]);
      setStops([]);
      setRoute(null);
      return;
    }

    if (!navigator.onLine) {
      const cached = await loadManifestSnapshot(manifest.id);
      if (cached) {
        setPackages(cached.packages);
        setStops(cached.stops);
        setRoute(cached.route);
      }
      return;
    }

    try {
      const [pkgList, stopList] = await Promise.all([
        apiRequest<PackageItem[]>(`/manifests/${manifest.id}/packages`),
        apiRequest<DeliveryStop[]>(`/manifests/${manifest.id}/stops`),
      ]);
      let activeRoute: RouteVersion | null = null;
      try {
        activeRoute = await apiRequest<RouteVersion>(
          `/manifests/${manifest.id}/route`
        );
      } catch {
        activeRoute = null;
      }
      setPackages(pkgList);
      setStops(stopList);
      setRoute(activeRoute);

      await saveManifestSnapshot({
        manifestId: manifest.id,
        manifest,
        packages: pkgList,
        stops: stopList,
        route: activeRoute,
        savedAt: new Date().toISOString(),
      });
    } catch {
      const cached = await loadManifestSnapshot(manifest.id);
      if (cached) {
        setPackages(cached.packages);
        setStops(cached.stops);
        setRoute(cached.route);
      }
    }
  }, []);

  useEffect(() => {
    const onOnline = () => {
      setOnline(true);
      void syncOfflineQueue().then(() => loadManifestDetails(selectedManifest));
    };
    const onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    void refreshPendingCount();
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [loadManifestDetails, refreshPendingCount, selectedManifest, syncOfflineQueue]);

  useEffect(() => {
    const checkAuth = async () => {
      const token = getAuthToken();
      if (!token) {
        setAuthChecked(true);
        return;
      }
      try {
        const me = await apiRequest<User>("/users/me");
        setUser(me);
      } catch {
        setAuthToken(null);
        setUser(null);
      } finally {
        setAuthChecked(true);
      }
    };
    void checkAuth();
  }, []);

  useEffect(() => {
    if (user) {
      void loadWorkspace();
    }
  }, [user, loadWorkspace]);

  useEffect(() => {
    void loadManifestDetails(selectedManifest);
  }, [selectedManifest, loadManifestDetails]);

  const handleUpdatePackageStatus = async (
    packageId: string,
    delivery_status: "delivered" | "failed",
    failure_note: string | null
  ) => {
    if (!navigator.onLine) {
      await enqueueStatusUpdate({ packageId, delivery_status, failure_note });
      await refreshPendingCount();
      setPackages((prev) =>
        prev.map((p) =>
          p.id === packageId ? { ...p, delivery_status, failure_note } : p
        )
      );
      return;
    }
    try {
      await apiRequest(`/packages/${packageId}/status`, {
        method: "POST",
        body: JSON.stringify({ delivery_status, failure_note }),
      });
      await loadManifestDetails(selectedManifest);
    } catch {
      await enqueueStatusUpdate({ packageId, delivery_status, failure_note });
      await refreshPendingCount();
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-4 pb-20">
      <main className="mx-auto flex w-full max-w-md flex-col gap-4">
        <header className="flex items-center justify-between rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
          <div>
            <h1 className="text-xl font-bold text-slate-900">RuteKurir</h1>
            <p className="text-xs text-slate-500">
              {online ? "Online" : "Offline Mode"}
              {pendingSyncCount > 0 && ` • ${pendingSyncCount} pending sync`}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {pendingSyncCount > 0 && online && (
              <button
                type="button"
                onClick={() => void syncOfflineQueue()}
                className="rounded-lg bg-amber-600 px-2.5 py-1.5 text-xs font-semibold text-white"
              >
                Sync
              </button>
            )}
            {user && (
              <button
                type="button"
                onClick={() => {
                  setAuthToken(null);
                  setUser(null);
                }}
                className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-semibold text-slate-700"
              >
                Keluar
              </button>
            )}
          </div>
        </header>

        {bannerError && (
          <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">
            {bannerError}
          </p>
        )}

        {!authChecked ? (
          <p className="text-center text-sm text-slate-500">Memuat sesi...</p>
        ) : !user ? (
          <AuthCard onAuthenticated={(u) => setUser(u)} />
        ) : (
          <>
            <nav className="grid grid-cols-3 gap-1 rounded-2xl bg-white p-1.5 shadow-sm ring-1 ring-slate-200 text-xs font-semibold">
              {(
                [
                  ["manifests", "Manifest"],
                  ["packages", "Paket"],
                  ["route", "Rute & Antar"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={`rounded-xl py-2.5 ${
                    tab === key
                      ? "bg-emerald-700 text-white"
                      : "text-slate-600"
                  }`}
                >
                  {label}
                </button>
              ))}
            </nav>

            {tab !== "manifests" && selectedManifest && (
              <section className="flex items-center justify-between rounded-2xl bg-white px-4 py-3 text-xs shadow-sm ring-1 ring-slate-200">
                <div>
                  <p className="font-bold text-slate-900">
                    Manifest {selectedManifest.manifest_date}
                  </p>
                  <p className="text-slate-600">
                    {packages.filter((p) => p.delivery_status === "delivered").length}
                    /{packages.length} terkirim • {stops.length} stop
                  </p>
                </div>
                <select
                  aria-label="Status manifest"
                  value={selectedManifest.status}
                  onChange={async (e) => {
                    const nextStatus = e.target.value as Manifest["status"];
                    const updated = await apiRequest<Manifest>(
                      `/manifests/${selectedManifest.id}`,
                      {
                        method: "PUT",
                        body: JSON.stringify({ status: nextStatus }),
                      }
                    );
                    setSelectedManifest(updated);
                    setManifests((prev) =>
                      prev.map((m) => (m.id === updated.id ? updated : m))
                    );
                  }}
                  className="rounded-lg border border-slate-300 bg-slate-50 px-2 py-1 font-semibold text-slate-800"
                >
                  <option value="draft">draft</option>
                  <option value="ready">ready</option>
                  <option value="active">active</option>
                  <option value="completed">completed</option>
                </select>
              </section>
            )}

            {tab === "manifests" && (
              <DepotManifestPanel
                depots={depots}
                manifests={manifests}
                selectedManifestId={selectedManifest?.id ?? null}
                onSelectManifest={(m) => {
                  setSelectedManifest(m);
                  setTab("packages");
                }}
                onRefresh={loadWorkspace}
              />
            )}

            {tab === "packages" && selectedManifest && (
              <PackagesPanel
                manifestId={selectedManifest.id}
                packages={packages}
                onChanged={() => loadManifestDetails(selectedManifest)}
              />
            )}

            {tab === "route" && selectedManifest && (
              <RoutePlannerPanel
                manifestId={selectedManifest.id}
                packages={packages}
                stops={stops}
                route={route}
                onUpdateStatus={handleUpdatePackageStatus}
                onRefresh={() => loadManifestDetails(selectedManifest)}
              />
            )}

            {tab !== "manifests" && !selectedManifest && (
              <p className="rounded-2xl bg-white p-4 text-center text-xs text-slate-500 shadow-sm ring-1 ring-slate-200">
                Pilih atau buat manifest terlebih dahulu.
              </p>
            )}
          </>
        )}
      </main>
    </div>
  );
}

export default App;
