export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api";

const TOKEN_KEY = "rutekurir_token";

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(options.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail)) {
        message = data.detail.map((d: { msg?: string }) => d.msg).join(", ");
      }
    } catch {
      // ignore JSON parse failure
    }
    throw new ApiError(response.status, message);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Depot {
  id: string;
  user_id: string;
  name: string;
  address: string;
  latitude: number | null;
  longitude: number | null;
  created_at: string;
}

export interface Manifest {
  id: string;
  user_id: string;
  depot_id: string | null;
  manifest_date: string;
  status: "draft" | "ready" | "active" | "completed";
  return_to_depot: boolean;
  created_at: string;
  updated_at: string;
}

export interface PackageItem {
  id: string;
  manifest_id: string;
  delivery_stop_id: string | null;
  recipient_name: string;
  tracking_number: string | null;
  address_text: string;
  normalized_address: string | null;
  latitude: number | null;
  longitude: number | null;
  delivery_status: "pending" | "delivered" | "failed";
  failure_note: string | null;
  source: "manual" | "bulk" | "csv" | "ocr";
}

export interface DeliveryStop {
  id: string;
  manifest_id: string;
  address_key: string;
  address_text: string;
  latitude: number | null;
  longitude: number | null;
  stop_status: "pending" | "in_progress" | "completed" | "failed";
  package_count: number;
}

export interface GeocodingCandidate {
  formatted_address: string;
  latitude: number;
  longitude: number;
  place_id?: string | null;
  location_type?: string | null;
}

export interface PackageValidationItem {
  package_id: string;
  status:
    | "valid"
    | "ambiguous"
    | "not_found"
    | "timeout"
    | "quota_exceeded"
    | "provider_error";
  provider: string;
  normalized_address: string | null;
  latitude: number | null;
  longitude: number | null;
  candidates: GeocodingCandidate[];
  error_message: string | null;
}

export interface ValidateAddressesResponse {
  manifest_id: string;
  results: PackageValidationItem[];
  stops: DeliveryStop[];
}

export interface RouteStop {
  id: string;
  delivery_stop_id: string | null;
  sequence_number: number;
  estimated_duration_seconds: number | null;
  is_depot: boolean;
  address_text: string | null;
  latitude: number | null;
  longitude: number | null;
  stop_status: string | null;
}

export interface RouteVersion {
  id: string;
  manifest_id: string;
  version_number: number;
  status: "current" | "superseded";
  departure_at: string;
  total_duration_seconds: number | null;
  provider: string | null;
  traffic_aware: boolean;
  stops: RouteStop[];
}

export interface ManifestSummary {
  manifest_id: string;
  manifest_status: string;
  total_packages: number;
  pending_packages: number;
  delivered_packages: number;
  failed_packages: number;
  total_stops: number;
  completed_stops: number;
  active_route_version: number | null;
  total_duration_seconds: number | null;
}

export interface OcrJob {
  id: string;
  manifest_id: string;
  status: "queued" | "processing" | "completed" | "failed";
  extracted_payload: {
    provider?: string;
    raw_text?: string;
    recipient_name?: string | null;
    tracking_number?: string | null;
    address_text?: string | null;
  } | null;
  error_message: string | null;
}
