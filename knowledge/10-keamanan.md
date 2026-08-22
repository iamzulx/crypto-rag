# Keamanan dan Ancaman

## Apa saja jenis peretasan (hack) di crypto
Jenis hack umum: (1) Eksploitasi smart contract — memanfaatkan bug kode untuk menguras dana protokol. (2) Bridge hack — serangan pada jembatan antar-chain yang menyimpan dana besar (mis. Ronin, Wormhole). (3) Peretasan bursa terpusat. (4) Private key compromise — pencurian kunci. (5) Flash loan attack — memanipulasi harga lewat pinjaman kilat. (6) Rug pull oleh developer. Selalu utamakan protokol yang sudah diaudit dan teruji waktu.

## Apa itu audit smart contract
Audit adalah pemeriksaan kode smart contract oleh perusahaan keamanan (mis. CertiK, Trail of Bits, OpenZeppelin) untuk menemukan bug dan kerentanan sebelum diluncurkan. Protokol yang diaudit lebih tepercaya, tapi audit bukan jaminan mutlak aman — banyak protokol teraudit tetap diretas. Periksa apakah audit dilakukan auditor bereputasi dan apakah temuannya sudah diperbaiki.

## Apa itu bridge dan mengapa berisiko
Bridge (jembatan) memungkinkan aset berpindah antar blockchain berbeda, biasanya dengan mengunci aset di satu chain dan mencetak versi terbungkus (wrapped) di chain lain. Bridge menyimpan dana besar di satu titik sehingga menjadi target empuk peretas. Beberapa hack terbesar dalam sejarah crypto adalah bridge hack (Ronin $625jt, Wormhole $320jt). Gunakan bridge resmi dan ternama.

## Apa itu phishing dan wallet drainer
Phishing adalah penipuan yang mengelabui korban agar memberikan private key, seed phrase, atau menandatangani transaksi jahat, biasanya lewat situs/aplikasi palsu yang meniru yang asli. Wallet drainer adalah skrip jahat di situs phishing yang menguras dompet begitu korban menghubungkan wallet dan menyetujui transaksi. Selalu verifikasi URL, jangan pernah masukkan seed phrase di situs mana pun.

## Apa itu token approval dan risikonya
Saat berinteraksi dengan dApp/DEX, pengguna memberi "approval" agar smart contract bisa memakai token tertentu dari dompet. Approval tak terbatas (unlimited) berisiko: bila kontrak itu jahat atau diretas, ia bisa menguras seluruh token tersebut kapan saja. Praktik aman: batasi jumlah approval dan cabut (revoke) approval yang tidak dipakai lewat tool seperti revoke.cash.

## Apa itu MEV dan sandwich attack
MEV (Maximal Extractable Value) adalah keuntungan yang bisa diambil validator/bot dengan mengatur urutan transaksi dalam blok. Sandwich attack adalah bentuk MEV: bot melihat order beli besar di mempool, membeli lebih dulu (front-run) untuk menaikkan harga, lalu menjual setelah order korban tereksekusi — korban kena harga lebih buruk. Memakai slippage rendah dan private RPC bisa mengurangi risiko.

## Apa itu honeypot token
Honeypot adalah token jahat yang dirancang agar bisa dibeli tapi tidak bisa dijual — smart contract-nya memblokir penjualan bagi pembeli biasa. Korban tergiur harga naik lalu terjebak tak bisa keluar. Tanda bahaya: token baru tanpa likuiditas jelas, kode tidak diverifikasi. Gunakan tool pengecek kontrak sebelum membeli token asing.

## Apa itu self-custody dan cold storage
Self-custody berarti pengguna memegang sendiri private key-nya, bukan menitipkan ke pihak ketiga. Cold storage adalah menyimpan kunci sepenuhnya offline (hardware wallet seperti Ledger/Trezor, atau paper wallet) sehingga kebal dari peretasan online. Untuk dana besar jangka panjang, cold storage adalah praktik teraman. Prinsip: "not your keys, not your coins". Topik terkait: cara menyimpan crypto dengan aman, tempat simpan crypto, keamanan penyimpanan aset digital.

## Bagaimana cara mengenali proyek scam
Tanda-tanda proyek scam: janji imbal hasil pasti/tidak masuk akal, tim anonim tanpa rekam jejak, tidak ada audit, whitepaper kabur atau menjiplak, tekanan FOMO ("beli sekarang atau menyesal"), likuiditas tidak terkunci, distribusi token terkonsentrasi di sedikit dompet, dan komunitas penuh bot. Selalu DYOR dan skeptis terhadap yang terlalu bagus untuk jadi kenyataan.
