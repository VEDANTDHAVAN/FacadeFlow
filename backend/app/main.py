from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routers import auth, master, orders

app = FastAPI(title=settings.app_name)
origins = [o.strip() for o in settings.cors_origins.split(',') if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(auth.router, prefix='/api/v1')
app.include_router(master.router, prefix='/api/v1')
app.include_router(orders.router, prefix='/api/v1')


@app.get('/health')
def health():
    return {'status': 'ok'}
