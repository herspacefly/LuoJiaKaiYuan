import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from .api import router
from .config import ROOT, settings
from .jobs import worker
from .coursework import router as coursework_router
from .open_platform import router as open_router


@asynccontextmanager
async def lifespan(app):
    stop = asyncio.Event()
    task = asyncio.create_task(worker(stop))
    yield
    stop.set()
    try:
        await asyncio.wait_for(task, timeout=5)
    except asyncio.TimeoutError:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.include_router(router)
app.include_router(coursework_router)
app.include_router(open_router)


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    from fastapi import HTTPException
    dist = ROOT / "frontend" / "dist"
    resolved = (dist / path).resolve()
    if resolved.is_relative_to(dist.resolve()) and resolved.is_file():
        return FileResponse(resolved)
    if path.startswith(("api/", "assets/")):
        raise HTTPException(404, "路径不存在")
    if (dist / "index.html").is_file():
        return FileResponse(dist / "index.html")
    return {"message": "前端尚未构建。运行 npm run build 或通过 5173 开发端口访问。"}
