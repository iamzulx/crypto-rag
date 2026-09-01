# Metrik On-Chain Lanjutan dan Strategi Derivatif

## Apa itu NUPL (Net Unrealized Profit/Loss)
NUPL adalah metrik on-chain yang mengukur profit atau rugi bersih belum terealisasi dari seluruh pemegang koin — dihitung dari selisih market cap dengan realized cap, dibagi market cap. Skala: Deep Capitulation (NUPL < 0), Capitulation (0-0.25), Hope/Fear (0.25-0.5), Belief/Denial (0.5-0.75), Euphoria/Greed (> 0.75). Secara historis, area Deep Capitulation adalah zona beli terbaik, dan Euphoria adalah zona jual. Alat pembaca siklus jangka panjang.

## Apa itu age consumed dan coin days destroyed
Age consumed (atau coin days destroyed) mengukur jumlah hari koin tidak bergerak dikalikan koin yang dipindahkan. Metrik ini menimbang berat pergerakan koin lama — pemindahan koin yang tidak aktif 1 tahun lebih berarti daripada koin yang dipindahkan kemarin. Lonjakan besar menandakan koin lama (long-term holder) mulai bergerak — bisa sinyal distribusi dekat puncak, atau pengiriman dompet dingin.

## Apa itu address cohort
Address cohort adalah pengelompokan dompet berdasarkan umur kepemilikan (short-term holder vs long-term holder) atau ukuran saldo (retail, dolphin, shark, whale). Analisis cohort memisahkan perilaku pemegang baru dari lama: short-term holder menjual saat panik (bisa dipakai buy signal di bottom), long-term holder menjual dekat puncak (sinyal koreksi). Cohort juga mengidentifikasi domepet "smart money".

## Apa itu PE ratio dan Price-to-Sales untuk crypto
Karena crypto tidak punya laba (kecuali protokol dengan revenue), metrik valuasi khas saham disesuaikan: Price-to-Sales (P/S) = market cap token dibagi pendapatan tahunan protokol (fee). P/S tinggi menandakan token overvalued relatif terhadap utilitas; rendah berarti undervalued. Token dengan revenue besar tapi market cap kecil dianggap "murah fundamental". DefiLlama menyediakan data fee/protocol revenue.

## Apa itu funding rate arbitrage
Funding rate arbitrage adalah strategi memanen selisih funding rate antar bursa: short perpetual di bursa dengan funding positif tinggi (menerima funding) sambil membeli spot, atau sebaliknya. Income berasal dari funding yang dibayarkan trader lain, bukan dari arah harga. Strategi ini lebih aman dari directional trading tapi masih berisiko: basis melebar, margin call saat spike, dan biaya transfer.

## Apa itu basis trade bot
Basis trade bot adalah program otomatis yang menjalankan strategi cash-and-carry (beli spot + short futures) secara terus-menerus, memantau basis, membuka/menutup posisi ketika basis menguntungkan. Bot ini mengelola margin, rebalancing, dan eksekusi cepat yang sulit dilakukan manual. Platform seperti Ethena memakai mekanisme serupa dalam skala besar. Bagi ritel, membuat basis bot sendiri butuh pemahaman risiko yang mendalam.

## Apa itu token distribution analysis
Token distribution analysis adalah mempelajari bagaimana suplai token terdistribusi: berapa persen dipegang top 10/100 dompet, berapa banyak di exchange vs cold wallet, dan bagaimana sebaran di antara tim/investor/komunitas. Distribusi sehat = tersebar merata dengan dominasi tidak terlalu tinggi. Distribusi buruk = 10 dompet menguasai >50% suplai (risiko manipulasi dan dump). Alat: Nansen, Arkham, Bubblemaps.

## Apa itu smart contract security audit checklist
Checklist keamanan smart contract sebelum memercayai protokol: (1) Sudah diaudit oleh firma bereputasi (CertiK, Trail of Bits, OpenZeppelin, Quantstamp)? (2) Berapa lama sudah berjalan tanpa insiden? (3) Apakah ada bug bounty program aktif? (4) Apakah admin key multisig dengan timelock? (5) Apakah ada upgrade mechanism dan siapa yang bisa upgrade? (6) Likuiditas dikunci? (7) Apakah oracles terdesentralisasi? Lebih banyak "ya" = lebih aman, tapi tidak ada yang 100%.

## Apa itu multisig dan cold wallet multisig
Multisig (multi-signature) adalah dompet yang membutuhkan beberapa tanda tangan (mis. 3 dari 5) untuk mengirim dana — tidak bisa satu orang saja. Cold wallet multisig menggabungkan keamanan hardware wallet dengan mekanisme multisig — standar keamanan tertinggi untuk treasury DAO, protokol, dan investor institusi. Tantangannya: kehilangan akses ke cukup banyak kunci berarti dana hilang permanen.

## Apa itu hardware wallet dan cara memilihnya
Hardware wallet adalah perangkat fisik (Ledger, Trezor, Coldcard, BitBox) yang menyimpan private key offline. Pemilihan mempertimbangkan: chip keamanan (secure element), dukungan jaringan/token, open-source vs closed-source firmware, reputasi, dan harga. Beli hanya dari resmi (jangan bekas/marketplace), verifikasi perangkat saat setup. Hardware wallet adalah standar emas untuk simpanan jangka panjang.

## Apa itu crypto loan dan credit on-chain
Crypto loan adalah pinjaman yang dijamin aset kripto (overcollateralized, seperti di Aave/Compound) atau tanpa agunan (undercollateralized, untuk institusi terpercaya). Credit scoring on-chain memakai riwayat transaksi on-chain untuk menilai kelayakan kredit — konsep "DeFi 2.0" yang memungkinkan pinjaman lebih efisien. Risiko: likuidasi saat harga agunan turun, dan smart contract risk.

## Apa itu korelasi Bitcoin dengan emas
Bitcoin sering dijuluki "emas digital" karena sifat suplai terbatas, tapi korelasi dengan emas fisik bervariasi — kadang searah (safe haven narrative), kadang lebih mengikuti Nasdaq. Di era institusi (post-ETF), Bitcoin makin sering diperdagangkan sebagai aset berisiko, bukan safe haven. Investor yang menganggap BTC sebagai pengganti emas perlu sadar bahwa korelasi tidak selalu konsisten.