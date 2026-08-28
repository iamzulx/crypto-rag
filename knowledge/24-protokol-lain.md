# Protokol dan Ekosistem Lain

## Apa itu pump.fun
pump.fun adalah platform peluncuran token (launchpad) di Solana yang memungkinkan siapa pun membuat dan memperdagangkan token dalam hitungan detik dengan biaya sangat rendah. Mekanisme "bonding curve" dipakai: token baru dijual di kurva harga yang naik seiring pembelian, dan ketika mencapai kapitalisasi tertentu, likuiditas otomatis dipindahkan ke DEX (Raydium). Menjadi fenomena karena memicu ledakan memecoin Solana 2024. Risiko: mayoritas token ciptaan pump.fun gagal mencapai DEX dan nilai jualnya nol.

## Apa itu Jito dan MEV di Solana
Jito adalah klien validator Solana yang memungkinkan penanganan MEV (Maximal Extractable Value) di jaringan Solana — mirip seperti Flashbots di Ethereum. Jito memperkenalkan lelang ruang blok, di mana pencari membayar tip untuk menyertakan transaksi di urutan yang menguntungkan. Jito juga menerbitkan token JTO untuk tata kelola dan menjadi salah satu protokol terbesar Solana berdasarkan pendapatan.

## Apa itu Raydium
Raydium adalah DEX (decentralized exchange) dan Automated Market Maker (AMM) di Solana. Memadukan model order book Serum dengan liquidity pool AMM miliknya sendiri, memberikan likuiditas cepat. Token RAY dipakai untuk tata kelola dan reward. Banyak token dari pump.fun akhirnya bermuara di Raydium setelah mencapai kapitalisasi tertentu.

## Apa itu Marinade dan Orca
Marinade adalah protokol liquid staking Solana — pengguna stake SOL dan menerima mSOL yang bisa dipakai di DeFi. Orca adalah DEX di Solana dengan antarmuka ramah pengguna dan model "concentrated liquidity" untuk efisiensi modal lebih baik. Keduanya adalah pilar ekosistem Solana bersama Jupiter (agregator) dan Raydium.

## Apa itu Drift Protocol
Drift adalah bursa perpetual terdesentralisasi di Solana, mirip Hyperliquid di Ethereum. Menawarkan order book on-chain dengan leverage, dan memakai mekanisme "vAMM" (virtual AMM) untuk pricing. Drift populer di kalangan trader derivatif on-chain Solana. Token DRIFT untuk tata kelola.

## Apa itu Sui Network
Sui adalah blockchain Layer 1 baru dengan pendekatan unik: memakai model objek (object-centric) dan transaksi paralel untuk throughput tinggi, dibangun oleh mantan engineer Meta (Libra/Diem). Memakai bahasa Move untuk smart contract. Fokus pada gaming, NFT, dan aplikasi konsumen dengan latensi rendah. Token SUI untuk gas, staking, dan tata kelola.

## Apa itu Aptos
Aptos adalah Layer 1 dengan bahasa Move juga, dari tim yang sama dengan Sui (eks Libra). Menekankan keandalan dan keamanan dengan mekanisme konsensus yang dioptimalkan. Sering dibandingkan sebagai "saudara" Sui karena sejarah yang sama. Token APT untuk gas, staking, dan tata kelola.

## Apa itu Injective
Injective adalah blockchain khusus keuangan (DeFi) yang mendukung order book on-chain, derivatif, dan pasar prediksi secara native, bukan melalui smart contract tambahan. Kompatibel dengan Cosmos IBC. Token INJ untuk tata kelola dan staking. Fokus pada infrastruktur keuangan terdesentralisasi.

## Apa itu Sei Network
Sei adalah Layer 1 yang dioptimalkan untuk trading — mengklaim sebagai blockchain tercepat untuk bursa terdesentralisasi, dengan finalitas rendah dan order book on-chain. Dibangun dengan Cosmos SDK. Fokus pada DeFi dan aplikasi trading. Token SEI untuk gas, staking, dan tata kelola.

## Apa itu token standard ERC-20 dan ERC-721
ERC-20 adalah standar teknis untuk token fungible (dapat dipertukarkan) di Ethereum — dasar dari ribuan token yang ada (USDT, UNI, LINK, dll.). ERC-721 adalah standar untuk token non-fungible (NFT) — setiap token unik dan tidak dapat ditukar 1:1. Standar ini memastikan kompatibilitas antar dompet, bursa, dan dApps tanpa perlu integrasi kustom. Standar serupa ada di blockchain lain (SPL di Solana, BEP-20 di BNB Chain).

## Apa itu dasar-dasar order di bursa (market, limit, stop, trailing stop)
Market order: dieksekusi langsung di harga pasar saat itu. Limit order: membeli/menjual di harga tertentu atau lebih baik, menunggu pasar mencapai harga itu. Stop loss: order diaktifkan saat harga mencapai level tertentu, berubah menjadi market order untuk membatasi kerugian. Trailing stop: mirip stop loss tapi mengikuti harga bergerak menguntungkan — jika harga naik, stop ikut naik, mengunci keuntungan otomatis. Kombinasi jenis order ini adalah fondasi eksekusi trading yang terencana.