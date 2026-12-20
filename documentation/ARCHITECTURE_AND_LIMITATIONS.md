# QuantumShield — Architecture, ML Model Documentation & Known Limitations

## 1. System Architecture
QuantumShield follows a modular separation of concerns:
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Axios (JWT Bearer interceptor), Recharts, Lucide Icons.
- **API Layer (`backend/app/api/`)**: FastAPI routers (`auth`, `dashboard`, `artifacts`, `assessments`, `algorithms`, `ml_routes`, `assessment_reports`, `admin`, plus live cryptographic lab routers).
- **Cryptographic Engine (`backend/app/crypto_engine/`)**:
  - `parser.py`: X.509 (.pem/.crt/.cer/.der), multi-cert PEM chains, public keys (.pem/.pub), PKCS#10 CSR (.csr). Rejects private keys.
  - `detector.py`: Separates digital signatures, key establishment, and hash functions. Never confuses ML-KEM with signatures.
  - `chain_analyzer.py`: Subject/Issuer chain ordering, signature verification, Trust Anchor matching, explicit CRL/OCSP disclosure.
  - `pqc_adapter.py`: Live `cryptography 50.0.2` adapter for ML-DSA-44/65/87 & ML-KEM-512/768/1024.
- **Assessment & Recommendation Engines (`assessment_engine/`, `recommendation_engine/`)**:
  - `rules.py`: Deterministic, explainable 4-level risk rules (`Critical`, `High`, `Medium`, `Low`) + application-defined score (explicitly non-NIST).
  - `suitability.py`: 9 PKI application profiles + Hybrid Cryptography evaluation.
  - `recommender.py`: Prioritized recommendations (`Immediate`, `High Priority`, `Planned`, `Monitor`) + 6-phase NIST IR 8547 roadmap.
- **Database (`backend/app/models.py` + `backend/alembic/`)**: 20+ tables managed via Alembic, supporting PostgreSQL and SQLite fallback.

## 2. ML Module: Intelligent PQC Migration Priority Predictor
- **Model**: `sklearn.ensemble.RandomForestClassifier` wrapped in a `Pipeline` with `ColumnTransformer` (`OneHotEncoder` + `StandardScaler`) to prevent data leakage.
- **Dataset Origin**: `data/seed/ml_migration_training_data.csv` (120 structured, rule-consistent PKI migration scenarios across 4 priority classes; admins/researchers can upload custom `.csv`/`.xlsx` datasets via `/api/ml/train`).
- **Evaluation**: 60% train / 20% validation / 20% test split + Stratified K-Fold cross-validation, reporting accuracy, macro precision/recall/F1, confusion matrix, and feature importances.
- **Role & Limitations**: Strictly decision-support for migration prioritization. Never used as proof of cryptographic security; the rule-based engine remains authoritative.

## 3. Known Limitations
1. **Library Support**: `cryptography 50.0.2` natively supports ML-DSA-44/65/87 and ML-KEM-512/768/1024, but does **not** include SLH-DSA (FIPS 205) or FN-DSA (Draft FIPS 206). Those are represented via standards metadata and adapter status reporting only.
2. **Revocation Checking**: Online CRL/OCSP revocation checking is disabled by default and explicitly disclosed as unchecked in chain analysis and PDF reports.
3. **Cross-Source Benchmarks**: Published benchmark records imported from `resource/QuantumShield_Full_Dataset_Reviewed_Expanded.xlsx` originate from heterogeneous hardware/libraries and are visibly disclosed as non-head-to-head.
