# NL2SQL Implementation Steps

## STEP 1: Project Setup & Documentation
- [x] Create project structure (docs, db, backend, frontend, tests)
- [x] Write brief.md
- [x] Write design.md
- [x] Write schema.sql
- [x] Write STEPS.md
- [x] Initialize git repo
- [x] Create requirements.txt / package.json
- [x] Create .env.example

## STEP 2: SQL Validator (backend/validator.py)
- [x] Implement sqlglot-based validator
- [x] Allow: SELECT with CTEs
- [x] Block: INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, GRANT
- [x] Block: multiple statements
- [x] Block: comments hiding statements
- [x] Unit tests for allowed/blocked cases
- [x] Injection attempt tests

## STEP 3: Schema Context Builder (backend/schema_context.py)
- [x] Extract schema from PostgreSQL (tables, columns, types, PKs, FKs)
- [x] Build compact JSON representation
- [x] Add caching with TTL
- [x] Unit tests

## STEP 4: NL2SQL Generator (backend/generator.py)
- [x] Construct system prompt with schema context
- [x] Call Gemini API (google-genai)
- [x] Parse structured output
- [x] Handle clarification responses
- [x] Unit tests with mocked LLM

## STEP 5: Query Executor (backend/executor.py)
- [x] Create read-only DB connection
- [x] Set statement_timeout
- [x] Enforce row LIMIT
- [x] Parameterized query execution
- [x] Error handling
- [x] Unit tests

## STEP 6: FastAPI Backend (backend/main.py)
- [x] POST /api/query endpoint
- [x] GET /api/schema endpoint
- [x] GET /api/health endpoint
- [x] Request/response models
- [x] Integration tests

## STEP 7: Frontend (frontend/)
- [x] Vite + React + Tailwind setup
- [x] Chat interface component
- [x] Query input and submit
- [x] Display SQL, explanation, results
- [x] Handle clarification
- [x] E2E tests

## STEP 8: Testing & Verification
- [x] Unit tests for validator (31 tests)
- [x] Golden tests (fixed NL → expected SQL/results)
- [x] Mock LLM in tests
- [x] Run full test suite (37 tests pass)
- [x] Verify end-to-end

## STEP 9: Polish & Deploy
- [x] README.md
- [x] Docker compose for local dev
- [x] Environment setup docs