# Echo AI - Personal AI Operating Systemss

Echo AI is a modular, scalable, and enterprise-grade Personal AI Operating System.

## Architecture

*   **Frontend**: Next.js 15 App Router, React, TypeScript, TailwindCSS, shadcn/ui, Framer Motion
*   **Backend**: Python, FastAPI, Async API, SQLAlchemy, Alembic
*   **Databases**: PostgreSQL (Relational), Redis (Caching/Messaging), ChromaDB (Vector Search)
*   **AI Integration**: Gemini, OpenAI, Ollama

## Desktop agent

[desktop_agent/](desktop_agent/README.md) is a separate Windows app with its own installer. It controls the laptop by voice or
typing, and needs none of the services below.

## Prerequisites

*   Docker and Docker Compose
*   Node.js (for local frontend development)
*   Python 3.10+ (for local backend development)

## Getting Started

1.  **Clone the repository** (if applicable)
2.  **Environment Setup**:
    ```bash
    cp .env.example .env
    # Edit .env and add your API keys
    ```
3.  **Run with Docker Compose**:
    ```bash
    docker-compose up -d --build
    ```
4.  **Access the applications**:
    *   Frontend: `http://localhost:3000`
    *   Backend API Docs: `http://localhost:8000/docs`
    *   ChromaDB: `http://localhost:8001`
