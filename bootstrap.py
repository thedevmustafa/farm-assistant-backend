import os
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.routing import APIRoute

# ── 1. Import spaces conditionally ──
try:
    import spaces  # type: ignore
    _has_spaces = True
except ImportError:
    spaces = None  # type: ignore
    _has_spaces = False

if _has_spaces and spaces is not None:
    @spaces.GPU
    def dummy_gpu_fn(x):
        return x
else:
    def dummy_gpu_fn(x):
        return x

# ── 2. Create Gradio interface ──
import gradio as gr
with gr.Blocks() as demo:
    gr.Markdown("# Farming Assistant API Gateway")
    gr.Interface(fn=dummy_gpu_fn, inputs="text", outputs="text")

# ── 3. Configure the underlying FastAPI app ──
app = demo.app

# ── 4. Lifecycle event for cache warmup ──
from app.features.plant_advice.service import load_crops_into_memory as load_advice_cache
from app.features.plant_planner.service import load_crops_into_memory as load_planner_cache
from app.features.plant_pathology.service import (
    load_disease_profiles_into_memory,
)

@app.on_event("startup")
async def startup_event():
    print("⏳ Priming API Gateway caches...")
    try:
        load_advice_cache()
    except Exception as e:
        print(f"PlantAdvice cache priming failed: {e}")
    try:
        load_planner_cache()
    except Exception as e:
        print(f"PlantPlanner cache priming failed: {e}")
    try:
        load_disease_profiles_into_memory()
    except Exception as e:
        print(f"PlantPathology cache priming failed: {e}")
    print("✅ Gateway caches fully initialized. Ready for requests.")

# ── 5. Add custom middlewares ──
from app.core.middleware import LoggingMiddleware, SecurityHeadersMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(LoggingMiddleware)

# ── 6. Add exception handlers ──
from app.core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    general_exception_handler,
)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# ── 7. Mount static and templates ──
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "app", "static")), name="custom_static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "app", "templates"))

# ── 8. Include consolidated routers ──
from app.api.router import api_router
app.include_router(api_router)

# ── 9. Inject custom root route at index 0 to override Gradio's "/" ──
async def custom_landing_page(request: Request):
    host_header = request.headers.get("host", "localhost:7860")
    return templates.TemplateResponse(
        name="index.html",
        context={
            "request": request,
            "title": "Farm Assistant",
            "version": "2.0.0",
            "license": "MIT",
            "host": host_header,
        },
    )

route = APIRoute("/", custom_landing_page, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
app.routes.insert(0, route)

# ── 10. Health check endpoint ──
@app.get("/health", tags=["System"], summary="Gateway Health Check")
def health_check():
    return {
        "status": "healthy",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    demo.launch(server_name="0.0.0.0", server_port=port)
