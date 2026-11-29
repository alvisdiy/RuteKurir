from datetime import UTC, datetime
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.manifests import get_owned_manifest
from app.core.database import get_db
from app.core.geo import extract_lat_lng
from app.models.delivery_stop import DeliveryStop
from app.models.depot import Depot
from app.models.package import Package
from app.models.route import RouteStop, RouteVersion
from app.models.user import User
from app.schemas.route import (
    ManifestSummaryRead,
    OptimizeRouteRequest,
    RouteStopRead,
    RouteVersionRead,
)
from app.services.optimizer import solve_tsp_with_ortools
from app.core.config import settings
from app.services.routing import (
    GoogleRoutesMatrixAdapter,
    OrsMatrixAdapter,
    OsrmMatrixAdapter,
    RoutingConfigurationError,
    RoutingMatrixAdapter,
    RoutingProviderError,
    Waypoint,
)

router = APIRouter(tags=["routes"])


def get_routing_adapter() -> RoutingMatrixAdapter:
    provider = settings.routing_provider.strip().lower()
    if provider == "google":
        return GoogleRoutesMatrixAdapter()
    if provider == "ors":
        return OrsMatrixAdapter()
    return OsrmMatrixAdapter()


def _serialize_route_version(
    db: Session, route_version: RouteVersion, depot: Depot | None
) -> RouteVersionRead:
    depot_lat, depot_lng = (
        extract_lat_lng(depot.location) if depot is not None else (None, None)
    )
    stop_items: list[RouteStopRead] = []
    for rs in route_version.route_stops:
        if rs.delivery_stop_id is None:
            stop_items.append(
                RouteStopRead(
                    id=rs.id,
                    delivery_stop_id=None,
                    sequence_number=rs.sequence_number,
                    estimated_duration_seconds=rs.estimated_duration_seconds,
                    is_depot=True,
                    address_text=depot.address if depot else "Depot",
                    latitude=depot_lat,
                    longitude=depot_lng,
                    stop_status=None,
                )
            )
        else:
            dstop = db.get(DeliveryStop, rs.delivery_stop_id)
            lat, lng = extract_lat_lng(dstop.location) if dstop else (None, None)
            stop_items.append(
                RouteStopRead(
                    id=rs.id,
                    delivery_stop_id=rs.delivery_stop_id,
                    sequence_number=rs.sequence_number,
                    estimated_duration_seconds=rs.estimated_duration_seconds,
                    is_depot=False,
                    address_text=dstop.address_text if dstop else None,
                    latitude=lat,
                    longitude=lng,
                    stop_status=dstop.stop_status if dstop else None,
                )
            )

    return RouteVersionRead(
        id=route_version.id,
        manifest_id=route_version.manifest_id,
        version_number=route_version.version_number,
        status=route_version.status,  # type: ignore[arg-type]
        departure_at=route_version.departure_at,
        total_duration_seconds=route_version.total_duration_seconds,
        provider=route_version.provider,
        traffic_aware=route_version.traffic_aware,
        created_at=route_version.created_at,
        stops=stop_items,
    )


@router.post(
    "/api/manifests/{manifest_id}/optimize",
    response_model=RouteVersionRead,
    status_code=status.HTTP_201_CREATED,
)
def optimize_manifest_route(
    manifest_id: uuid.UUID,
    payload: OptimizeRouteRequest = Body(default_factory=OptimizeRouteRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    routing_adapter: RoutingMatrixAdapter = Depends(get_routing_adapter),
) -> RouteVersionRead:
    manifest = get_owned_manifest(db, manifest_id, current_user.id)
    if manifest.depot_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Manifest must have a depot before optimizing",
        )
    depot = db.get(Depot, manifest.depot_id)
    if depot is None or depot.location is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Depot must have valid coordinates before optimizing",
        )
    depot_lat, depot_lng = extract_lat_lng(depot.location)
    if depot_lat is None or depot_lng is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Depot coordinates could not be read",
        )

    all_stops = list(
        db.scalars(
            select(DeliveryStop)
            .where(DeliveryStop.manifest_id == manifest_id)
            .order_by(DeliveryStop.created_at.asc())
        ).all()
    )

    completed_stops = [
        s for s in all_stops if s.stop_status in ("completed", "failed")
    ]
    pending_stops = [
        s
        for s in all_stops
        if s.stop_status in ("pending", "in_progress") and s.location is not None
    ]

    if not pending_stops and not completed_stops:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No validated delivery stops available to optimize",
        )

    departure_at = payload.departure_at or datetime.now(UTC)

    # Preserve completed stops in their previous order if a current route exists
    previous_current = db.scalar(
        select(RouteVersion).where(
            RouteVersion.manifest_id == manifest_id,
            RouteVersion.status == "current",
        )
    )
    completed_order_map: dict[uuid.UUID, int] = {}
    if previous_current is not None:
        for rs in previous_current.route_stops:
            if rs.delivery_stop_id is not None:
                completed_order_map[rs.delivery_stop_id] = rs.sequence_number
    completed_stops.sort(key=lambda s: completed_order_map.get(s.id, 10**9))

    total_duration_seconds = 0
    provider_name: str | None = None
    traffic_aware = False
    ordered_pending_pairs: list[tuple[DeliveryStop, int]] = []
    return_leg_duration: int | None = None

    if pending_stops:
        waypoints = [Waypoint(latitude=depot_lat, longitude=depot_lng)]
        for stop in pending_stops:
            lat, lng = extract_lat_lng(stop.location)
            if lat is None or lng is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Stop {stop.id} is missing valid coordinates",
                )
            waypoints.append(Waypoint(latitude=lat, longitude=lng))

        try:
            matrix_result = routing_adapter.compute_duration_matrix(
                waypoints, departure_at
            )
        except RoutingConfigurationError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
            ) from exc
        except RoutingProviderError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
            ) from exc

        plan = solve_tsp_with_ortools(
            matrix_result.durations_seconds,
            return_to_depot=manifest.return_to_depot,
        )
        provider_name = matrix_result.provider
        traffic_aware = matrix_result.traffic_aware
        total_duration_seconds = plan.total_duration_seconds

        for idx_pos, matrix_node_idx in enumerate(plan.ordered_stop_indices):
            ordered_pending_pairs.append(
                (pending_stops[matrix_node_idx - 1], plan.leg_durations_seconds[idx_pos])
            )
        if plan.returns_to_depot and len(plan.leg_durations_seconds) > len(
            plan.ordered_stop_indices
        ):
            return_leg_duration = plan.leg_durations_seconds[-1]

    max_ver = db.scalar(
        select(func.max(RouteVersion.version_number)).where(
            RouteVersion.manifest_id == manifest_id
        )
    )
    next_version = (max_ver or 0) + 1

    if previous_current is not None:
        previous_current.status = "superseded"

    new_version = RouteVersion(
        manifest_id=manifest_id,
        version_number=next_version,
        status="current",
        departure_at=departure_at,
        total_duration_seconds=total_duration_seconds,
        provider=provider_name,
        traffic_aware=traffic_aware,
    )
    db.add(new_version)
    db.flush()

    seq = 1
    # Sequence 1: Depot start
    db.add(
        RouteStop(
            route_version_id=new_version.id,
            delivery_stop_id=None,
            sequence_number=seq,
            estimated_duration_seconds=0,
        )
    )
    seq += 1

    # Preserved completed/failed stops
    for c_stop in completed_stops:
        db.add(
            RouteStop(
                route_version_id=new_version.id,
                delivery_stop_id=c_stop.id,
                sequence_number=seq,
                estimated_duration_seconds=None,
            )
        )
        seq += 1

    # Newly optimized pending stops
    for p_stop, leg_sec in ordered_pending_pairs:
        db.add(
            RouteStop(
                route_version_id=new_version.id,
                delivery_stop_id=p_stop.id,
                sequence_number=seq,
                estimated_duration_seconds=leg_sec,
            )
        )
        seq += 1

    if manifest.return_to_depot and pending_stops:
        db.add(
            RouteStop(
                route_version_id=new_version.id,
                delivery_stop_id=None,
                sequence_number=seq,
                estimated_duration_seconds=return_leg_duration,
            )
        )

    if manifest.status == "draft":
        manifest.status = "ready"

    db.commit()
    db.refresh(new_version)
    return _serialize_route_version(db, new_version, depot)


@router.get("/api/manifests/{manifest_id}/route", response_model=RouteVersionRead)
def get_manifest_route(
    manifest_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RouteVersionRead:
    manifest = get_owned_manifest(db, manifest_id, current_user.id)
    current_route = db.scalar(
        select(RouteVersion).where(
            RouteVersion.manifest_id == manifest_id,
            RouteVersion.status == "current",
        )
    )
    if current_route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No optimized route found for this manifest",
        )
    depot = db.get(Depot, manifest.depot_id) if manifest.depot_id else None
    return _serialize_route_version(db, current_route, depot)


@router.get(
    "/api/manifests/{manifest_id}/summary", response_model=ManifestSummaryRead
)
def get_manifest_summary(
    manifest_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ManifestSummaryRead:
    manifest = get_owned_manifest(db, manifest_id, current_user.id)
    packages = list(
        db.scalars(select(Package).where(Package.manifest_id == manifest_id)).all()
    )
    stops = list(
        db.scalars(
            select(DeliveryStop).where(DeliveryStop.manifest_id == manifest_id)
        ).all()
    )
    current_route = db.scalar(
        select(RouteVersion).where(
            RouteVersion.manifest_id == manifest_id,
            RouteVersion.status == "current",
        )
    )

    return ManifestSummaryRead(
        manifest_id=manifest.id,
        manifest_status=manifest.status,
        total_packages=len(packages),
        pending_packages=sum(1 for p in packages if p.delivery_status == "pending"),
        delivered_packages=sum(
            1 for p in packages if p.delivery_status == "delivered"
        ),
        failed_packages=sum(1 for p in packages if p.delivery_status == "failed"),
        total_stops=len(stops),
        completed_stops=sum(1 for s in stops if s.stop_status == "completed"),
        active_route_version=current_route.version_number if current_route else None,
        total_duration_seconds=(
            current_route.total_duration_seconds if current_route else None
        ),
    )
