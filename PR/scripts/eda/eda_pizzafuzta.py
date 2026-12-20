# -*- coding: utf-8 -*-
"""
EDA Penjualan Pizza Fuzta: Karah vs Medokan

Analisis menggunakan data PostgreSQL:
mart.stg_transaksi_bersih

Mencakup:
1. Pertanyaan bisnis
2. EDA omzet, transaksi, dan produk terlaris
3. Tren penjualan dan pola musiman
4. Perbandingan performa antarcabang
5. Visualisasi dan rekomendasi bisnis

> **Versi data:** CSV gabungan terbaru (Karah 9.647 + Medokan 4.697 = 14.344 transaksi). Sudah memuat: 10 No Transaksi ganda Karah dihapus, kode outlet Medokan `03`, jenis order Medokan `Normal` menjadi `Bungkus`, dan kolom `Sumber Data` (Karah / Historis / Dummy).

> Letakkan notebook ini satu folder dengan file CSV, atau ubah `PATH_DATA` di sel konfigurasi.

## 1. Pertanyaan Bisnis

**A. Omzet**
- A1. Berapa total omzet, jumlah transaksi, dan rata-rata nilai transaksi (AOV) tiap cabang?
- A2. Dari jenis order dan metode pembayaran apa omzet paling banyak datang?

**B. Produk terlaris**
- B1. Produk apa yang paling banyak terjual secara keseluruhan dan di tiap cabang?
- B2. Kategori dan ukuran pizza apa yang paling diminati?
- B3. Seberapa terkonsentrasi penjualan pada beberapa produk saja?

**C. Tren penjualan**
- C1. Bagaimana tren omzet dan jumlah transaksi per bulan?
- C2. Adakah pola musiman (bulan), hari, dan jam ramai?
- C3. Apakah tren terbaru naik atau turun?

**D. Performa cabang**
- D1. Cabang mana yang lebih unggul pada periode yang sama (apple-to-apple)?
- D2. Apa perbedaan karakter penjualan (channel, produk, nilai transaksi) antara Karah dan Medokan?

Bagian 9 menjawab pertanyaan-pertanyaan ini dalam bentuk rekomendasi bisnis.

## 0. Import & Konfigurasi
"""

import ast
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from IPython.display import display
from sqlalchemy import text
from config.database import engine

sns.set_theme(style='whitegrid', context='notebook')
plt.rcParams['figure.dpi'] = 110
pd.set_option('display.width', 220)
pd.set_option('display.max_columns', 30)

# ==========================================
# KONFIGURASI EDA
# ==========================================

KARAH = 'Pizza Fuzta Karah'
MEDOKAN = 'Pizza Fuzta Medokan'

WARNA = {
    KARAH: '#D1495B',
    MEDOKAN: '#2E86AB'
}

MULAI_BANDING = '2025-08-01'
GUNAKAN_DUMMY = True

HARI = [
    'Senin', 'Selasa', 'Rabu', 'Kamis',
    'Jumat', 'Sabtu', 'Minggu'
]

# ==========================================
# LOAD DATA DARI POSTGRESQL
# ==========================================

query = """
SELECT
    no_transaksi,
    waktu_order,
    waktu_bayar,
    outlet,
    produk,
    jenis_order,
    sisa_tagihan_rp,
    total_penjualan_rp,
    metode_pembayaran,
    bayar,
    order_type,
    kombinasi,
    persen_sisa,
    sumber_data
FROM mart.stg_transaksi_bersih
"""

df = pd.read_sql(query, engine)

# ==========================================
# PENYESUAIAN NAMA KOLOM
# Agar kompatibel dengan kode EDA lama
# ==========================================

df = df.rename(columns={
    'no_transaksi': 'No Transaksi',
    'waktu_order': 'Waktu Order',
    'waktu_bayar': 'Waktu Bayar',
    'outlet': 'Outlet',
    'produk': 'Produk',
    'jenis_order': 'Jenis Order',
    'sisa_tagihan_rp': 'Sisa Tagihan (Rp)',
    'total_penjualan_rp': 'Total Penjualan (Rp)',
    'metode_pembayaran': 'Metode Pembayaran',
    'bayar': 'Bayar',
    'order_type': 'Order Type',
    'kombinasi': 'Kombinasi',
    'persen_sisa': 'Persen Sisa',
    'sumber_data': 'Sumber Data'
})

# ==========================================
# PREPROCESSING WAKTU
# ==========================================

df['Waktu Order'] = pd.to_datetime(df['Waktu Order'])

if not GUNAKAN_DUMMY:
    df = df[
        ~df['Sumber Data'].astype(str).str.contains(
            'dummy', case=False, na=False
        )
    ].copy()

df['Tanggal'] = df['Waktu Order'].dt.normalize()
df['Bulan'] = (
    df['Waktu Order'].dt.to_period('M').dt.to_timestamp()
)
df['Tahun'] = df['Waktu Order'].dt.year
df['Hari'] = df['Waktu Order'].dt.day_of_week.map(
    dict(enumerate(HARI))
)
df['Jam'] = df['Waktu Order'].dt.hour

omzet = 'Total Penjualan (Rp)'

print("Data berhasil ditarik dari PostgreSQL!")
print(f"Jumlah baris: {len(df):,}")
print(f"Jumlah kolom: {len(df.columns)}")
print(f"Periode data: {df['Waktu Order'].min()} sampai {df['Waktu Order'].max()}")

display(df.head())

print("Distribusi Outlet:")
display(df['Outlet'].value_counts(dropna=False))

print("\nDistribusi Sumber Data:")
display(df['Sumber Data'].value_counts(dropna=False))

print("\nTipe Data:")
display(df.dtypes)

print("\nInformasi Data:")
display(df.describe(include='all').T)

# Parse Produk x Kombinasi menjadi satu baris per produk (untuk analisis produk)
def parse_kombinasi(s):
    v = ast.literal_eval(s)
    return v if isinstance(v, tuple) else (v,)

df['produk_list'] = df['Produk'].str.split(', ')
df['qty_list']    = df['Kombinasi'].map(parse_kombinasi)

sama = df['produk_list'].map(len) == df['qty_list'].map(len)
print('Transaksi dengan jumlah produk != jumlah Kombinasi:', (~sama).sum())

items = (df.loc[sama, ['No Transaksi','Outlet','Bulan','Jenis Order','produk_list','qty_list']]
           .explode(['produk_list','qty_list'])
           .rename(columns={'produk_list':'produk','qty_list':'qty'}))
items['qty'] = items['qty'].astype(int)

# Kategori produk berbasis kata kunci
def kategori(p):
    if p.startswith('kombo'): return 'Kombo'
    if p.startswith('burger'): return 'Burger'
    if p.startswith(('add on','extra')): return 'Add-on / Extra'
    if any(k in p for k in ['air mineral','teh','tebs','fruit tea','golda','lemon tea','coffee','cool ','frutti','fruties','kopi']):
        return 'Minuman'
    if any(k in p for k in ['roti','snack','cookies','crunchy','mochi','kacang','kokomi','usus','grosir']):
        return 'Snack / Roti / Dessert'
    return 'Pizza'

items['kategori'] = items['produk'].map(kategori)
items['ukuran'] = np.where((items['kategori']=='Pizza') & items['produk'].str.contains(r'\s(?:s|m|l)$'),
                           items['produk'].str[-1].str.upper(), None)
print(items['kategori'].value_counts())
items.head()

"""## 3. Gambaran Data & Kualitas Data"""

ringkas = df.groupby('Outlet').agg(
    mulai=('Waktu Order','min'), akhir=('Waktu Order','max'),
    hari_aktif=('Tanggal','nunique'), transaksi=('No Transaksi','count'))
display(ringkas)
print('Nilai kosong per kolom:'); print(df.isna().sum()[lambda s: s>0] if df.isna().any().any() else 'tidak ada')
display(pd.crosstab(df['Sumber Data'], df['Outlet']))
# Cek integritas versi data terbaru
print('No Transaksi ganda:', df['No Transaksi'].duplicated().sum())
kode = df['No Transaksi'].str.split('/').str[1]
display(pd.crosstab(kode, df['Outlet']).rename_axis('Kode outlet di No Transaksi'))
print('ID dipakai lebih dari satu outlet:', (df.groupby('No Transaksi')['Outlet'].nunique() > 1).sum())

def rp(nilai):
    if pd.isna(nilai):
        return "Rp 0"
    return f"Rp {nilai:,.0f}".replace(",", ".")

# Distribusi nilai transaksi + outlier
q1, q3 = df[omzet].quantile([.25,.75]); batas = q3 + 3*(q3-q1)
print('Batas outlier (Q3 + 3xIQR):', rp(batas))
print('Transaksi di atas batas   :', (df[omzet] > batas).sum())
display(df.nlargest(5, omzet)[['No Transaksi','Outlet','Produk','Jenis Order',omzet]])

fig, ax = plt.subplots(1, 2, figsize=(13, 4))
for o in [KARAH, MEDOKAN]:
    ax[0].hist(df.loc[df.Outlet==o, omzet].clip(upper=df[omzet].quantile(.99)), bins=40, alpha=.6, label=o, color=WARNA[o])
ax[0].set_title('Distribusi nilai transaksi (dipotong persentil 99)'); ax[0].legend()
ax[0].xaxis.set_major_formatter(mtick.FuncFormatter(lambda x,p: f'{x/1000:,.0f} rb'))
sns.boxplot(data=df, x='Outlet', y=omzet, palette=WARNA, ax=ax[1], showfliers=False, hue='Outlet', legend=False)
ax[1].set_title('Boxplot nilai transaksi (tanpa outlier)'); ax[1].yaxis.set_major_formatter(mtick.FuncFormatter(lambda x,p: f'{x/1000:,.0f} rb'))
plt.tight_layout(); plt.show()

"""**Catatan kualitas data**
- Waktu transaksi Medokan hanya berisi tanggal (jam `00:00:00`), sehingga analisis **jam ramai hanya untuk Karah**.
- Pada Medokan, satu transaksi dibentuk dari pengelompokan baris produk (perkiraan), sehingga jumlah transaksi dan AOV Medokan bersifat perkiraan.
- Transaksi bernilai sangat besar tidak dibuang, karena bisa jadi pesanan besar yang sah.- Medokan tidak membedakan makan di tempat dan bungkus, sehingga semua order offline Medokan tercatat `Bungkus`. Karena itu perbandingan `Lainnya` vs `Bungkus` antarcabang tidak setara; gunakan pembagian channel offline vs ojol.
- Karah April-Mei 2024 tampak tidak lengkap (Mei 2024 hanya Rp 0,9 jt).

## 4. Omzet & Transaksi
"""
def fmt_jt(nilai, posisi=None):
    if pd.isna(nilai):
        return "0 jt"

    return (
        f"{nilai / 1_000_000:,.1f} jt"
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )

kpi = df.groupby('Outlet').agg(
    omzet=(omzet,'sum'), transaksi=('No Transaksi','count'),
    aov=(omzet,'mean'), median=(omzet,'median'))
kpi['porsi_omzet_%'] = kpi['omzet'] / kpi['omzet'].sum() * 100
total = pd.DataFrame({'omzet':[df[omzet].sum()], 'transaksi':[len(df)], 'aov':[df[omzet].mean()], 'median':[df[omzet].median()], 'porsi_omzet_%':[100.0]}, index=['TOTAL'])
kpi_tampil = pd.concat([kpi, total])
display(kpi_tampil.style.format({'omzet':'{:,.0f}','transaksi':'{:,.0f}','aov':'{:,.0f}','median':'{:,.0f}','porsi_omzet_%':'{:.1f}'}))

fig, ax = plt.subplots(1, 3, figsize=(14, 4))
for a, kolom, judul, f in zip(ax, ['omzet','transaksi','aov'], ['Total omzet','Jumlah transaksi','Rata-rata nilai transaksi (AOV)'],
                               [fmt_jt, None, lambda x,p: f'{x/1000:,.0f} rb']):
    a.bar(kpi.index.str.replace('Pizza Fuzta ',''), kpi[kolom], color=[WARNA[o] for o in kpi.index])
    a.set_title(judul)
    if f: a.yaxis.set_major_formatter(mtick.FuncFormatter(f))
plt.tight_layout(); plt.show()

# Omzet per jenis order dan metode pembayaran (komposisi per outlet)
def komposisi(kolom, judul):
    pt = df.pivot_table(index='Outlet', columns=kolom, values=omzet, aggfunc='sum', fill_value=0)
    pct = pt.div(pt.sum(axis=1), axis=0) * 100
    return pt, pct

for kolom, judul in [('Jenis Order','Komposisi omzet per jenis order'), ('Metode Pembayaran','Komposisi omzet per metode pembayaran')]:
    pt, pct = komposisi(kolom, judul)
    display(pct.round(1).T.rename_axis(judul + ' (%)'))
    pct.rename(index=lambda s: s.replace('Pizza Fuzta ','')).plot(kind='barh', stacked=True, figsize=(11, 3.2), colormap='tab20')
    plt.title(judul + ' (%)'); plt.xlabel('% omzet'); plt.legend(bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=8)
    plt.tight_layout(); plt.show()

# Share channel online (ojol) per outlet
df['Channel'] = np.where(df['Jenis Order'].str.startswith('Ojek'), 'Online (Ojol)', 'Offline (Lainnya/Bungkus)')
ch = df.pivot_table(index='Outlet', columns='Channel', values=omzet, aggfunc='sum')
display((ch.div(ch.sum(axis=1), axis=0)*100).round(1))

"""## 5. Tren Penjualan"""

bln = df.groupby(['Bulan','Outlet']).agg(omzet=(omzet,'sum'), transaksi=('No Transaksi','count'), aov=(omzet,'mean')).reset_index()

fig, ax = plt.subplots(3, 1, figsize=(13, 11), sharex=True)
for a, kolom, judul, f in zip(ax, ['omzet','transaksi','aov'], ['Omzet bulanan','Transaksi bulanan','AOV bulanan'],
                               [fmt_jt, None, lambda x,p: f'{x/1000:,.0f} rb']):
    for o in [KARAH, MEDOKAN]:
        s = bln[bln.Outlet==o]
        a.plot(s['Bulan'], s[kolom], marker='o', ms=4, label=o, color=WARNA[o])
    a.set_title(judul); a.legend()
    if f: a.yaxis.set_major_formatter(mtick.FuncFormatter(f))
plt.tight_layout(); plt.show()

# Bulan dengan omzet janggal rendah (kemungkinan data tidak lengkap)
for o in [KARAH, MEDOKAN]:
    s = bln[bln.Outlet==o].set_index('Bulan')['omzet']
    rendah = s[s < s.median()*0.5]
    print(o, '-> bulan di bawah 50% median:', [d.strftime('%b %Y') for d in rendah.index])

# Pola musiman Karah: omzet per bulan kalender, per tahun
kb = df[df.Outlet==KARAH].pivot_table(index=df['Waktu Order'].dt.month, columns='Tahun', values=omzet, aggfunc='sum')
kb.index.name = 'Bulan ke-'
plt.figure(figsize=(8, 5))
sns.heatmap(kb/1e6, annot=True, fmt='.1f', cmap='YlOrRd', cbar_kws={'label':'Omzet (juta Rp)'})
plt.title('Karah - omzet per bulan kalender (juta Rp)'); plt.tight_layout(); plt.show()

# Rata-rata omzet harian menurut hari dalam seminggu (dihitung dari hari yang ada transaksinya)
harian = df.groupby(['Outlet','Tanggal']).agg(omzet=(omzet,'sum')).reset_index()
harian['Hari'] = harian['Tanggal'].dt.day_of_week.map(dict(enumerate(HARI)))
hr = harian.pivot_table(index='Hari', columns='Outlet', values='omzet', aggfunc='mean').reindex(HARI)
hr.rename(columns=lambda s: s.replace('Pizza Fuzta ','')).plot(kind='bar', figsize=(10, 4), color=[WARNA[KARAH], WARNA[MEDOKAN]])
plt.title('Rata-rata omzet harian per hari'); plt.xticks(rotation=0); plt.gca().yaxis.set_major_formatter(mtick.FuncFormatter(fmt_jt)); plt.ylabel('')
plt.tight_layout(); plt.show()
display((hr/1e3).round(0).rename_axis('Rata-rata omzet harian (ribu Rp)'))

# Jam ramai (hanya Karah, karena Medokan tidak punya jam)
jam = df[df.Outlet==KARAH].groupby('Jam').agg(transaksi=('No Transaksi','count'), omzet=(omzet,'sum'))
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
ax[0].bar(jam.index, jam['transaksi'], color=WARNA[KARAH]); ax[0].set_title('Karah - jumlah transaksi per jam'); ax[0].set_xlabel('Jam')
ax[1].bar(jam.index, jam['omzet'], color=WARNA[KARAH]); ax[1].set_title('Karah - omzet per jam'); ax[1].set_xlabel('Jam')
ax[1].yaxis.set_major_formatter(mtick.FuncFormatter(fmt_jt))
plt.tight_layout(); plt.show()
print('Jam tersibuk (transaksi):', jam['transaksi'].nlargest(3).index.tolist())

# Tren terbaru: 3 bulan terakhir vs 3 bulan sebelumnya
terakhir = df['Bulan'].max()
b3  = pd.date_range(end=terakhir, periods=3, freq='MS')
b3p = pd.date_range(end=b3[0] - pd.offsets.MonthBegin(1), periods=3, freq='MS')
t = pd.DataFrame({
    '3 bln terakhir': df[df.Bulan.isin(b3)].groupby('Outlet')[omzet].sum(),
    '3 bln sebelumnya': df[df.Bulan.isin(b3p)].groupby('Outlet')[omzet].sum()})
t['perubahan_%'] = (t.iloc[:,0]/t.iloc[:,1]-1)*100
print('Periode terakhir:', b3[0].strftime('%b %Y'), '-', b3[-1].strftime('%b %Y'), '| sebelumnya:', b3p[0].strftime('%b %Y'), '-', b3p[-1].strftime('%b %Y'))
t.style.format({'3 bln terakhir':'{:,.0f}','3 bln sebelumnya':'{:,.0f}','perubahan_%':'{:+.1f}'})

# Cek: apakah tren terbaru Medokan dipengaruhi data Dummy?
mk = df[df.Outlet==MEDOKAN].pivot_table(
    index='Bulan',
    columns='Sumber Data',
    values=omzet,
    aggfunc=['count','mean']
).round(0)

display(mk.tail(8))

mask_dummy = (
    (df['Outlet'] == MEDOKAN) &
    (df['Bulan'].isin(b3))
)

share_dummy = (
    df.loc[mask_dummy, 'Sumber Data']
    .str.contains('dummy', case=False, na=False)
    .mean() * 100
)

print(f'Porsi transaksi Dummy pada 3 bulan terakhir Medokan: {share_dummy:.0f}%')

aov_src = df[df.Outlet==MEDOKAN].groupby('Sumber Data')[omzet].mean()
print('AOV Medokan per sumber data:', aov_src.round(0).to_dict())

"""## 6. Produk Terlaris"""

top = items.groupby('produk')['qty'].sum().sort_values(ascending=False)
top10 = top.head(10)
plt.figure(figsize=(9, 4.5))
plt.barh(top10.index[::-1], top10.values[::-1], color='#6C757D')
plt.title('10 produk terlaris (jumlah terjual, gabungan)'); plt.xlabel('Qty')
plt.tight_layout(); plt.show()

per_outlet = items.pivot_table(index='produk', columns='Outlet', values='qty', aggfunc='sum', fill_value=0)
fig, ax = plt.subplots(1, 2, figsize=(14, 4.5))
for a, o in zip(ax, [KARAH, MEDOKAN]):
    s = per_outlet[o].sort_values(ascending=False).head(10)
    a.barh(s.index[::-1], s.values[::-1], color=WARNA[o]); a.set_title('Top 10 - ' + o)
plt.tight_layout(); plt.show()

# Kategori & ukuran
kat = items.pivot_table(index='Outlet', columns='kategori', values='qty', aggfunc='sum', fill_value=0)
katp = kat.div(kat.sum(axis=1), axis=0)*100
display(katp.round(1).T.rename_axis('Porsi qty per kategori (%)'))

uk = items.dropna(subset=['ukuran']).pivot_table(index='Outlet', columns='ukuran', values='qty', aggfunc='sum', fill_value=0)[['S','M','L']]
ukp = uk.div(uk.sum(axis=1), axis=0)*100
display(ukp.round(1).rename_axis('Porsi ukuran pizza (%)'))

fig, ax = plt.subplots(1, 2, figsize=(13, 3.8))
katp.rename(index=lambda s: s.replace('Pizza Fuzta ','')).plot(kind='barh', stacked=True, ax=ax[0], colormap='Set2'); ax[0].set_title('Porsi qty per kategori (%)'); ax[0].legend(fontsize=7, bbox_to_anchor=(1,1))
ukp.rename(index=lambda s: s.replace('Pizza Fuzta ','')).plot(kind='barh', stacked=True, ax=ax[1], color=['#F4A261','#E76F51','#9B2226']); ax[1].set_title('Porsi ukuran pizza (%)')
plt.tight_layout(); plt.show()

# Konsentrasi penjualan (Pareto)
cum = top.cumsum()/top.sum()*100
n80 = int((cum < 80).sum() + 1)
print(f'Total produk berbeda: {len(top)} | produk yang menyumbang 80% qty: {n80} ({n80/len(top)*100:.0f}%)')
print(f'10 produk teratas menyumbang {cum.iloc[9]:.1f}% dari total qty')
plt.figure(figsize=(9, 3.8)); plt.plot(range(1, len(cum)+1), cum.values, color='#264653'); plt.axhline(80, ls='--', c='grey'); plt.axvline(n80, ls='--', c='grey')
plt.title('Kurva Pareto penjualan produk'); plt.xlabel('Jumlah produk (urut terlaris)'); plt.ylabel('% kumulatif qty')
plt.tight_layout(); plt.show()

ekor = top[top < top.sum()*0.001]
print(f'Produk dengan kontribusi < 0,1% qty: {len(ekor)} produk ->', ekor.index.tolist())

# Produk dan perilaku belanja: item per transaksi dan transaksi yang memuat minuman
per_trx = items.groupby(['Outlet','No Transaksi']).agg(item=('qty','sum'), jenis=('produk','nunique'), ada_minuman=('kategori', lambda s: (s=='Minuman').any()))
display(per_trx.groupby('Outlet').agg(rata2_item=('item','mean'), rata2_jenis_produk=('jenis','mean'), persen_ada_minuman=('ada_minuman', lambda s: s.mean()*100)).round(2))

"""## 7. Performa Antarcabang (Apple-to-Apple)

Karah punya data sejak April 2024, sedangkan Medokan baru sejak akhir Juli 2025. Agar adil, perbandingan dilakukan hanya pada **periode yang sama** (mulai `MULAI_BANDING`).
"""

dp = df[df['Bulan'] >= MULAI_BANDING]
print('Periode banding:', dp['Bulan'].min().strftime('%b %Y'), '-', dp['Bulan'].max().strftime('%b %Y'))

kp = dp.groupby('Outlet').agg(omzet=(omzet,'sum'), transaksi=('No Transaksi','count'), aov=(omzet,'mean'),
                              hari_aktif=('Tanggal','nunique'))
kp['omzet_per_hari'] = kp['omzet'] / kp['hari_aktif']
kp['transaksi_per_hari'] = kp['transaksi'] / kp['hari_aktif']
kp['porsi_omzet_%'] = kp['omzet'] / kp['omzet'].sum() * 100
display(kp.style.format({'omzet':'{:,.0f}','transaksi':'{:,.0f}','aov':'{:,.0f}','omzet_per_hari':'{:,.0f}','transaksi_per_hari':'{:.1f}','porsi_omzet_%':'{:.1f}'}))

pv = dp.pivot_table(
    index='Bulan',
    columns='Outlet',
    values=omzet,
    aggfunc='sum'
)

ax = (pv / 1e6).rename(
    columns=lambda s: s.replace('Pizza Fuzta ', '')
).plot(
    kind='bar',
    figsize=(13, 4.5),
    color=[WARNA[KARAH], WARNA[MEDOKAN]],
    width=0.8
)

ax.set_xticks(range(len(pv.index)))
ax.set_xticklabels(
    [d.strftime('%b %y') for d in pv.index],
    rotation=45
)

ax.set_ylabel('Omzet (juta Rp)')
ax.set_xlabel('')
ax.set_title('Omzet bulanan Karah vs Medokan (periode sama)')

plt.tight_layout()
plt.show()
ax.set_title('Omzet bulanan Karah vs Medokan (periode sama)')
plt.tight_layout(); plt.show()

menang = (pv[MEDOKAN] > pv[KARAH]).sum()
print(f'Medokan unggul di {menang} dari {len(pv)} bulan; Karah unggul di {len(pv)-menang} bulan.')

# Porsi omzet bulanan tiap cabang terhadap total
porsi = pv.div(pv.sum(axis=1), axis=0)*100
porsi.rename(columns=lambda s: s.replace('Pizza Fuzta ','')).plot(kind='area', stacked=True, figsize=(12, 3.6), color=[WARNA[KARAH], WARNA[MEDOKAN]], alpha=.8)
plt.title('Porsi omzet per cabang (%)'); plt.ylabel('%'); plt.xlabel(''); plt.tight_layout(); plt.show()

# Karakter penjualan: channel, jenis order, dan selisih preferensi produk
display((dp.pivot_table(index='Outlet', columns='Jenis Order', values=omzet, aggfunc='sum', fill_value=0)
          .pipe(lambda x: x.div(x.sum(axis=1), axis=0)*100).round(1)).rename_axis('Porsi omzet per jenis order (%)'))

ip = items[items['Bulan'] >= MULAI_BANDING]
pp = ip.pivot_table(index='produk', columns='Outlet', values='qty', aggfunc='sum', fill_value=0)
pp = pp.div(pp.sum(axis=0), axis=1)*100
pp['selisih (Medokan - Karah)'] = pp[MEDOKAN] - pp[KARAH]
besar = pp.loc[pp[[KARAH, MEDOKAN]].max(axis=1) >= 1].sort_values('selisih (Medokan - Karah)')
sel = pd.concat([besar.head(6), besar.tail(6)])
plt.figure(figsize=(9, 5))
plt.barh(sel.index, sel['selisih (Medokan - Karah)'], color=np.where(sel['selisih (Medokan - Karah)']>0, WARNA[MEDOKAN], WARNA[KARAH]))
plt.axvline(0, c='k', lw=.8); plt.title('Selisih porsi penjualan produk (poin %)\nkanan = lebih kuat di Medokan, kiri = lebih kuat di Karah')
plt.tight_layout(); plt.show()

"""## 8. Ringkasan Insight Otomatis"""

ins = []
k_all = df.groupby('Outlet')[omzet].sum()
ins.append(f"Total omzet {rp(df[omzet].sum())} dari {len(df):,} transaksi; AOV rata-rata {rp(df[omzet].mean())}.".replace(',', '.'))
ins.append(f"Karah menyumbang {k_all[KARAH]/k_all.sum()*100:.1f}% omzet, Medokan {k_all[MEDOKAN]/k_all.sum()*100:.1f}% (seluruh periode, tidak apple-to-apple).")
ins.append(f"Periode banding {pv.index.min():%b %Y}-{pv.index.max():%b %Y}: Karah {rp(kp.loc[KARAH,'omzet'])} vs Medokan {rp(kp.loc[MEDOKAN,'omzet'])}.")
ins.append(f"AOV periode banding: Karah {rp(kp.loc[KARAH,'aov'])} vs Medokan {rp(kp.loc[MEDOKAN,'aov'])}.")
ins.append(f"Produk terlaris: {', '.join(top.head(3).index)}.")
ins.append(f"{n80} dari {len(top)} produk menyumbang 80% qty.")
ins.append(f"Jam tersibuk Karah: {', '.join(str(j)+':00' for j in jam['transaksi'].nlargest(3).index)}.")
for o in [KARAH, MEDOKAN]:
    ins.append(f"{o.replace('Pizza Fuzta ','')}: perubahan omzet 3 bulan terakhir vs sebelumnya {t.loc[o,'perubahan_%']:+.1f}%.")
ins.append(f"Catatan: {share_dummy:.0f}% transaksi Medokan pada 3 bulan terakhir berstatus Dummy, jadi tren Medokan terbaru perlu divalidasi dengan data aktual.")
for i in ins: print('-', i)

"""
## 9. Rekomendasi Bisnis

**Temuan utama (menjawab pertanyaan bisnis)**

| Pertanyaan | Temuan |
|---|---|
| A1 Omzet | Total omzet Rp1,116 miliar dari 15.325 transaksi. Karah menyumbang 73,6% dan Medokan 26,4%. AOV keseluruhan Rp72.856. |
| A2 Jenis order | Kanal online Ojol menyumbang 54,1% omzet Karah dan 71,7% omzet Medokan. Di Medokan, GrabFood menjadi kanal terbesar dengan kontribusi 48,4%. |
| B1 Produk | Produk terlaris adalah Super Supreme L, Meat Lover L, dan Super Supreme M. Sebanyak 25 dari 96 produk menyumbang 80% kuantitas penjualan, sedangkan 10 produk teratas menyumbang 52%. |
| B2 Ukuran/kategori | Karah didominasi ukuran L (49%), sedangkan Medokan didominasi ukuran M (53%). Kontribusi kategori Kombo di Karah sebesar 5%, sementara Medokan belum mencatat penjualan Kombo. |
| C1-C3 Tren | Omzet Karah turun 5,2% pada tiga bulan terakhir dibandingkan tiga bulan sebelumnya. Medokan turun 11,8%, tetapi seluruh transaksi pada tiga bulan terakhir berasal dari data Dummy sehingga belum dapat dianggap sebagai penurunan aktual. Akhir pekan memiliki rata-rata omzet tertinggi. Jam tersibuk yang dapat dianalisis hanya tersedia untuk Karah, yaitu pukul 16.00, 18.00, dan 19.00. |
| D1 Cabang | Pada periode yang sama (Agustus 2025–Desember 2026), omzet Karah sebesar Rp435,37 juta dan Medokan Rp293,86 juta. AOV Karah Rp80.639, sedangkan Medokan Rp56.544. Karah unggul pada 16 dari 17 bulan pengamatan. Perbandingan Medokan perlu mempertimbangkan penggunaan data Dummy. |

**Rekomendasi**

1. **Meningkatkan nilai transaksi di Medokan.** AOV Medokan pada periode perbandingan masih lebih rendah dibandingkan Karah. Strategi upselling ukuran M ke L, penawaran paket Kombo, serta add-on seperti keju dan telur dapat diuji untuk meningkatkan nilai transaksi. Namun, evaluasi perlu mempertimbangkan bahwa sebagian data Medokan berasal dari Dummy.

2. **Memvalidasi data Medokan sebelum mengambil keputusan bisnis.** Data Dummy mulai digunakan pada Juli 2026 dan mendominasi periode terbaru. AOV transaksi Dummy Medokan sekitar Rp42.899, sedangkan data Historis sekitar Rp64.272. Perbedaan ini dapat memengaruhi tren omzet dan AOV. Oleh karena itu, data aktual perlu digunakan sebelum menyimpulkan adanya penurunan performa outlet.

3. **Mengurangi ketergantungan pada GrabFood di Medokan.** GrabFood memiliki kontribusi besar terhadap penjualan Medokan, yaitu 48,4%. Diversifikasi kanal penjualan melalui GoFood, ShopeeFood, serta pemesanan langsung atau bungkus dapat dipertimbangkan. Evaluasi margin setiap kanal juga perlu dilakukan karena data komisi platform belum tersedia.

4. **Meningkatkan penjualan minuman di Karah.** Kontribusi minuman terhadap total kuantitas produk di Karah sebesar 7,7%, lebih rendah dibandingkan Medokan sebesar 16,5%. Strategi bundling pizza dan minuman dapat diuji untuk meningkatkan penjualan kategori minuman. Selain itu, persentase transaksi yang memuat minuman juga dapat digunakan sebagai indikator evaluasi.

5. **Mengoptimalkan operasional berdasarkan pola hari penjualan.** Rata-rata omzet kedua outlet cenderung lebih tinggi pada Sabtu dan Minggu. Persediaan bahan baku dan jadwal karyawan perlu disesuaikan dengan pola permintaan tersebut agar operasional lebih efisien.

6. **Mengevaluasi produk dengan kontribusi penjualan rendah.** Terdapat 22 produk yang masing-masing berkontribusi kurang dari 0,1% terhadap total kuantitas penjualan. Produk tersebut perlu dievaluasi berdasarkan tingkat permintaan, biaya, dan margin keuntungan sebelum memutuskan untuk mempertahankan atau menyederhanakan menu.

7. **Mengevaluasi perbedaan preferensi produk antaroutlet.** Distribusi ukuran pizza menunjukkan bahwa Karah lebih banyak menjual ukuran L (49%), sedangkan Medokan lebih banyak menjual ukuran M (53%). Strategi promosi, penentuan stok, dan penawaran produk dapat disesuaikan dengan preferensi masing-masing outlet.

8. **Meningkatkan kualitas pencatatan transaksi.** Informasi jam transaksi Medokan, jenis pesanan, metode pembayaran, dan sumber data perlu dicatat secara konsisten. Selain itu, pencatatan HPP dan biaya operasional diperlukan agar analisis selanjutnya dapat mencakup profitabilitas, bukan hanya omzet.

## 10. Keterbatasan Analisis

- **Penggunaan data Dummy:** Data Medokan terdiri dari data Historis dan Dummy. Data Dummy mulai digunakan pada Juli 2026 dan memengaruhi hasil analisis tren, AOV, serta perbandingan antaroutlet. Pada Oktober hingga Desember 2026, seluruh transaksi Medokan berasal dari data Dummy. Oleh karena itu, hasil analisis pada periode tersebut belum sepenuhnya menggambarkan kondisi aktual. Pengaturan `GUNAKAN_DUMMY = False` dapat digunakan untuk melihat hasil analisis tanpa data Dummy.

- **Perkiraan jumlah transaksi Medokan:** Data transaksi Medokan dibentuk melalui pengelompokan baris produk. Dengan demikian, jumlah transaksi dan perhitungan AOV Medokan perlu dibaca sebagai estimasi, bukan angka transaksi aktual yang sepenuhnya terverifikasi.

- **Keterbatasan informasi waktu:** Data jam transaksi Medokan belum tersedia secara memadai sehingga analisis pola penjualan berdasarkan jam operasional hanya dapat dilakukan untuk Karah.

- **Tidak tersedianya data biaya:** Dataset belum mencakup informasi Harga Pokok Penjualan (HPP) dan biaya operasional. Oleh karena itu, analisis hanya berfokus pada omzet dan belum dapat menghitung laba bersih maupun margin keuntungan.

- **Keterbatasan analisis pendapatan produk:** Omzet per produk belum dapat dihitung secara akurat karena nilai transaksi tidak dipecah berdasarkan masing-masing produk. Analisis produk menggunakan jumlah atau kuantitas produk terjual (qty).

- **Klasifikasi kategori produk:** Pengelompokan kategori produk menggunakan pencocokan kata kunci pada nama produk melalui fungsi `kategori`. Metode ini berpotensi menghasilkan klasifikasi yang kurang tepat apabila terdapat variasi penamaan produk.

- **Keterbatasan klasifikasi jenis pesanan:** Medokan tidak membedakan pesanan makan di tempat dan bungkus secara terperinci. Pesanan offline dikategorikan sebagai `Bungkus`, sehingga perbandingan kategori `Lainnya` dan `Bungkus` antarcabang tidak dapat dilakukan secara langsung.

- **Potensi duplikasi dan ketidakpastian data:** Pemeriksaan menemukan 10 pasangan No Transaksi ganda pada data Karah. Penanganan dilakukan dengan mempertahankan baris yang nilai total penjualannya paling sesuai dengan harga toko dikalikan kombinasi produk. Namun, keputusan pada 4 dari 10 pasangan masih memiliki tingkat keyakinan rendah sehingga perlu diverifikasi kembali menggunakan data sistem kasir Karah.
"""