import threading
import anyio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from sqlalchemy import text
from common.runtime import db,settings
from app.auth import router
from app.routes import router as workflows
from app import sagas

@asynccontextmanager
async def lifespan(app):
    app.state.auth_hash_limiter=anyio.CapacityLimiter(settings.auth_max_hash_jobs)
    sagas.stop.clear()
    thread = threading.Thread(target=sagas.worker, daemon=True)
    thread.start()
    yield
    sagas.stop.set()
    thread.join(timeout=3)


app = FastAPI(title='Rental Service', lifespan=lifespan)
from common.observability import RequestMetrics,router as metrics_router
app.add_middleware(RequestMetrics)
app.include_router(metrics_router)
app.include_router(router)
app.include_router(workflows)
from app.customers import router as customer_router
app.include_router(customer_router)


@app.get('/health')
def health(session=Depends(db)):
    session.execute(text('SELECT 1'))
    return {'status': 'ok', 'service': 'rental'}

from app.system_health import router as system_router
app.include_router(system_router)

from app.refund_projection import router as refund_projection_router
app.include_router(refund_projection_router)
