import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from sqlalchemy import text
from common.runtime import db
from app.auth import router
from app.routes import router as workflows
from app import sagas

@asynccontextmanager
async def lifespan(app):
    sagas.stop.clear()
    thread = threading.Thread(target=sagas.worker, daemon=True)
    thread.start()
    yield
    sagas.stop.set()
    thread.join(timeout=3)


app = FastAPI(title='Rental Service', lifespan=lifespan, root_path='/api/rental')
app.include_router(router)
app.include_router(workflows)
from app.customers import router as customer_router
app.include_router(customer_router)


@app.get('/health')
def health(session=Depends(db)):
    session.execute(text('SELECT 1'))
    return {'status': 'ok', 'service': 'rental'}
