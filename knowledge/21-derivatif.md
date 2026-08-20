# Mekanisme Derivatif dan Perdagangan

## Apa itu futures basis dan annualized basis
Futures basis adalah selisih antara harga futures/perp dengan harga spot aset yang sama. Basis positif berarti futures diperdagangkan lebih mahal dari spot (premium), negatif berarti lebih murah (diskonto). Annualized basis menghitung selisih itu seolah-olah bunga tahunan (multiply dengan periode). Basis adalah salah satu indikator paling dipakai analis derivatif pembaca "earnings yield" pasar dan menarik dana carry trade.

## Apa itu contango dan backwardation
Contango adalah kondisi di mana harga futures lebih tinggi dari harga spot yang diperkirakan naik (basis positif) — menandakan ekspektasi normal harga melanjutkan atau premi carry. Backwardation adalah kebalikannya: futures lebih murah dari spot (basis negatif), menandakan ekspektasi turun atau tekanan jual instan. Structure berjangka ini banyak dibaca institusi untuk sentimen dan alokasi.

## Apa itu basis trade dan cash-and-carry
Basis trade (cash-and-carry) adalah arbitrase dengan membeli aset spot dan menjual posisi short futures/perp yang sama secara bersamaan. Trader "mengunci" selisih basis sebagai keuntungan bebas risiko (selama tidak ada koreksi ekor). Ini mekanisme terbesar di pasar derivatif dan mesin di belakang Ethena/USDe. Risikonya: basis melebar/turun, biaya, dan margin.

## Apa itu delta neutral
Delta neutral adalah portofolio tanpa eksposur arah harga: kombinasi spot + short futures (atau opsi) yang membuat untung/rugi tidak bergantung pada naik-turunnya harga pasar. Dipakai institusi untuk memanen funding/basis, sebagai strategi market neutral, dan dasar stablecoin sintetis seperti USDe. Untungnya deterministik dari beda suku bunga; kerugiannya likuidasi bila margin tidak cukup saat volatilitas ekstrem.

## Apa itu market making
Market making adalah menyediakan dua sisi order book (bid dan ask) secara terus-menerus untuk memanen selisih spread. Market maker menanggung dua risiko: inventory risk (terjerat posisi tak diinginkan) dan adverse selection (dimanfaatkan trader yang tahu info lebih). Di bursa terpusat ini profesi profesional; di DEX ditiru lewat liquidity pool. Likuiditas pasar hidup karena market maker.

## Apa itu concentrated liquidity dan strategi LP
Concentrated liquidity (Uniswap v3) adalah menaruh likuiditas dalam rentang harga tertentu alih-alih di seluruh rentang 0-infinity, sehingga modal terpakai lebih efisien dan yield per dolar lebih tinggi — dengan risiko rentang keluar dan likuiditas tak aktif. Strategi LP berkisar memilih range lebar/sempit vs impermanent loss, dan memindahkan range mengikuti harga (rebalancing aktif).

## Apa itu opsi crypto dan call put
Opsi (option) adalah kontrak memberi hak (bukan kewajiban) membeli (call) atau menjual (put) aset di harga tertentu (strike) sebelum/tepat waktu tertentu. Pembeli bayar premium, penjual menerima premium tapi menanggung kewajiban. Di crypto, Deribit adalah bursa opsi terbesar. Opsi dipakai hedging (asuransi harga), spekulasi dengan leverage halus, dan strategi covered call.

## Apa itu implied volatility dan Greeks
Implied volatility (IV) adalah volatilitas yang terkandung dalam harga opsi — ukuran ekspektasi pasar akan pergerakan mendatang. Greeks adalah sensitivitas harga opsi: delta (arah), gamma (laju perubahan delta), theta (bosan waktu), vega (sensitif IV). IV crush adalah runtuhnya IV setelah event besar selesai (hasil pemilu, halving), membuat harga opsi turun tajam — perangkap umum pemegang opsi.

## Apa itu taker buy ratio dan CVD
Taker buy/sell ratio adalah perbandingan order aktif (taker) sisi beli vs jual dalam periode tertentu — sinyal apakah tekanan datang dari pembeli atau penjual agresif. CVD (Cumulative Volume Delta) adalah akumulasi selisih volume buy dan sell dari waktu ke waktu, membaca tekanan beli/jual bersih di balik pergerakan harga. Keduanya menguatkan analisis candle dengan data order flow.

## Apa itu liquidation heatmap
Liquidation heatmap adalah visualisasi konsentrasi level likuidasi (harga di mana posisi leverage akan ditutup paksa) di seluruh pasar derivatif. Area dengan kepadatan likuidasi tinggi menjadi "magnet" harga: saat harga mendekat, cascade likuidasi memicu pergerakan tajam. Dipakai menempatkan stop loss dan memperkirakan target volatilitas. Sumber populer: Coinglass, Hyblock.

## Apa itu options expiry dan max pain
Options expiry adalah waktu berakhirnya kontrak opsi (mingguan/bulanan) ketika posisi dihitung dan efek pasar terasa. Max pain adalah tingkat harga di mana jumlah pemegang yang merugi paling besar — teori bahwa harga cenderung "ditarik" ke level ini saat expiry karena pembuat pasar mengoptimalkan. Efek ini paling terasa menjelang expiry besar dan sering menggerakkan harga berseberangan dengan ekspektasi.