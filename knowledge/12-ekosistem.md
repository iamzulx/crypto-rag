# Konsep Lanjutan Ekosistem

## Apa itu restaking dan LRT
Restaking adalah memakai kembali ETH yang sudah di-stake untuk mengamankan protokol lain, memberi lapisan hasil tambahan. EigenLayer adalah pelopor restaking di Ethereum. LRT (Liquid Restaking Token) adalah token yang mewakili posisi restaking namun tetap likuid, mirip LST tapi untuk restaking. Menawarkan yield lebih tinggi dengan risiko lebih kompleks (slashing berlapis, ketergantungan protokol).

## Apa itu LST (Liquid Staking Token)
LST adalah token yang mewakili aset yang di-stake tetapi tetap bisa diperdagangkan atau dipakai di DeFi. Contoh: stETH (Lido), rETH (Rocket Pool). LST mengatasi masalah likuiditas staking tradisional — pengguna dapat reward staking sekaligus tetap bisa memakai modalnya. Risiko: depeg LST dari aset dasar, dan risiko protokol penerbit.

## Apa itu modular blockchain dan Data Availability layer
Blockchain modular memisahkan fungsi-fungsi (eksekusi, konsensus, ketersediaan data, settlement) ke lapisan berbeda, berbeda dengan blockchain monolitik yang menangani semua sendiri. DA (Data Availability) layer seperti Celestia menyediakan lapisan khusus untuk memastikan data transaksi tersedia dan bisa diverifikasi, menurunkan biaya bagi rollup. Pendekatan modular dianggap arah skalabilitas masa depan.

## Apa itu rollup, optimistic rollup, dan zk-rollup
Rollup adalah solusi Layer 2 yang memproses transaksi di luar rantai utama lalu mengirim ringkasannya ke Layer 1. Optimistic rollup (Arbitrum, Optimism) mengasumsikan transaksi valid dan memberi jendela waktu untuk sanggahan (fraud proof) — lebih murah tapi penarikan lebih lambat. ZK-rollup (zkSync, Starknet) memakai bukti kriptografis (zero-knowledge proof) untuk membuktikan validitas — lebih aman dan cepat final, tapi teknis lebih kompleks.

## Apa itu wrapped token
Wrapped token adalah representasi sebuah aset di blockchain lain, dipatok 1:1 dengan aset aslinya. Contoh: WBTC (Bitcoin terbungkus di Ethereum), WETH (ETH yang mengikuti standar ERC-20). Memungkinkan aset dari satu chain dipakai di ekosistem chain lain, terutama di DeFi. Bergantung pada kustodian atau smart contract yang menyimpan aset asli.

## Apa itu governance token dan DAO
Governance token memberi pemegangnya hak suara atas keputusan sebuah protokol (perubahan parameter, penggunaan treasury, dll.). DAO (Decentralized Autonomous Organization) adalah organisasi yang dikelola komunitas lewat voting on-chain memakai governance token, tanpa struktur manajemen terpusat. Contoh keputusan: UNI untuk Uniswap, AAVE untuk Aave. Tantangannya partisipasi rendah dan konsentrasi suara di whale.

## Apa itu tokenisasi RWA lanjutan
Tokenisasi RWA membawa aset dunia nyata ke blockchain: surat utang negara AS (US Treasury), properti, kredit swasta, komoditas. Ini tren besar karena menghadirkan yield "dunia nyata" yang stabil ke DeFi dan membuka akses ke aset yang biasanya sulit dijangkau. Pemain besar seperti BlackRock (dana BUIDL) masuk ke ruang ini. Tantangan: kepatuhan regulasi dan kepercayaan pada penerbit off-chain.

## Apa itu airdrop farming dan points program
Airdrop farming adalah strategi aktif memakai protokol baru (trading, menyediakan likuiditas, bridging) dengan harapan mendapat airdrop token saat proyek diluncurkan. Banyak proyek kini memakai "points program" — sistem poin yang mencatat aktivitas pengguna sebelum token rilis, sebagai dasar alokasi airdrop. Berisiko: waktu dan biaya gas terbuang bila airdrop kecil atau tidak ada.

## Apa itu account abstraction
Account abstraction (ERC-4337 di Ethereum) membuat dompet crypto lebih ramah pengguna: memungkinkan fitur seperti membayar gas dengan token apa pun, transaksi tanpa gas (disponsori), pemulihan sosial (social recovery) tanpa seed phrase, dan batasan transaksi. Tujuannya menurunkan hambatan adopsi agar sebaik pengalaman aplikasi web biasa.

## Apa itu narrative dalam siklus crypto
Narrative (narasi) adalah tema atau tren yang menarik perhatian dan modal pada periode tertentu, mis. DeFi (2020), NFT (2021), AI coins, RWA, memecoin, DePIN. Modal cenderung berputar antar-narasi (rotasi sektor). Mengenali narasi yang sedang naik membantu memahami arah aliran dana, meski mengejar narasi terlambat berisiko membeli di puncak hype.
