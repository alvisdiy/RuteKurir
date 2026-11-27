import type { DeliveryStop, Manifest, PackageItem, RouteVersion } from "./api";

const DB_NAME = "rutekurir_offline";
const DB_VERSION = 1;
const STORE_SNAPSHOTS = "manifest_snapshots";
const STORE_QUEUE = "pending_status_queue";

export interface ManifestSnapshot {
  manifestId: string;
  manifest: Manifest;
  packages: PackageItem[];
  stops: DeliveryStop[];
  route: RouteVersion | null;
  savedAt: string;
}

export interface PendingStatusUpdate {
  id?: number;
  packageId: string;
  delivery_status: "delivered" | "failed";
  failure_note: string | null;
  queuedAt: string;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_SNAPSHOTS)) {
        db.createObjectStore(STORE_SNAPSHOTS, { keyPath: "manifestId" });
      }
      if (!db.objectStoreNames.contains(STORE_QUEUE)) {
        db.createObjectStore(STORE_QUEUE, {
          keyPath: "id",
          autoIncrement: true,
        });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function saveManifestSnapshot(
  snapshot: ManifestSnapshot
): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_SNAPSHOTS, "readwrite");
    tx.objectStore(STORE_SNAPSHOTS).put(snapshot);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function loadManifestSnapshot(
  manifestId: string
): Promise<ManifestSnapshot | null> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_SNAPSHOTS, "readonly");
    const req = tx.objectStore(STORE_SNAPSHOTS).get(manifestId);
    req.onsuccess = () => resolve((req.result as ManifestSnapshot) ?? null);
    req.onerror = () => reject(req.error);
  });
}

export async function enqueueStatusUpdate(
  item: Omit<PendingStatusUpdate, "id" | "queuedAt">
): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_QUEUE, "readwrite");
    tx.objectStore(STORE_QUEUE).add({
      ...item,
      queuedAt: new Date().toISOString(),
    });
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function listPendingStatusUpdates(): Promise<
  PendingStatusUpdate[]
> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_QUEUE, "readonly");
    const req = tx.objectStore(STORE_QUEUE).getAll();
    req.onsuccess = () => resolve((req.result as PendingStatusUpdate[]) ?? []);
    req.onerror = () => reject(req.error);
  });
}

export async function removePendingStatusUpdate(id: number): Promise<void> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_QUEUE, "readwrite");
    tx.objectStore(STORE_QUEUE).delete(id);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
