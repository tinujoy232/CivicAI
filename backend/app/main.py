from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.complaints import router as complaints_router
from app.api.photos import router as photos_router
from app.api.rag import router as rag_router

app = FastAPI(title="CivicAI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(complaints_router)
app.include_router(photos_router)
app.include_router(rag_router)

@app.get("/")
def home():
    return {"project": "CivicAI", "status": "running"}

@app.get("/health")
def health():
    return {"status": "healthy"}
