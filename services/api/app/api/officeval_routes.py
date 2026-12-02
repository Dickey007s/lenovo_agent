"""HTTP routes for OmegaUse-OfficeVal live execution & showcase inside Demo 2."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from services.api.app.application.officeval_live_runtime import (
    CURATED_LIVE_MAP,
    DATA_ROOT,
    LiveRunStartRequest,
    get_officeval_live_runtime,
    list_live_tasks,
)
from services.api.app.application.officeval_showcase import (
    build_officeval_showcase,
    resolve_showcase_download,
    resolve_showcase_image,
)

router = APIRouter(prefix="/v1/harness", tags=["officeval"])


# ---------------------------------------------------------------------------
# Live Executable OfficeVal Pipeline (Demo 2 Real Document Execution)
# ---------------------------------------------------------------------------
@router.get("/officeval-live/tasks")
async def get_officeval_live_tasks() -> dict:
    return {"model": "deepseek-v4.1-flash", "tasks": list_live_tasks()}


@router.get("/officeval-live/tasks/{task_id}/input/{filename}")
async def download_live_task_input(task_id: str, filename: str) -> FileResponse:
    if task_id not in CURATED_LIVE_MAP or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=404, detail="未找到可下载的输入文件")
    base = (DATA_ROOT / "task_files" / task_id).resolve()
    target = (base / filename).resolve()
    if not target.is_file() or target.parent != base:
        raise HTTPException(status_code=404, detail="未找到可下载的输入文件")
    return FileResponse(target, filename=target.name)


@router.post("/officeval-live/runs", status_code=status.HTTP_202_ACCEPTED)
async def start_officeval_live_run(request: LiveRunStartRequest) -> dict:
    runtime = get_officeval_live_runtime()
    try:
        run = runtime.start_run(
            request.task_id,
            force_multi_agent=request.force_multi_agent,
            max_worker_calls=request.max_worker_calls,
        )
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"run": run}


@router.get("/officeval-live/runs")
async def list_officeval_live_runs() -> dict:
    return {"runs": get_officeval_live_runtime().list_runs()}


@router.get("/officeval-live/runs/{run_id}")
async def get_officeval_live_run(run_id: str) -> dict:
    run = get_officeval_live_runtime().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="未找到该实时执行记录")
    return {"run": run}


@router.post("/officeval-live/runs/{run_id}/stop")
async def stop_officeval_live_run(run_id: str) -> dict:
    run = get_officeval_live_runtime().stop_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="未找到该实时执行记录")
    return {"run": run}


@router.get("/officeval-live/runs/{run_id}/image/{slot}")
async def get_officeval_live_image(run_id: str, slot: str) -> FileResponse:
    path = get_officeval_live_runtime().resolve_image(run_id, slot)
    if path is None:
        raise HTTPException(status_code=404, detail="未找到该阶段的视觉渲染图")
    return FileResponse(path, media_type="image/png")


@router.get("/officeval-live/runs/{run_id}/download/{scope}/{filename}")
async def download_officeval_live_file(
    run_id: str, scope: str, filename: str
) -> FileResponse:
    path = get_officeval_live_runtime().resolve_download(run_id, scope, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="未找到可下载的文档文件")
    return FileResponse(path, filename=path.name)


# ---------------------------------------------------------------------------
# Pre-computed Full-100 Showcase Routes (kept compatible)
# ---------------------------------------------------------------------------
@router.get("/officeval-showcase")
async def get_officeval_showcase() -> dict:
    return build_officeval_showcase()


@router.get("/officeval-showcase/{task_id}/image/{slot}")
async def get_officeval_showcase_image(task_id: str, slot: str) -> FileResponse:
    path = resolve_showcase_image(task_id, slot)
    if path is None:
        raise HTTPException(status_code=404, detail="未找到该案例的视觉渲染图")
    return FileResponse(path, media_type="image/png")


@router.get("/officeval-showcase/{task_id}/download/{scope}/{filename}")
async def download_officeval_showcase_file(
    task_id: str, scope: str, filename: str
) -> FileResponse:
    path = resolve_showcase_download(task_id, scope, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="未找到可下载的文档文件")
    return FileResponse(path, filename=path.name)
