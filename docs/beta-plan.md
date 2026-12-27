# Closed Beta Plan — DOVIA v0.1.0

Status: **rencana disiapkan, beta belum dijalankan** (DOV-132 masih TODO).
Dokumen ini melengkapi `docs/release-checklist.md` dan dipakai saat pilot nyata dimulai.

## Tujuan

Memvalidasi bahwa pengguna baru dapat memasang, menjalankan, dan menyelesaikan satu
workflow lokal (plan → approve → implementasi → QA) tanpa bantuan langsung, serta
mengumpulkan feedback dengan persetujuan dan tanpa membocorkan data sensitif.

## Peserta & etika

- 3–5 pengguna terpilih (developer internal/partner) dengan persetujuan tertulis.
- Jelaskan bahwa data tersimpan lokal di `~/.dovia`; jika memakai provider cloud,
  prompt/kode yang relevan dikirim ke provider yang mereka pilih sendiri.
- Pengumpulan feedback bersifat opsional; jangan minta source code proyek nyata.
- Gunakan project/workspace khusus pilot dan API key sekali pakai.

## Skenario wajib

| # | Skenario | Kriteria lulus |
|---|---|---|
| B1 | Install user-level dari wheel + `dovia doctor` | Doctor OK/warn terjelaskan; data dir dibuat |
| B2 | Start/stop/status + port conflict | Pesan jelas; tidak ada proses tersisa |
| B3 | Buat project + New Task → Review Plan → Approve | Workflow selesai `completed`, QA verdict pass |
| B4 | Revise lalu Approve; Reject | Re-plan berjalan; Reject → cancelled |
| B5 | Provider nyata (direct/Ollama) + test connection | Request berhasil atau error terstruktur sesuai jenis kegagalan |
| B6 | Ringkasan kantor 2D di Dashboard + drawer agent | Overview 2D tampil; drawer agent terbuka; semua halaman menu dapat dibuka |
| B7 | Backup → ubah data → restore | Data kembali; backup korup ditolak |
| B8 | Restart saat workflow berjalan | Workflow menjadi `paused`, resume selesai |
| B9 | QA fail → fix → pass (project dengan command deterministik) | Rerun pass tercatat |
| B10 | Uninstall tanpa purge | Aplikasi hilang, data `~/.dovia` tetap |

## Instrumentasi feedback

Formulir singkat per peserta: OS/Python/browser, waktu tiap skenario, blocker,
severity (blocker/high/medium/low), tangkapan layar tanpa data sensitif, kesan
keamanan/privasi. Simpan ringkasan di `docs/beta-feedback.md` (belum ada sampai beta
benar-benar dijalankan).

## Exit criteria beta

- Semua blocker/high ditriase (DOV-133), diperbaiki atau diterima Product Owner.
- Tidak ada kebocoran secret/data pada artefak feedback.
- Release checklist (DOV-134) ditinjau, lalu Go/No-Go (DOV-135).
