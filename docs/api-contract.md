# REST, WebSocket, dan Error Conventions — DOVIA v1.0

Base URL: `http://127.0.0.1:3000` · Semua JSON UTF-8 · Tanpa versioning prefix pada MVP.

## 1. Resource & endpoint

| Method | Path | Fungsi |
|---|---|---|
| GET | `/api/health` | `{status, version}` |
| GET | `/api/status` | Ringkasan runtime, project, workflow, agent, provider |
| GET/POST | `/api/projects` | List / create project (+ workspace path, policy) |
| GET | `/api/fs/directories?path=` | Browse subfolder lokal untuk folder picker project: `{path, parent, home, selectable, reason, directories[{name,path}]}`; hidden folder & file tidak ditampilkan; hanya klien loopback + origin lokal; `422` untuk path invalid/tidak terbaca |
| GET/PATCH | `/api/projects/{id}` | Detail / ubah project & policy |
| GET | `/api/projects/{id}/files` | Listing file workspace (terfilter) |
| GET | `/api/projects/{id}/diff` | Diff backup vs current |
| GET | `/api/projects/{id}/git` | Status Git read-only |
| GET/POST | `/api/providers` | List / tambah provider (`api_key` → secret store; tipe `direct`/`openai_compatible`, `anthropic`, `gemini`, `ollama`, `9router`) |
| PATCH | `/api/providers/{id}` | Ubah nama/endpoint/default_model/local_models/enabled/rotasi API key |
| GET | `/api/providers/{id}/models` | Daftar model hasil cache discovery + default_model |
| POST | `/api/providers/{id}/discover` | Ambil daftar model dari endpoint provider (`/models`, `/v1beta/models`, `/api/tags`), update cache; auto-default bila `auto`/`dovia-default` ada atau hanya satu model |
| DELETE | `/api/providers/{id}` | Hapus provider + secret; 409 jika masih dipakai agent |
| POST | `/api/providers/{id}/test` | Uji koneksi provider (opsional `{model}`; tanpa melempar error) |
| GET | `/api/agents` | List konfigurasi 3 agent |
| GET | `/api/agents/{role}` | Detail agent (`pm`/`fullstack`/`qa`) |
| PATCH | `/api/agents/{role}/config` | Ubah provider, model, prompt, parameters, permissions, enabled; `model=""` mewarisi `default_model` provider |
| POST | `/api/workflows?sync=true` | Buat workflow; `sync` menjalankan planning langsung |
| GET | `/api/workflows` | List workflow + tasks + approvals + QA reports |
| GET | `/api/workflows/{id}` | Detail workflow |
| POST | `/api/workflows/{id}/approve\|revise\|reject` | Keputusan approval (`{note}`) |
| POST | `/api/workflows/{id}/pause\|resume\|cancel` | Lifecycle control |
| GET | `/api/workflows/{id}/events` | Event workflow (terurut) |
| GET | `/api/workflows/{id}/checkpoints?kind=plan\|exec` | Checkpoint LangGraph persisten per node (baru→lama) |
| GET | `/api/tasks`, `/api/tasks/{id}` | Task list (filter `workflow_id`) / detail |
| GET | `/api/qa/reports/{id}` | QA report |
| GET | `/api/approvals?status=pending` | Approval pending/terfilter |
| GET | `/api/artifacts?workflow_id=` | Artefak workflow |
| GET | `/api/events?limit=&workflow_id=` | Event terbaru |
| GET | `/api/usage` | Agregat token & biaya (null bila tidak diketahui) |
| GET | `/api/gateway/status` | Status managed 9Router: ownership (`managed`/`external`/`none`), health, versi, prasyarat, `credential_configured` |
| POST | `/api/gateway/install` | Install versi terpatok `{version?, artifact_url?, sha256?, entrypoint?, force?}` (400 dengan `{code,message}` bila gagal) |
| POST | `/api/gateway/start` | Start gateway terkelola + health/auth check; 401 `code=auth_error` bila kredensial salah (proses dihentikan lagi); 400 untuk kegagalan lain |
| POST | `/api/gateway/stop` | Hentikan hanya proses yang dimulai DOVIA (instance eksternal tidak disentuh) |
| WS | `/ws/events` | Stream event realtime |

## 2. Konvensi error

- Error HTTP memakai `detail` (validasi FastAPI) atau `{error: {code, message}}` (middleware).
- Kode error domain (provider/transition): `config_error`, `provider_disabled`, `policy_violation`, `auth_error`, `model_not_found`, `rate_limit`, `timeout`, `connection_error`, `local_provider_unavailable`, `malformed_response`, `forbidden_origin`; gateway: `installer_error`, `prerequisite_error`, `manager_error`, `auth_error`.
- Status: `201` create, `400` instalasi/start gateway gagal, `401` autentikasi gateway gagal, `404` tidak ditemukan, `409` transisi state tidak valid/provider masih dipakai agent, `422` input/validasi, `403` origin ditolak.
- **Tidak ada silent fallback**: fallback 9Router→Direct hanya jika `DOVIA_DIRECT_FALLBACK_ENABLED=true`, provider Direct enabled + credential ada, dan agent memiliki `parameters.direct_model`. Error `auth_error`, `model_not_found`, `bad_request`, `policy_violation` tidak di-retry dan tidak di-fallback. Error retryable (`connection_error`, `timeout`, `rate_limit`, `http_5xx`) di-retry maksimal `DOVIA_PROVIDER_RETRY_ATTEMPTS` dengan backoff linear sebelum fallback.
- `POST /api/providers/{id}/test` selalu `200` dengan `{ok, code?, message, provider, model}`; tidak melempar error untuk kegagalan provider. Untuk 9Router tanpa default model, test mengambil daftar model (`ok=true`, `model=null`, `models_count`) dan uji chat dilakukan setelah default model dipilih.
- `POST /api/providers/{id}/discover` mengembalikan `200 {provider_id, models, models_count, default_model, cached}` atau error HTTP `400 config_error` / `401 auth_error` / `502` untuk kegagalan lain dengan `detail={code,message}`.
- `local_only`: hanya `ollama`/`demo`, atau `9router` dengan endpoint loopback (`127.0.0.1`/`localhost`/`::1`) **dan** model efektif ada di `local_models` provider. Selain itu `policy_violation`.
- Adapter native: Anthropic `/messages` (`x-api-key`, `anthropic-version: 2023-06-01`, system terpisah, usage `input_tokens`/`output_tokens`); Gemini `models/{model}:generateContent` (`x-goog-api-key`, `systemInstruction`, `generationConfig`, usage `usageMetadata`); Ollama `/api/chat` + `/api/tags`; OpenAI-compatible & 9Router `/chat/completions` + `/models`.

## 3. Event envelope (WebSocket + DB)

```json
{
  "event_id": "EVT-…",
  "type": "workflow.status_changed",
  "timestamp": "2026-12-25T15:00:00+00:00",
  "correlation_id": "COR-…",
  "payload": {"workflow_id": "DOV-WF-…", "old_status": "scheduled", "status": "implementing"}
}
```

Tipe event: `ws.connected`, `heartbeat`, `agent.status_changed`, `agent.activity`,
`workflow.status_changed`, `workflow.progress`, `workflow.completed`, `workflow.error`,
`task.status_changed`, `approval.required`, `qa.completed`, `handoff.submitted`.
Saat startup setelah crash, event `workflow.status_changed` (`recovered: true`) dan
`workflow.error` (`code: interrupted_by_restart`) dipancarkan untuk workflow yang dipulihkan.

Aturan: state disimpan dulu → event dipersist → broadcast. Klien melakukan dedupe
berdasarkan `event_id`, reconnect dengan exponential backoff, dan resync REST setelah reconnect.

## 4. State workflow

`draft → validating → planning → awaiting_approval → scheduled → implementing → implementation_review → testing → (fixing → testing)* → completed`, dengan cabang `paused`, `blocked`, `failed`, `cancelled`. `awaiting_approval` hanya bisa keluar lewat approve (`scheduled`), revise (`planning`), atau reject (`cancelled`). State terminal (`completed`, `cancelled`) tidak memiliki transisi. `paused` dapat masuk dari `scheduled`/`implementing`/`implementation_review`/`testing`/`fixing` dan keluar ke `scheduled` (resume), `cancelled` (cancel), atau `failed`. Recovery startup memetakan state perencanaan transien → `failed` dan state eksekusi transien → `paused`.
