"""Admin: system / services health + Docker logs viewer."""
import asyncio
import os
import shutil
from urllib.parse import urlparse, urlunparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from app.core.config import settings
from app.core.deps import AdminUser

router = APIRouter()

LOGGABLE_SERVICES = {
    "backend": "np-backend",
    "frontend": "np-frontend",
    "ml-worker": "np-ml-worker",
    "postgres": "np-postgres",
    "kafka": "np-kafka",
    "debezium": "np-debezium",
    "zookeeper": "np-zookeeper",
    "kafka-ui": "np-kafka-ui",
    "pgadmin": "np-pgadmin",
}


class ServiceStatus(BaseModel):
    name: str
    container: str
    healthy: bool
    detail: str
    url: str | None = None


@router.get("/system/services", response_model=list[ServiceStatus])
async def services_health(_: AdminUser):
    """Probe each service and return aggregate status.

    Core services are probed locally through Docker/network endpoints.
    Docker-only services (Kafka, Zookeeper, Debezium, etc.) are reported as
    N/A when Docker is not available.
    """
    results: list[ServiceStatus] = []

    async def probe_url(
        name: str,
        container: str,
        url: str,
        timeout: float = 5.0,
        display_url: str | None = None,
    ) -> ServiceStatus:
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.get(url)
                return ServiceStatus(
                    name=name, container=container,
                    healthy=200 <= r.status_code < 400,
                    detail=f"HTTP {r.status_code}",
                    url=display_url or url,
                )
        except Exception as e:
            return ServiceStatus(
                name=name, container=container, healthy=False,
                detail=str(e)[:120], url=display_url or url,
            )

    # Postgres — direct DB query (works in both Docker and cloud)
    try:
        from sqlalchemy import text
        from app.core.database import engine
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        results.append(ServiceStatus(name="Postgres", container="np-postgres", healthy=True, detail="reachable"))
    except Exception as e:
        results.append(ServiceStatus(name="Postgres", container="np-postgres", healthy=False, detail=str(e)[:80]))

    # Backend — this endpoint is served by the backend, so reaching this code
    # already proves the API process is live.
    results.append(ServiceStatus(
        name="Backend",
        container="np-backend",
        healthy=True,
        detail="serving API",
        url="/health",
    ))

    # ML Worker — probe URL from local Docker config.
    results.append(await probe_url(
        "ML Worker", "np-ml-worker",
        f"{settings.ML_WORKER_URL.rstrip('/')}/health",
        timeout=10.0,
    ))

    # Kafka — Docker-only, TCP probe; show N/A if unreachable in cloud
    try:
        prod_task = asyncio.ensure_future(_kafka_probe(settings.KAFKA_BOOTSTRAP_SERVERS))
        await asyncio.wait_for(prod_task, timeout=3.0)
        results.append(ServiceStatus(name="Kafka", container="np-kafka", healthy=True, detail="reachable"))
    except Exception as e:
        detail = str(e)[:80]
        is_dns = "Name or service not known" in detail or "nodename nor servname" in detail
        results.append(ServiceStatus(
            name="Kafka", container="np-kafka", healthy=False,
            detail="Docker-only (not available in cloud)" if is_dns else detail,
        ))

    # Zookeeper — Docker-only TCP probe
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(settings.ZOOKEEPER_HOST, settings.ZOOKEEPER_PORT),
            timeout=3.0,
        )
        writer.close()
        await writer.wait_closed()
        results.append(ServiceStatus(name="Zookeeper", container="np-zookeeper", healthy=True, detail="reachable"))
    except Exception as e:
        detail = str(e)[:80]
        is_dns = "Name or service not known" in detail or "nodename nor servname" in detail
        results.append(ServiceStatus(
            name="Zookeeper", container="np-zookeeper", healthy=False,
            detail="Docker-only (not available in cloud)" if is_dns else detail,
        ))

    # Docker-only services — probe but label clearly if DNS fails
    frontend_url = settings.FRONTEND_URL.rstrip("/")
    frontend_probe_url = _host_probe_url(frontend_url)
    docker_services = [
        ("Debezium",  "np-debezium",  f"{settings.DEBEZIUM_URL.rstrip('/')}/"),
        ("Kafka UI",  "np-kafka-ui",  f"{settings.KAFKA_UI_URL.rstrip('/')}/actuator/health"),
        ("pgAdmin",   "np-pgadmin",   f"{settings.PGADMIN_URL.rstrip('/')}/misc/ping"),
    ]
    for name, container, url in docker_services:
        s = await probe_url(name, container, url, timeout=3.0)
        if not s.healthy and s.detail and ("Name or service not known" in s.detail or "nodename nor servname" in s.detail):
            s.detail = "Docker-only (not available in cloud)"
        results.append(s)

    results.append(await probe_url(
        "Frontend",
        "local-next-dev",
        f"{frontend_probe_url}/",
        timeout=3.0,
        display_url=f"{frontend_url}/",
    ))

    return results


async def _kafka_probe(bootstrap_servers: str) -> None:
    from aiokafka import AIOKafkaProducer
    prod = AIOKafkaProducer(bootstrap_servers=bootstrap_servers)
    await prod.start()
    await prod.stop()


def _host_probe_url(url: str) -> str:
    """Convert browser localhost URL to a host URL reachable from Docker."""
    parsed = urlparse(url)
    if parsed.hostname not in {"localhost", "127.0.0.1"}:
        return url
    netloc = "host.docker.internal"
    if parsed.port:
        netloc = f"{netloc}:{parsed.port}"
    return urlunparse(parsed._replace(netloc=netloc))


@router.get("/system/logs/{service}")
async def tail_service_logs(
    service: str,
    _: AdminUser,
    lines: int = Query(50, ge=1, le=500),
):
    """Tail recent logs of a Docker service.

    Note: requires Docker socket access. If not mounted, returns 503 with a
    helpful message rather than crashing.
    """
    container = LOGGABLE_SERVICES.get(service)
    if not container:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown service: {service}")

    socket_path = "/var/run/docker.sock"
    if not os.path.exists(socket_path):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Docker socket chưa được mount vào backend container. "
            "Để bật, thêm volume `/var/run/docker.sock:/var/run/docker.sock` vào backend trong docker-compose.yml.",
        )
    if shutil.which("docker") is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Docker CLI không có trong backend image. Rebuild backend image sau khi cập nhật Dockerfile.",
        )

    try:
        proc = await asyncio.create_subprocess_exec(
            "docker", "logs", "--tail", str(lines), container,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=10.0)
        log = out.decode("utf-8", errors="replace")
        if proc.returncode != 0:
            status_code = status.HTTP_404_NOT_FOUND if "No such container" in log else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code, log.strip() or f"Docker logs failed for {container}")
        return {
            "service": service, "container": container, "lines": lines,
            "log": log,
            "logs": log,
        }
    except FileNotFoundError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Docker CLI không có trong backend image. Chỉ probe được /system/services.",
        )
    except Exception as e:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, str(e))
