# Method 3 — Hybrid Asymmetric 3D Lorenz Chaos Image Encryption

Prototype penelitian Pak Idris. RSA-3072/OAEP atau X25519/ECDH, HKDF-SHA256, 3D Lorenz RK4, stable pixel permutation, dua round nonlinear bidirectional diffusion. Dukungan citra 8-bit L, LA, RGB. Python 3.12 disarankan. **Bukan cipher produksi atau pengganti AES-GCM.**

## Web interface (Streamlit) — tambahan

Web memakai engine Method 3 yang sama dengan CLI; file engine dan hasil benchmark sebelumnya tidak diubah. Jalankan secara lokal dari direktori `method-3` setelah membuat/mengaktifkan `.venv` (lihat instruksi install di bawah).

```bash
python -m pip install -r requirements-web.txt
python -m streamlit run app.py
```

Buka **http://localhost:8501**. Pada Windows gunakan perintah yang sama di PowerShell setelah mengaktifkan virtual environment. Jika aktivasi diblokir: `.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt` lalu `.\.venv\Scripts\python.exe -m streamlit run app.py`. Hentikan dengan Ctrl+C.

Menu:

- **Demo & evaluasi**: upload satu gambar, pilih RSA/ECC, generate key sementara, encrypt/decrypt, preview tiga citra, histogram, entropy, korelasi, PSNR, MSE, SSIM, NPCR/UACI plaintext/key, serta robustness opsional. Unduh PNG/JSON/ZIP, key dan CSV hasil.
- **Key generator**: buat pasangan PEM RSA/ECC untuk digunakan kembali.
- **Enkripsi**: upload original dan public PEM. Simpan cipher PNG dan metadata JSON (atau paket ZIP berisi keduanya).
- **Dekripsi**: upload paket ZIP atau PNG + JSON serta private PEM yang sesuai. HMAC dan reconstruction digest wajib lulus.
- **Evaluasi citra**: hitung statistik tiga gambar yang telah tersedia. NPCR/UACI sensitivitas memerlukan eksperimen terkontrol pada menu demo.
- **Benchmark viewer**: upload CSV raw atau CSV ringkasan (jangan dicampur); filter method/dataset/crypto, lihat grafik dan ekspor CSV. Full dataset benchmark tetap melalui CLI di bawah agar resume/checkpoint berfungsi. Waktu demo mencakup autentikasi dan berbeda dari definisi timing benchmark CLI.

Batas web: 25 MiB per file, maksimum 6,3 juta elemen 8-bit per citra, satu citra per demo. Tidak ada resize otomatis. Gunakan CLI untuk gambar lebih besar dan full dataset. Mode selain L/LA/RGB dikonversi ke RGB (alpha RGBA tidak dipertahankan); high-bit-depth ditolak. Private key yang dibuat tersimpan sementara pada session state dan tidak otomatis ditulis ke disk; private key unduhan tidak dienkripsi. Tombol bersihkan hasil menghapus hasil dan key yang dibuat dari session state, bukan salinan unduhan atau upload widget. Tutup tab untuk mengakhiri sesi; jangan unggah key produksi. Server default hanya bind localhost. Jangan expose ke internet tanpa authentication, TLS, resource controls, dan review keamanan. Robustness adalah jalur eksperimen tanpa integrity check, bukan jalur dekripsi biasa.

Validasi paket web: `python -m pytest -q` (19 test lulus di environment Linux pembuat paket); `python -m compileall -q app.py web_helpers.py` lulus. Streamlit belum terpasang pada environment pembuat paket dan instalasi tidak berhasil, jadi rendering UI dan interaksi browser belum diuji langsung. Verifikasi smoke demo di browser setelah instalasi di komputer pengguna. Windows/macOS juga belum diuji langsung.

## 1. Install

macOS / Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
```

Windows PowerShell (Python 3.12 64-bit):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
```

Jika aktivasi PowerShell diblokir, gunakan langsung `.\.venv\Scripts\python.exe` menggantikan `python`. Numba melakukan JIT pada penggunaan pertama; benchmark menghangatkan fungsi sebelum timing. Tidak perlu GPU. Platform yang benar-benar diuji dicatat pada `validation/run_config.json`; Windows/macOS belum diuji di sini.

## 2. Enkripsi/dekripsi via CLI

Perintah berikut dapat dijalankan di macOS/Linux/PowerShell (satu baris per perintah).

```bash
python main.py keygen --type rsa --out-dir keys/rsa
python main.py keygen --type ecc --out-dir keys/ecc
python main.py encrypt --image data/sample/rgb.png --crypto rsa --public-key keys/rsa/public.pem --out outputs/rsa.enc.png
python main.py decrypt --image outputs/rsa.enc.png --metadata outputs/rsa.enc.json --private-key keys/rsa/private.pem --out outputs/rsa.dec.png
python main.py encrypt --image data/sample/rgb.png --crypto ecc --public-key keys/ecc/public.pem --out outputs/ecc.enc.png
python main.py decrypt --image outputs/ecc.enc.png --metadata outputs/ecc.enc.json --private-key keys/ecc/private.pem --out outputs/ecc.dec.png
python main.py evaluate --original data/sample/rgb.png --encrypted outputs/ecc.enc.png --decrypted outputs/ecc.dec.png --out-dir results/evaluate
```

PNG dan JSON metadata harus dikirim bersama. Jangan commit private key (PEM tidak dienkripsi; hanya untuk lab). Keygen menolak menimpa private key. Dekripsi memeriksa HMAC ciphertext dan metadata serta keyed reconstruction digest, sehingga gangguan atau perbedaan numerik tidak diam-diam menghasilkan gambar salah. Ini tidak membuktikan keamanan cipher atau identitas pengirim. Input JPEG/TIFF/AVIF dibaca sebagai pixel, bukan enkripsi byte file asli. Metadata EXIF, kompresi, dan profil warna file asli tidak dipulihkan. Mode selain L/LA/RGB dikonversi ke RGB (alpha RGBA tidak dipertahankan); input high-bit-depth ditolak. Gunakan gambar 8-bit untuk perbandingan.

## 3. Benchmark — tahapan yang disarankan

### A. Smoke test (3 citra sintetis, kedua mode)

```bash
python main.py benchmark --dataset-dir data/sample --dataset synthetic --crypto both --out-dir results/smoke --trials 3 --robustness
```

### B. Pilot dataset asli (7 citra, 10 trial per jenis sensitivitas)

```bash
python main.py benchmark --dataset-dir /path/to/pilot --dataset extended_pilot --crypto both --out-dir results/pilot --limit 7 --trials 10 --robustness
```

Gunakan direktori extended pilot lama, bukan data/sample sintetis, untuk laporan. `--limit 7` memilih 7 file pertama urut nama. Jika pilot hanya berisi 7 file, boleh hapus limit.

### C. Full benchmark UCID dan USC-SIPI

```bash
python scripts/run_datasets.py --ucid /path/to/ucid --usc-sipi /path/to/usc_sipi --out-dir results/full --crypto both --trials 1
```

Ganti path dengan lokasi dataset lama; Windows contoh `--ucid "D:/datasets/ucid"`. Jalankan 10 citra dahulu (`--limit 10`, output `results/preflight`), kemudian full. `--trials 1` menghasilkan 1 perubahan bit plaintext dan 1 perubahan bit session key per kasus; untuk sweep 30 trial, gunakan output lain dan `--trials 30`, disarankan hanya pilot. Default sequential, menghindari overload Mac RAM 8 GB. Default tanpa menyimpan semua citra; `--save-images` pada CLI jika diperlukan. Tidak perlu download ulang dataset lama; dataset berlisensi tidak dibundel.

Jika sebelumnya UCID berisi 1.338 dan USC-SIPI 301 citra, kedua mode menghasilkan 3.278 baris (repeat=1). Jumlah sebenarnya bergantung pada isi folder yang dipakai; `run_config.json` menyimpan manifest file dan SHA-256 untuk verifikasi.

### D. Resume

Tambahkan `--resume` ke **perintah yang sama**, misalnya:

```bash
python scripts/run_datasets.py --ucid /path/to/ucid --usc-sipi /path/to/usc_sipi --out-dir results/full --crypto both --trials 1 --resume
```

Jangan menjalankan dua proses ke output yang sama. Checkpoint JSON atomik per image/mode/repeat; resume melewati kasus sukses dan mencoba kasus error kembali. CSV direkonstruksi dari checkpoint pada akhir proses. `errors.csv` menyimpan histori error, bukan hanya error terbaru. Resume menolak perubahan manifest, konfigurasi, platform, dan versi paket. Seed pengujian mengontrol posisi perubahan dan noise, bukan session key/nonce yang selalu acak. Repeat/resume tidak menjamin ciphertext identik antar run independen. Benchmark tidak menyimpan private key atau session key; citra benchmark yang disimpan adalah untuk inspeksi statistik, bukan paket dekripsi CLI.

### E. Perbandingan dengan hasil metode sebelumnya

```bash
python scripts/compare_summary.py --inputs /path/to/old/ringkasan_statistik_benchmark.csv results/full/ucid/ringkasan_statistik_benchmark.csv results/full/usc_sipi/ringkasan_statistik_benchmark.csv --out-dir results/comparison
```

Nama kolom summary mengikuti hasil lama. Script menggabungkan summary dan membuat plot; tidak menghitung ulang metode 1/2 atau menjamin protokol identik. Gunakan dataset dengan manifest sama, definisi metrik yang sama, hardware yang sama, dan ulang benchmark lama bila diperlukan. Jangan menyimpulkan beda hasil semata-mata dari dimensi chaos karena diffusion direkonstruksi dan runtime Numba berbeda.

## 4. Output benchmark

| File | Isi |
|---|---|
| `benchmark_metrics.csv` | Satu baris per citra, crypto, repeat; entropy, NPCR/UACI, correlation H/V/D, MSE/PSNR/SSIM, pixel equality, timing, throughput, RSS delta, overhead |
| `differential_trials.csv` | Semua trial plaintext dan key, posisi bit, NPCR/UACI |
| `robustness_metrics.csv` | Attack, perubahan ciphertext, kualitas recovered image (jika --robustness) |
| `ringkasan_statistik_benchmark.csv` | n, mean, median, std (populasi), min, p25, p75, p95, max |
| `run_config.json` | Manifest, hardware/platform, versi paket dan konfigurasi |
| `checkpoints/` | Resume, jangan dihapus saat run belum selesai |
| `errors.csv` | Histori error (jika ada) |

Timing session_create/recover mencakup RSA/ECDH session handling, image_encrypt/decrypt mencakup KDF, Lorenz, permutation, diffusion; total adalah jumlah keduanya. Timing tidak mencakup I/O, HMAC/reconstruction check CLI, JIT, keypair RSA penerima, atau metrik. ECC ephemeral key generation termasuk session_create. Throughput menggunakan decoded bytes / image time. RSS delta adalah peak sampled sekitar 5 ms dikurangi baseline, bukan total RSS; allocator reuse dan sampling dapat menyebabkan angka 0/underestimate. Asymmetric overhead hanya wrapped key (384 byte RSA, 32 byte ECC), bukan ukuran JSON. NPCR/UACI byte-level, plaintext 1 bit dengan key/nonce sama, key sensitivity 1 bit session key dengan plaintext/nonce sama. Correlation menghitung pasangan tetangga per channel lalu digabung; constant image correlation NaN. PSNR ∞ jika MSE 0. JSON checkpoint memakai ekstensi Python NaN/Infinity untuk angka tak terdefinisi/inf; CSV menyimpan nan/inf. Robustness mengukur dekripsi tanpa verifikasi integritas **hanya dalam runner penelitian**, tidak merepresentasikan perilaku CLI normal. Serangan: salt-pepper, block erasure, JPEG, rotasi, Gaussian blur, median; parameter pada `attacks.py` (Pillow radius/filter bukan jaminan sama dengan implementasi lama).

## 5. Detail metode

- Lorenz: dx/dt=10(y−x), dy/dt=x(28−z)−y, dz/dt=xy−(8/3)z; RK4 h=.01, burn-in 1000. HKDF domain separation mencakup nonce, shape, round. Seed dipetakan dari 53 bit ke rentang [0.1,0.9) agar eksplisit tentang float64.
- Per round menghasilkan N=H×W×C iterasi. X round 0 (H×W sampel pertama) diurutkan stabil untuk **permutasi pixel utuh** agar mengikuti dokumen metode 1. Ini merupakan pilihan implementasi dari rancangan awal yang menyebut elemen citra. Y/Z masing-masing dikuantisasi menjadi word 32-bit `floor(abs(v)*1e14) mod 2**32`; byte rendah, byte kedua, dan byte ketiga (dibuat ganjil) digunakan untuk keystream dan feedback. Round 1 memakai orbit baru domain-separated.
- S-box keyed dari urutan SHA-256 digest 256 byte candidate; IV dari HKDF. Forward: F[i]=(a[i] F[i-1]+S(P[i] XOR k1[i])+k2[i]) mod 256. Backward: C[i]=(b[i] C[i+1]+S(F[i] XOR k3[i])+k4[i]) mod 256. Reverse kedua round, lalu inverse permutation. Diffusion adalah rekonstruksi persamaan v3 berdasarkan dokumen lama, **bukan salinan source asli**. Domain dan pembentukan keystream/S-box mungkin berbeda dari M1/M2.
- RK4 float64 tanpa fastmath. Chaos sangat sensitif terhadap beda pembulatan; belum menjamin interoperability arsitektur/OS. Gunakan versi paket sama dan uji transfer ciphertext lintas OS sebelum delivery. Entropy/NPCR/UACI tinggi bukan bukti keamanan; key space efektif tidak otomatis 256 bit, dan serangan known/chosen plaintext perlu diteliti.

## 6. Referensi open access (sesuai rancangan awal)

1. Sinaga et al. (2025), *Improved Chaotic Image Encryption on Grayscale Colorspace Using Elliptic Curves and 3D Lorenz System*. DOI [10.22219/kinetik.v10i3.2251](https://doi.org/10.22219/kinetik.v10i3.2251); [PDF](https://kinetik.umm.ac.id/index.php/kinetik/article/download/2251/124124450).
2. Karmany et al. (2026), *An efficient image encryption scheme based on Lorenz system and quantum-inspired walks*. DOI [10.1038/s41598-025-33365-0](https://doi.org/10.1038/s41598-025-33365-0); [PDF](https://www.nature.com/articles/s41598-025-33365-0.pdf) (jika direct download gagal, buka DOI lalu Download PDF).

Metode mengadaptasi konsep Lorenz, bukan reproduksi penuh kedua jurnal. Referensi di atas diambil dari PDF rancangan yang sudah dikirim, tidak diverifikasi ulang pada pengerjaan code ini.
