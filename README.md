# Apertus Learning

A learning platform for schools, built on **public AI infrastructure**: teachers create
exercise sessions, and students solve them with a Socratic tutor powered by
[Apertus](https://www.swiss-ai.org/apertus) through the Public AI Inference Utility.
Student data stays in Switzerland and is pseudonymized before it reaches the model.

Built for the Swiss {ai} Weeks Lausanne Hackathon (*Public AI* challenge).

## Quick start

```bash
cp .env.example .env   # set PUBLICAI_API_KEY
docker compose up --build
```

Then open <http://localhost:8080>. To fill it with a demo class:

```bash
docker compose exec -e DEMO_PASSWORD=choose-one backend python -m app.demo.seed
```

## Documentation

Everything is in [`docs/`](docs/README.md): specification and status, setup, API,
data model, exercise format and decision log.
