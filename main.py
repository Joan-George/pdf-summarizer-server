import logging
from fastapi import FastAPI, APIRouter, Depends
from fastapi.responses import JSONResponse
from routes.chat import chat_router
from routes.user import user_router
from routes.pdf import pdf_router
from routes.auth import auth_router, get_current_user
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
logger = logging.getLogger("uvicorn.error")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root_status():
    return JSONResponse(
        content={"status": "ok", "message": "PDF QA API server is live"}
    )


# API v1 router - protected endpoints require JWT authentication
api_v1_router = APIRouter(prefix="/api/v1")

# Protected routes - require JWT authentication
api_v1_router.include_router(pdf_router, dependencies=[Depends(get_current_user)])
api_v1_router.include_router(user_router, dependencies=[Depends(get_current_user)])
api_v1_router.include_router(chat_router, dependencies=[Depends(get_current_user)])

# Public routes - no authentication required
api_v1_router.include_router(auth_router)

app.include_router(api_v1_router)
