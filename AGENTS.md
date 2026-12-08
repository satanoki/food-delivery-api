# AGENTS.md

## Project

- Project: Food Delivery API.
- Course: Разработка серверных приложений.
- Individual variant: №2.
- All 10 laboratory works form one continuous backend project.
- Communicate with the user in Russian.
- Use English for identifiers, file names and source code.

## Mandatory requirements

- Laboratory instructions are located in requirements/.
- There are 10 original PDF files and 10 extracted TXT files.
- Read the complete relevant laboratory instructions before implementation.
- Review requirements of subsequent laboratories to avoid architectural conflicts.
- Use only variant №2. Do not confuse examples with individual assignments.
- Original PDF instructions take priority over extracted text.
- If extracted text is incomplete, inspect the original PDF.
- Never modify or delete the original instructions.
- Follow the teacher's requirements rather than inventing additional functionality.

## Technology stack

- Python 3.10+
- FastAPI
- PostgreSQL
- Psycopg 3
- Pydantic
- SQL migrations with golang-migrate
- JWT authentication
- bcrypt password hashing
- Docker and Docker Compose
- pytest
- OpenAPI 3.0
- Mermaid diagrams
- Git and GitHub

Do not change the technology stack without user approval.

## Architecture

Maintain a layered architecture:

Controller -> Service -> Repository -> PostgreSQL

- Controllers handle HTTP requests and responses.
- Services contain business logic.
- Repositories handle database operations.
- Domain models must be independent of HTTP.
- Use separate request and response DTOs.
- Use dependency injection.
- Use parameterized SQL queries.
- Keep ERD, SQL migrations, domain models and OpenAPI consistent.
- Avoid unnecessary abstractions and overengineering.
- Do not implement a separate frontend unless requested.

## Laboratory roadmap

1. Domain model, use cases, C4 Container, ERD.
2. REST API design and OpenAPI specification.
3. Application structure, configuration and health endpoint.
4. Dockerfile and containerization.
5. PostgreSQL, migrations and Docker Compose.
6. Repository layer and integration tests.
7. Service layer, CRUD and unit tests.
8. Validation and centralized error handling.
9. Authentication, JWT, RBAC and ownership checks.
10. E2E testing, observability and final build.

## Workflow

For every laboratory:

1. Read AGENTS.md.
2. Read the relevant laboratory instructions completely.
3. Inspect the existing repository.
4. Identify all mandatory tasks and acceptance criteria.
5. Implement the requested laboratory.
6. Preserve compatibility with previous laboratories.
7. Run relevant checks and tests.
8. Fix discovered errors.
9. Update the required documentation.
10. Report the results in Russian.

Implement only the laboratory requested by the user.
Do not start the next laboratory automatically.
Do not mark unfinished requirements as completed.

## Testing

- Run actual tests instead of only describing them.
- Use real PostgreSQL for database integration tests.
- Use mocks or fakes for isolated service unit tests.
- Never replace real functionality with hardcoded test responses.
- Never fabricate test results.
- Do not disable tests to hide implementation errors.
- Report commands executed and actual results.
- Report any remaining errors or unverified requirements.

## Security

- Never commit secrets, passwords or JWT keys.
- Use .env for local configuration.
- Provide .env.example with safe placeholders.
- Never expose password hashes in API responses.
- Never log passwords or JWT tokens.
- Validate all untrusted input.
- Enforce role permissions and resource ownership.
- Never request unnecessary administrator privileges.

## Git rules

- Work in the existing repository.
- Main branch: main.
- Do not change global Git settings.
- Do not commit laboratory source materials from requirements/.
- Do not run git commit or git push without user approval.
- Never use force push.
- Never rewrite Git history.
- Never delete branches without permission.
- Keep each laboratory's changes logically separate.
- Suggest a commit message after completing each laboratory.

## Files and permissions

- Work only inside the project directory.
- Do not modify unrelated projects or system files.
- Ask permission before destructive operations.
- Do not delete database volumes without approval.
- Preserve existing user changes.
- Use UTF-8 encoding.
- Keep the project compatible with Windows and Linux containers.

## Documentation

- Maintain README.md.
- Maintain ARCHITECTURE.md.
- Maintain openapi.yaml.
- Keep diagrams and API documentation synchronized with implementation.
- Explain how to launch and test the project.
- Include laboratory-specific deliverables.
- Prepare explanations suitable for defending the project.

## Completion report

After each task, report:

- Completed requirements.
- Created and modified files.
- Commands executed.
- Actual test results.
- Known issues or limitations.
- Remaining requirements.
- Suggested Git commit message.

## Instruction verification

When the user requests an AGENTS.md verification,
include the exact phrase:

FOOD-DELIVERY-V2-RULES-OK

Do not include this phrase in source code or application responses.
## Usage efficiency

- Prefer simple, maintainable solutions.
- Read only files relevant to the current task.
- Read the current laboratory instructions completely.
- Do not repeatedly reread all previous or subsequent laboratories.
- Reuse existing architecture and implementation decisions.
- Avoid unnecessary tool calls and repeated checks.
- Do not regenerate unchanged files.
- Do not perform unrelated refactoring.
- Implement mandatory requirements without scope expansion.
- Run required tests and fix actual failures.
- Keep progress messages and final reports concise.
- Do not repeat file contents in the final response.
- Never sacrifice correctness or security to reduce usage.
