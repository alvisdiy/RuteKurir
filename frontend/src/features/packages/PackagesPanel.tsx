import { useState, type ChangeEvent, type FormEvent } from "react";
import { apiRequest, type OcrJob, type PackageItem } from "../../lib/api";

interface PackagesPanelProps {
  manifestId: string;
  packages: PackageItem[];
  onChanged: () => Promise<void>;
}

type InputTab = "manual" | "bulk" | "csv" | "ocr";

export function PackagesPanel({
  manifestId,
  packages,
  onChanged,
}: PackagesPanelProps) {
  const [tab, setTab] = useState<InputTab>("manual");
  const [recipient, setRecipient] = useState("");
  const [tracking, setTracking] = useState("");
  const [address, setAddress] = useState("");
  const [bulkText, setBulkText] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRecipient, setEditRecipient] = useState("");
  const [editTracking, setEditTracking] = useState("");
  const [editAddress, setEditAddress] = useState("");
  const [ocrReview, setOcrReview] = useState<{
    recipient_name: string;
    tracking_number: string;
    address_text: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleManualAdd = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await apiRequest<PackageItem>(`/manifests/${manifestId}/packages`, {
        method: "POST",
        body: JSON.stringify({
          recipient_name: recipient,
          tracking_number: tracking || null,
          address_text: address,
          source: "manual",
        }),
      });
      setRecipient("");
      setTracking("");
      setAddress("");
      setSuccessMsg("Paket ditambahkan.");
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menambah paket");
    } finally {
      setBusy(false);
    }
  };

  const handleBulkAdd = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const items = bulkText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const [rec, addr, trk] = line.split("|").map((p) => p.trim());
          return {
            recipient_name: rec || "",
            address_text: addr || "",
            tracking_number: trk || null,
            source: "bulk" as const,
          };
        });
      await apiRequest<PackageItem[]>(`/manifests/${manifestId}/packages/bulk`, {
        method: "POST",
        body: JSON.stringify({ items }),
      });
      setBulkText("");
      setSuccessMsg(`${items.length} paket ditambahkan.`);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal bulk import");
    } finally {
      setBusy(false);
    }
  };

  const handleCsvUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const created = await apiRequest<PackageItem[]>(
        `/manifests/${manifestId}/packages/import`,
        { method: "POST", body: form }
      );
      setSuccessMsg(`${created.length} paket diimpor dari CSV.`);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal mengimpor CSV");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const handleOcrUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const job = await apiRequest<OcrJob>(`/manifests/${manifestId}/ocr`, {
        method: "POST",
        body: form,
      });
      if (job.status === "failed") {
        throw new Error(job.error_message || "OCR gagal memproses foto");
      }
      setOcrReview({
        recipient_name: job.extracted_payload?.recipient_name || "",
        tracking_number: job.extracted_payload?.tracking_number || "",
        address_text: job.extracted_payload?.address_text || "",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "OCR gagal");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const handleConfirmOcr = async (e: FormEvent) => {
    e.preventDefault();
    if (!ocrReview) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest<PackageItem>(`/manifests/${manifestId}/packages`, {
        method: "POST",
        body: JSON.stringify({
          recipient_name: ocrReview.recipient_name,
          tracking_number: ocrReview.tracking_number || null,
          address_text: ocrReview.address_text,
          source: "ocr",
        }),
      });
      setOcrReview(null);
      setSuccessMsg("Hasil OCR disimpan sebagai paket.");
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan hasil OCR");
    } finally {
      setBusy(false);
    }
  };

  const startEdit = (pkg: PackageItem) => {
    setEditingId(pkg.id);
    setEditRecipient(pkg.recipient_name);
    setEditTracking(pkg.tracking_number || "");
    setEditAddress(pkg.address_text);
    setError(null);
  };

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingId) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest<PackageItem>(`/packages/${editingId}`, {
        method: "PUT",
        body: JSON.stringify({
          recipient_name: editRecipient,
          tracking_number: editTracking || null,
          address_text: editAddress,
        }),
      });
      setEditingId(null);
      setSuccessMsg("Paket diperbarui.");
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memperbarui paket");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (packageId: string) => {
    setError(null);
    try {
      await apiRequest<void>(`/packages/${packageId}`, { method: "DELETE" });
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menghapus paket");
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <div className="grid grid-cols-4 gap-1 rounded-xl bg-slate-100 p-1 text-xs font-semibold">
          {(["manual", "bulk", "csv", "ocr"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => {
                setTab(t);
                setError(null);
                setSuccessMsg(null);
              }}
              className={`rounded-lg py-2 uppercase ${
                tab === t ? "bg-white text-emerald-700 shadow-xs" : "text-slate-600"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {error && (
          <p className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">
            {error}
          </p>
        )}
        {successMsg && (
          <p className="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-800 ring-1 ring-emerald-200">
            {successMsg}
          </p>
        )}

        {tab === "manual" && (
          <form onSubmit={handleManualAdd} className="mt-3 flex flex-col gap-2.5">
            <input
              type="text"
              required
              value={recipient}
              onChange={(e) => setRecipient(e.target.value)}
              placeholder="Nama penerima"
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              value={tracking}
              onChange={(e) => setTracking(e.target.value)}
              placeholder="Nomor resi (opsional)"
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <textarea
              required
              rows={2}
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="Alamat tujuan lengkap"
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={busy}
              className="rounded-xl bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {busy ? "Menyimpan..." : "+ Tambah Paket"}
            </button>
          </form>
        )}

        {tab === "bulk" && (
          <form onSubmit={handleBulkAdd} className="mt-3 flex flex-col gap-2.5">
            <p className="text-xs text-slate-600">
              Format per baris: <code>Penerima | Alamat | No Resi (opsional)</code>
            </p>
            <textarea
              required
              rows={4}
              value={bulkText}
              onChange={(e) => setBulkText(e.target.value)}
              placeholder="Budi | Jl. Sudirman No 1, Jakarta | RESI-001"
              className="rounded-xl border border-slate-300 px-3 py-2 text-xs"
            />
            <button
              type="submit"
              disabled={busy}
              className="rounded-xl bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {busy ? "Memproses..." : "Tambah Massal"}
            </button>
          </form>
        )}

        {tab === "csv" && (
          <div className="mt-3 flex flex-col gap-2">
            <p className="text-xs text-slate-600">
              Header CSV: <code>recipient_name,address_text,tracking_number</code>
            </p>
            <input
              type="file"
              accept=".csv,text/csv"
              disabled={busy}
              onChange={handleCsvUpload}
              className="text-xs"
            />
          </div>
        )}

        {tab === "ocr" && (
          <div className="mt-3 flex flex-col gap-3">
            <p className="text-xs text-slate-600">
              Unggah foto resi (JPG/PNG/WebP), lalu periksa hasil sebelum disimpan.
            </p>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              disabled={busy}
              onChange={handleOcrUpload}
              className="text-xs"
            />
            {ocrReview && (
              <form
                onSubmit={handleConfirmOcr}
                className="flex flex-col gap-2 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200"
              >
                <p className="text-xs font-semibold text-slate-800">
                  Koreksi Hasil OCR sebelum Simpan
                </p>
                <input
                  type="text"
                  required
                  value={ocrReview.recipient_name}
                  onChange={(e) =>
                    setOcrReview({ ...ocrReview, recipient_name: e.target.value })
                  }
                  placeholder="Nama penerima"
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
                />
                <input
                  type="text"
                  value={ocrReview.tracking_number}
                  onChange={(e) =>
                    setOcrReview({ ...ocrReview, tracking_number: e.target.value })
                  }
                  placeholder="Nomor resi"
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
                />
                <textarea
                  required
                  rows={2}
                  value={ocrReview.address_text}
                  onChange={(e) =>
                    setOcrReview({ ...ocrReview, address_text: e.target.value })
                  }
                  placeholder="Alamat tujuan"
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-lg bg-emerald-700 px-3 py-2 text-xs font-semibold text-white"
                >
                  Konfirmasi &amp; Simpan Paket
                </button>
              </form>
            )}
          </div>
        )}
      </section>

      <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <h3 className="text-sm font-bold text-slate-900">
          Daftar Paket ({packages.length})
        </h3>
        {packages.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500">
            Belum ada paket di manifest ini.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {packages.map((pkg) => (
              <li
                key={pkg.id}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm"
              >
                {editingId === pkg.id ? (
                  <form onSubmit={handleSaveEdit} className="flex flex-col gap-2">
                    <input
                      type="text"
                      required
                      value={editRecipient}
                      onChange={(e) => setEditRecipient(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                    <input
                      type="text"
                      value={editTracking}
                      onChange={(e) => setEditTracking(e.target.value)}
                      placeholder="Nomor resi"
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                    <textarea
                      required
                      rows={2}
                      value={editAddress}
                      onChange={(e) => setEditAddress(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                    <div className="flex gap-2">
                      <button
                        type="submit"
                        disabled={busy}
                        className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
                      >
                        Simpan
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="rounded-lg bg-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700"
                      >
                        Batal
                      </button>
                    </div>
                  </form>
                ) : (
                  <>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-slate-900">
                          {pkg.recipient_name}
                        </p>
                        {pkg.tracking_number && (
                          <p className="text-xs text-slate-500">
                            Resi: {pkg.tracking_number}
                          </p>
                        )}
                        <p className="mt-1 text-xs text-slate-700">
                          {pkg.normalized_address || pkg.address_text}
                        </p>
                      </div>
                      <div className="flex flex-col items-end gap-1">
                        <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-700 ring-1 ring-slate-200">
                          {pkg.delivery_status}
                        </span>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => startEdit(pkg)}
                            className="text-[11px] font-medium text-slate-700"
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleDelete(pkg.id)}
                            className="text-[11px] font-medium text-rose-700"
                          >
                            Hapus
                          </button>
                        </div>
                      </div>
                    </div>
                    <p className="mt-1.5 text-[11px] text-slate-500">
                      {pkg.latitude !== null ? "Koordinat valid" : "Belum divalidasi"}
                    </p>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
