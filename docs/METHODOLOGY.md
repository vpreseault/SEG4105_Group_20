# Development Methodology
## 1. Software Development Lifecycle (SDLC)
- Framework: <e.g., Agile Scrum (2-week sprints), Kanban, or Iterative Incremental>
Lab 8, SEG4105, fall 2026
- Planning & Tracking: Work items are logged as GitHub Issues and prioritized in Project Boards.
## 2. Version Control & Branching Strategy
- Workflow: <e.g., GitHub Flow / Trunk-Based Development>
- main: Always contains production-ready, tested code.
- feature/* | fix/* | docs/*: Short-lived branches created from main for isolated changes.
- Commit Convention: <e.g., Conventional Commits (feat:, fix:, docs:, refactor:, test:)>
## 3. Code Review & Definition of Done (DoD)
1. Code compiles/runs locally without errors or regressions.
2. Unit and integration tests pass.
3. Relevant documentation (README and /docs) is updated.
4. Changes are submitted via Pull Request and reviewed prior to merging into main.
## 4. Testing & Quality Assurance Strategy
- Unit Testing: <Testing framework and coverage target>
- Integration / System Testing: <End-to-end validation approach>
