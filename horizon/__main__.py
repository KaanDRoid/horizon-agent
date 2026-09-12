import argparse
import json
from dataclasses import replace

import httpx

from horizon.config import Settings


def main():
    parser = argparse.ArgumentParser(description="Horizon synthetic renewable asset demo")
    parser.add_argument("--backend", choices=["replay", "ollama"])
    parser.add_argument("--retrieval", choices=["lexical", "chroma"])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed")
    sub.add_parser("ingest")
    sub.add_parser("doctor")
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--host", default="127.0.0.1")
    ask = sub.add_parser("ask")
    ask.add_argument("question")
    ask.add_argument("--asset", default="solar-01")
    ask.add_argument("--role", default="Asset Manager")
    ask.add_argument("--start", default="2026-08-18")
    ask.add_argument("--end", default="2026-08-22")
    evaluate = sub.add_parser("eval")
    evaluate.add_argument("--runs", type=int, default=1)
    evaluate.add_argument("--cases", default="eval/cases.json")
    evaluate.add_argument("--output", default=None)
    args = parser.parse_args()
    settings = Settings()
    if args.backend:
        settings = replace(settings, backend=args.backend)
    if args.retrieval:
        settings = replace(settings, retrieval=args.retrieval)
    if args.command == "seed":
        from horizon.data import generate

        print(json.dumps(generate(settings), indent=2))
    elif args.command == "ingest":
        from horizon.rag import Retriever

        print(json.dumps({"indexed_documents": Retriever(settings).ingest()}))
    elif args.command == "serve":
        import uvicorn

        from horizon.api import create_app

        uvicorn.run(create_app(settings), host=args.host, port=args.port)
    elif args.command == "ask":
        from horizon.graph import AgentService, Question

        result = AgentService(settings).run(
            Question(question=args.question, asset=args.asset, role=args.role, start=args.start, end=args.end)
        )
        print(json.dumps(result, indent=2))
        if result["status"] in {"error", "partial"}:
            raise SystemExit(1)
    elif args.command == "eval":
        from horizon.evaluation import evaluate

        result = evaluate(settings, args.cases, args.runs, args.output)
        print(json.dumps(result["summary"], indent=2))
        if result["summary"]["passed"] != result["summary"]["total"]:
            raise SystemExit(1)
    else:
        checks = {
            "data": settings.database.exists(),
            "backend": settings.backend,
            "retrieval": settings.retrieval,
            "models": [],
        }
        try:
            response = httpx.get(f"{settings.ollama_url}/api/tags", timeout=5)
            response.raise_for_status()
            checks["models"] = [m["name"] for m in response.json()["models"]]
            checks["ollama"] = True
        except httpx.HTTPError as exc:
            checks["ollama"] = False
            checks["detail"] = str(exc)
        checks["requested_model"] = settings.model
        checks["requested_embedding_model"] = settings.embedding_model
        print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
