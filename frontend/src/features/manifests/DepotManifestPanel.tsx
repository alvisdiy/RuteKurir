import { useState, type FormEvent } from "react";
import { apiRequest, type Depot, type Manifest } from "../../lib/api";

interface DepotManifestPanelProps {
  depots: Depot[];
  manifests: Manifest[];
  selectedManifestId: string | null;
  onSelectManifest: (manifest: Manifest) => void;
  onRefresh: () => Promise<void>;
}

export function DepotManifestPanel({
  depots,
  manifests,
  selectedManifestId,
  onSelectManifest,
  onRefresh,
}: DepotManifestPanelProps) {
  const [depotName, setDepotName] = useState("");
  const [depotAddress, setDepotAddress] = useState("");
  const [depotLat, setDepotLat] = useState("");
  const [depotLng, setDepotLng] = useState("");
  const [manifestDate, setManifestDate] = useState(
    new Date().toISOString().slice(0, 10)
  );
  const [manifestDepotId, setManifestDepotId] = useState<string>("");
  const [returnToDepot, setReturnToDepot] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreateDepot = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body: Record<string, unknown> = {
        name: depotName,
        address: depotAddress,
      };
      if (depotLat.trim() && depotLng.trim()) {
        body.latitude = Number(depotLat);
        body.longitude = Number(depotLng);
      }
      await apiRequest<Depot>("/depots", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setDepotName("");
      setDepotAddress("");
      setDepotLat("");
      setDepotLng("");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan depot");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateManifest = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await apiRequest<Manifest>("/manifests", {
        method: "POST",
        body: JSON.stringify({
          depot_id: manifestDepotId || depots[0]?.id || null,
          manifest_date: manifestDate,
          return_to_depot: returnToDepot,
        }),
      });
      await onRefresh();
      onSelectManifest(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal membuat manifest");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteDepot = async (depotId: string) => {
    setError(null);
    try {
      await apiRequest<void>(`/depots/${depotId}`, { method: "DELETE" });
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menghapus depot");
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {error && (
        <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">
          {error}
        </p>
      )}

      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-base font-bold text-slate-900">Manifest Harian</h2>

        <form onSubmit={handleCreateManifest} className="mt-3 flex flex-col gap-2.5">
          <div className="grid grid-cols-2 gap-2">
            <input
              type="date"
              required
              value={manifestDate}
              onChange={(e) => setManifestDate(e.target.value)}
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={manifestDepotId || depots[0]?.id || ""}
              onChange={(e) => setManifestDepotId(e.target.value)}
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Tanpa Depot</option>
              {depots.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={returnToDepot}
              onChange={(e) => setReturnToDepot(e.target.checked)}
            />
            Kembali ke depot setelah selesai
          </label>
          <button
            type="submit"
            disabled={busy}
            className="rounded-xl bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
          >
            + Buat Manifest
          </button>
        </form>

        <div className="mt-4 flex flex-col gap-2">
          {manifests.length === 0 ? (
            <p className="text-xs text-slate-500">Belum ada manifest.</p>
          ) : (
            manifests.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => onSelectManifest(m)}
                className={`flex items-center justify-between rounded-xl border p-3 text-left text-sm ${
                  selectedManifestId === m.id
                    ? "border-emerald-600 bg-emerald-50"
                    : "border-slate-200 bg-slate-50"
                }`}
              >
                <div>
                  <p className="font-semibold text-slate-900">
                    {m.manifest_date}
                  </p>
                  <p className="text-xs text-slate-600">
                    {m.return_to_depot ? "PP ke Depot" : "Rute Terbuka"}
                  </p>
                </div>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700 ring-1 ring-slate-200">
                  {m.status}
                </span>
              </button>
            ))
          )}
        </div>
      </section>

      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-base font-bold text-slate-900">Pengaturan Depot</h2>
        <form onSubmit={handleCreateDepot} className="mt-3 flex flex-col gap-2">
          <input
            type="text"
            required
            value={depotName}
            onChange={(e) => setDepotName(e.target.value)}
            placeholder="Nama Depot (misal: Hub Jakarta Pusat)"
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            value={depotAddress}
            onChange={(e) => setDepotAddress(e.target.value)}
            placeholder="Alamat lengkap depot"
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="number"
              step="any"
              value={depotLat}
              onChange={(e) => setDepotLat(e.target.value)}
              placeholder="Latitude (-6.2088)"
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="number"
              step="any"
              value={depotLng}
              onChange={(e) => setDepotLng(e.target.value)}
              placeholder="Longitude (106.8456)"
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
          >
            Simpan Depot
          </button>
        </form>

        {depots.length > 0 && (
          <ul className="mt-3 flex flex-col gap-1.5 text-xs text-slate-700">
            {depots.map((d) => (
              <li
                key={d.id}
                className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2"
              >
                <span>
                  <strong>{d.name}</strong> — {d.address}
                </span>
                <div className="flex items-center gap-2">
                  {d.latitude !== null && (
                    <span className="text-emerald-700">GPS OK</span>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleDeleteDepot(d.id)}
                    className="font-medium text-rose-700"
                  >
                    Hapus
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
