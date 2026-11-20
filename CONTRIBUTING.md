# Contributing — Imarah.Tech

One repository for the whole project; Saad, Ayaan and Hadi all push here (D-060). No submodules.

## Who owns what

| Area | Owner | Folder |
|---|---|---|
| Backend, database, web app, station service, deployment | Saad | `apps/`, `services/`, `infra/`, `docs/` |
| Face attendance model | Ayaan | `ml/face-attendance/` |
| Safety gear + materials models | Hadi | `ml/site-monitoring/` |

`.github/CODEOWNERS` asks the owner to review PRs that touch their folder. Changing someone else's folder is
fine — just get their review.

## Workflow

1. Branch from `main`: `feature/<short-name>` (phases: `feature/phase-N-<name>`).
2. Small commits, [Conventional Commits](https://www.conventionalcommits.org/) (`feat(ml): …`, `fix(station): …`).
3. Run the checks locally: `make lint` and `make test`.
4. Open a PR into `main`; CI must be green; one review (the folder owner).
5. Never commit secrets (`.env`), personal data (CNICs, real worker photos, the proposal PDF) or big files
   you can download instead (> 50 MB). Hadi's two YOLO weight files are the only committed models.

## Changing a model

The station calls a few functions in `ml/` (listed in [`ml/README.md`](ml/README.md)). Keep those signatures
and output shapes, or change the station in the same PR. New dependency → add it pinned to
`services/cv-station/requirements*.txt` and to `make station-setup`.

## Running things

See the root [README](README.md): `make infra`, `make migrate`, `make api`, `make web`, `make station`.
Hadi's own test page still works: `cd ml/site-monitoring && uvicorn app:app --port 8300`.
