# Kontrak Tool Fullstack & Workspace — DOVIA

Dokumen ini melengkapi `docs/threat-model.md` dan `docs/api-contract.md`.
Semua tool agent bekerja di bawah `WorkspaceGuard` untuk workspace project yang sudah
disetujui; tidak ada shell bebas, akses jaringan, atau akses path di luar root.

## 1. Prinsip policy

- **Default deny**: path absolut, `..`, symlink keluar root, path di dalam `.git` untuk
  commit, serta file sensitif (`SECRET_PATTERNS`: `.env*`, `*.pem`, `*.key`, `id_rsa*`,
  `id_ed25519*`, `credentials*`, `secrets.*`) ditolak atau disembunyikan.
- **Bounded context**: konteks file yang dikirim ke LLM dibatasi jumlah file, ukuran per
  file, dan total karakter; file lock/binary/secret dan direktori ignore (`node_modules`,
  `.venv`, `.git`, `dist`, `build`, dll.) tidak dibaca.
- **Auditable writes**: setiap perubahan file oleh agent membuat backup di
  `.dovia/backups/`, diff dapat dibaca lewat API, dan artefak file dicatat di `artifacts`.
- **Command allowlist**: command QA hanya dijalankan jika argv persis ada di
  `allowed_commands`, tanpa shell, dengan timeout, output terbatas, dan sandbox OS bila
  tersedia.
- **Git opt-in**: checkpoint commit hanya lewat aksi eksplisit pengguna, hanya file aman,
  dan tidak pernah push/merge.

## 2. Tool workspace

| Tool | Method (`WorkspaceGuard`/`GitTools`) | Permission check | Audit / output | Test utama |
|---|---|---|---|---|
| List file | `list_files()` | resolve dalam root; skip ignore dirs & secret | daftar path+size | `tests/test_workspace.py::test_secret_files_denied` |
| Baca konteks | `build_context(query)` | `read_file()` per file; secret ditolak; batas ukuran | daftar file + konten terpotong untuk prompt | `test_build_context_ranks_relevant_files_and_excludes_secrets` |
| Baca file | `read_file()` | resolve path + cek nama sensitif + batas `MAX_READ_BYTES` | teks/error | `test_path_traversal_rejected`, `test_symlink_escape_rejected` |
| Cari teks | `search_in_files()` | resolve path; skip ignore dirs & secret | match path/line/text | workspace tests |
| Tulis file penuh | `write_file()` | secret ditolak, resolve path, atomic write, backup | `WriteResult` + `Artifact(type=file)` | `test_write_creates_backup_and_diff` |
| Edit minimal | `apply_edit(path, old, new, replace_all)` | file harus ada, teks lama exact & unik (kecuali `replace_all`), backup | `WriteResult` + `Artifact(type=file)` | `test_apply_edit_requires_unique_match_and_creates_backup` |
| Patch format lama | `apply_patch()` | resolve path + blok OLD harus cocok | daftar file berubah | workspace tests |
| Hapus file | `delete_file()` | resolve path di dalam root; backup | backup path | workspace tests |
| Diff backup | `get_diff()` | hanya membaca `.dovia/backups` di root | before/after per path | `test_write_creates_backup_and_diff` |
| Jalankan command | `CommandRunner.run()` | exact-match allowlist, sandbox, timeout | stdout/stderr/returncode/outcome | `test_command_allowlist`, sandbox tests |
| Git status | `GitTools.status()` | hanya baca repo di root | `{is_repo, branch, changes}` | `test_git_tools_repo` |
| Git checkpoint | `GitTools.commit_checkpoint(message)` | repo ada; filter path aman; tolak secret/.dovia; tanpa push | `{committed, branch, commit, files}` | `test_git_checkpoint_api_excludes_secrets` |

## 3. Kontrak output Fullstack Agent

Fullstack mengembalikan JSON:

```json
{
  "summary": "ringkasan perubahan",
  "files": [{"path": "relative/path.ext", "content": "isi lengkap"}],
  "edits": [{"path": "relative/path.ext", "old": "teks lama exact", "new": "teks baru", "replace_all": false}],
  "known_limitations": ["..."]
}
```

- `edits` dipakai untuk perubahan kecil pada file yang sudah ada; `old` harus cocok
  persis dan unik.
- `files` dipakai untuk file baru atau rewrite penuh.
- Prompt menyertakan daftar file workspace dan isi file relevan (tanpa secret) yang
  dipilih berdasarkan kata kunci task. Bila konteks terpotong, agent diinstruksikan
  hanya mengedit teks yang terlihat.
- Jika `old` tidak ditemukan/ambigu atau path ditolak, workflow gagal terstruktur
  (`Fullstack edit ditolak...`) dan tidak menulis file parsial.

## 4. Batas yang diketahui

- Belum ada tool pencarian semantik/embedding atau pembacaan file >256 KB.
- Belum ada auto-install dependency atau preview server terkelola; deteksi stack hanya
  menyarankan exact command yang harus disesuaikan dengan toolchain pengguna.
- Commit checkpoint tidak melakukan push/merge; signing/policy branch belum ada.
