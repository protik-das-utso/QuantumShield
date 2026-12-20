from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    admin,
    algorithms,
    artifacts,
    assessment_reports,
    assessments,
    attacks,
    auth,
    benchmark,
    ca,
    classical,
    dashboard,
    experiments,
    ml_routes,
    pqc,
    reports,
    signatures,
    system,
)
from app.config import CORS_ORIGINS
from app.database import Base, engine

# Create database tables if not yet migrated
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="QuantumShield — Intelligent PKI Security Assessment & PQC Migration API",
    description="Evidence-Based Classical & Post-Quantum Cryptography Evaluation & Migration Platform",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# QuantumShield Core Assessment & Migration Routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(artifacts.router)
app.include_router(assessments.router)
app.include_router(algorithms.router)
app.include_router(ml_routes.router)
app.include_router(assessment_reports.router)
app.include_router(admin.router)

# Cryptographic Lab & Benchmark Routers
app.include_router(system.router)
app.include_router(classical.router)
app.include_router(ca.router)
app.include_router(pqc.router)
app.include_router(signatures.router)
app.include_router(attacks.router)
app.include_router(benchmark.router)
app.include_router(experiments.router)
app.include_router(reports.router)


@app.get("/")
def root():
    return {
        "platform": "QuantumShield — Intelligent PKI Security Assessment and Post-Quantum Migration Recommendation Platform",
        "status": "ONLINE",
        "version": "2.0.0",
        "documentation": "/docs",
        "algorithms": ["RSA-2048", "ECDSA-P256", "Ed25519", "X25519", "ML-KEM-512/768/1024", "ML-DSA-44/65/87"],
    }
