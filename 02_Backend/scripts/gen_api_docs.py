"""Generate docs/api_documentation.md from the FastAPI OpenAPI schema (always in sync with the code).
Run from 02_Backend:  python -m scripts.gen_api_docs [output_path]"""
import os
import sys

os.environ.setdefault("MONGO_URI", "")
from app.main import app  # noqa: E402
from app.security import require_organizer  # noqa: E402


def _needs_organizer(dep) -> bool:
    return any(d.call is require_organizer or _needs_organizer(d) for d in dep.dependencies)


from app.routers import ai, auth, data, ml, tournaments  # noqa: E402

ORGANIZER = {(m, r.path) for mod in (auth, tournaments, ml, ai, data) for r in mod.router.routes
             if hasattr(r, "dependant") and _needs_organizer(r.dependant) for m in r.methods}


def main(out: str):
    spec = app.openapi()
    lines = ["# SportSphere AI - Backend API", "",
             "Generated from the live OpenAPI schema. Interactive version: `/docs` (Swagger UI).", "",
             "All endpoints except `/health`, `/api/auth/register` and `/api/auth/login` need `Authorization: Bearer <token>`.",
             "Organizer-only endpoints return 403 for players.", ""]
    groups: dict[str, list] = {}
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            groups.setdefault((op.get("tags") or ["other"])[0], []).append((method.upper(), path, op))
    for tag, items in groups.items():
        lines += [f"## {tag}", "", "| Method | Path | Summary | Auth |", "|---|---|---|---|"]
        for m, p, op in items:
            auth = "public" if p in ("/health", "/api/auth/register", "/api/auth/login") else (
                "organizer" if (m, p) in ORGANIZER else "token")
            lines.append(f"| {m} | `{p}` | {op.get('summary', '')} | {auth} |")
        lines.append("")
    lines += ["## Schemas", ""]
    for name, sch in spec["components"]["schemas"].items():
        if name in ("HTTPValidationError", "ValidationError"):
            continue
        req = set(sch.get("required", []))
        lines += [f"### {name}", "", "| Field | Type | Required |", "|---|---|---|"]
        for f, d in sch.get("properties", {}).items():
            t = d.get("type") or d.get("$ref", "").split("/")[-1] or "any"
            if "anyOf" in d:
                t = " or ".join(x.get("type", x.get("$ref", "").split("/")[-1]) for x in d["anyOf"])
            lines.append(f"| {f} | {t} | {'yes' if f in req else 'no'} |")
        lines.append("")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    print("wrote", out, "-", sum(len(v) for v in groups.values()), "endpoints")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("..", "docs", "api_documentation.md"))
