# Development Methodology
## 1. Software Development Lifecycle (SDLC)
- Framework: Iterative Incremental (features built and tested one at a time)
Lab 8, SEG4105, fall 2026
- Planning & Tracking: Work items are logged as GitHub Issues and prioritized in Project Boards.
## 2. Version Control & Branching Strategy
- Workflow: GitHub Flow
- main: Always contains production-ready, tested code.
- feature/* | fix/* | docs/*: Short-lived branches created from main for isolated changes.
- Commit Convention: Short type prefix and summary (e.g. `Docs: add initial README`)
## 3. Code Review & Definition of Done (DoD)
1. Code compiles/runs locally without errors or regressions.
2. Unit and integration tests pass.
3. Relevant documentation (README and /docs) is updated.
4. Changes are submitted via Pull Request and reviewed prior to merging into main.
## 4. Testing & Quality Assurance Strategy
- Unit Testing: pytest; one test per acceptance criterion (8 tests), no formal coverage target
- Integration / System Testing: Manual walkthrough of each GUI tab, plus running the tests inside the Docker image (`docker run --rm riars pytest`)
