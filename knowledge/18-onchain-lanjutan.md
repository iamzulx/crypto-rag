# Metrik On-Chain Lanjutan

## Apa itu SOPR (Spent Output Profit Ratio)
SOPR mengukur rasio keuntungan/kerugian seluruh koin yang berpindah on-chain dalam periode tertentu. SOPR > 1 berarti rata-rata koin yang dipindahkan dijual dengan untung; < 1 dengan rugi. SOPR rendah (jauh di bawah 1) sering menandakan penghuni "capitulation" atau zona jenuh jual. SOPR melonjak tinggi menandakan banyak profit-taking. Metrik ini membantu membaca fase pasar.

## Apa itu dormant coin dan coin age
Dormant coin adalah koin yang tak berpindah dalam waktu lama (berbulan-bulan/tahun); "coin age" mengukur berapa lama koin tidak bergerak (jumlah koin × waktu diam). Koin lama yang mulai bergerak (dormant circulation) sering menandakan pemegang jangka panjang menjual atau aktivitas baru — bisa menjadi sinyal pasar. Ada juga metrik "coin days destroyed" yang menimbang pergerakan koin lama.

## Apa itu exchange reserve dan netflow
Exchange reserve adalah total koin yang disimpan di bursa — koin di "meja jual" potensial. Reserve naik menandakan banyak koin masuk bursa (potensi jual), turun menandakan ditarik (akumulasi/self-custody). Netflow adalah selisih masuk-keluar bursa per periode. Keduanya indikator sentimen desentra: penarikan besar (outflow) sering dibaca bullish, penyetoran besar (inflow) bearish.

## Apa itu stablecoin flow dan treasury
Stablecoin flow mengamati pergerakan stablecoin (USDT, USDC) antara bursa dan dompet. Stablecoin masuk bursa = daya beli potensial siap dipakai; keluar = pengambilan profit/status quo. Lonjakan stablecoin di bursa mendahului pembelian crypto sering dianggap sinyal bullish. Pasokan stablecoin keseluruhan (supply) juga dipantau sebagai indikator likuiditas pasar.

## Apa itu active addresses dan daily active users
Active addresses adalah jumlah alamat unik yang melakukan transaksi di blockchain dalam periode tertentu — proksi kasar aktivitas jaringan. Naik berkelanjutan menandakan adopsi; turun menandakan minat meredup. Bisa mengandung pencucilan (satu orang banyak alamat) tapi tetap metrik yang berguna dipakai bersama volume dan TVL. Bandingkan dengan harga untuk melihat apakah harga didukung aktivitas nyata.

## Apa itu bulk transfer dan whale accumulation
Bulk transfer adalah pergerakan dana dalam jumlah sangat besar (antarbursa, antar-domain, atau ke cold wallet) yang ditangkap analisis on-chain. Whale accumulation adalah akumulasi koin oleh paus (ovan whale wallet) yang bisa menjadi sinyal bullish jika terus bertambah tanpa berpindah ke bursa. Sebaliknya, whale menyetor banyak ke bursa menandakan persiapan menjual.

## Apa itu realized cap dan thermocap
Realized cap menghitung nilai pasar berdasarkan harga saat tiap koin terakhir dipindahkan — "harga suasana pemegang", bukan harga pasar. Thermocap (thermocapital) menghitung total biaya penambangan kumulatif — harga dasar produksi suplai. Membandingkan realized cap dan market cap memberi gambaran profit/loss agregat; thermocap menjadi acuan nilai batas bawah bagi aset PoW.

## Apa itu active supply dan supply held by long-term holder
Active supply adalah persentase koin yang aktif berpindah dalam jangka waktu tertentu. Suplai yang tidak aktif (HODL) menunjukkan sebagian besar pemegang menahan. Long-term holder (LTH) metrics memisahkan koin yang dipegang sangat lama; saat LTH menurun / mereka mulai menjual di dekat puncak, itu sinyal hati-hati. Jauh di bawah harga realized LTH sering area akumulasi historis.

## Apa itu MVRV Z-Score
MVRV Z-Score adalah versi ternormalisasi MVRV (market cap vs realized cap) yang memakai standar deviasi. Nilai tinggi menandakan profit rata rata pasar sangat besar (overvalued, area historis mendahului koreksi). Nilai rendah/negatif menandakan pasar merugi (undervalued, area historis bottom). Karena berbasis dasusup, MVRV Z-Score sering dipakai sebagai indikator makro siklus.

## Apa itu on-chain vs eksternal data asymmetry
Data on-chain menjawab "di mana dan siapa yang memegang serta bergeraknya dana" — industri berbeda dari data eksternal seperti harga bursa, order book, atau berita. Kombinasi keduanya (on-chain + price + sentiment) memberi gambaran lebih utuh. Dasar analisis keju: on-chain mengukur keadaan jaringan, harga mengukur ekspektasi pasar, sentimen mengukur emosi pelaku.