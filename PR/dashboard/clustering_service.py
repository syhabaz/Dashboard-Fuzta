"""Layanan pengelompokan produk Pizza Fuzta untuk dashboard Streamlit.
Mengikuti alur feature engineering notebook PostgreSQL: pembongkaran combo,
fitur perilaku penjualan, transformasi log, seleksi korelasi, scaling, dan K-Means.
"""
from __future__ import annotations
import ast, re
import numpy as np
import pandas as pd
from sqlalchemy import text
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA

# Batas minimal untuk pengujian periode pendek
MIN_QTY = 5
MIN_HARI_TERJUAL = 2

def load_staging(engine):
    q_tx = text('''SELECT no_transaksi AS "No Transaksi", waktu_order AS "Waktu Order",
        outlet AS "Outlet", produk AS "Produk", jenis_order AS "Jenis Order",
        kombinasi AS "Kombinasi", sumber_data AS "Sumber Data"
        FROM mart.stg_transaksi_bersih''')
    q_price = text('SELECT produk, produk_asli, harga_toko FROM mart.stg_harga_produk')
    q_combo = text('''SELECT nama_kombo AS "nama kombo", produk_1 AS "Produk 1", produk_2 AS "Produk 2"
        FROM mart.stg_harga_combo ORDER BY source_index''')
    return (pd.read_sql_query(q_tx, engine), pd.read_sql_query(q_price, engine),
            pd.read_sql_query(q_combo, engine))

def build_clustering(transactions, prices, combos):
    """Menerima transaksi yang sudah difilter dengan filter dashboard aktif."""
    df = transactions.copy()
    if df.empty:
        return None, 'Tidak ada transaksi pada filter yang dipilih.'
    df['Waktu Order'] = pd.to_datetime(df['Waktu Order'], errors='coerce')
    df = df.dropna(subset=['Waktu Order']).copy()
    df['tanggal'] = df['Waktu Order'].dt.normalize()
    df['Sumber Data'] = df['Sumber Data'].astype('string').str.strip()
    df['is_dummy'] = df['Sumber Data'].str.startswith('Dummy', na=False)
    df['_id'] = np.arange(len(df))
    df['is_ojol'] = df['Jenis Order'].fillna('').astype(str).str.startswith('Ojek Online').astype(int)
    df['produk_list'] = df['Produk'].fillna('').astype(str).str.split(', ')
    def parse_qty(v):
        try:
            x = ast.literal_eval(str(v))
            return list(x) if isinstance(x, (tuple, list)) else [x]
        except Exception:
            return []
    df['qty_list'] = df['Kombinasi'].apply(parse_qty)
    df = df[df['produk_list'].str.len() == df['qty_list'].str.len()].copy()
    if df.empty:
        return None, 'Format detail produk pada transaksi tidak dapat dibaca.'

    codes = {'PZ':'pizza','MN':'minuman','BG':'burger','AO':'addon','SN':'snack','RT':'roti','BR':'grosir'}
    prices = prices.copy()
    prices['produk_asli'] = prices['produk_asli'].astype(str).str.strip()
    price_map = prices.set_index('produk_asli')['harga_toko'].to_dict()
    category_map = {str(r.produk_asli): codes.get(str(r.produk)[:2], 'lainnya') for r in prices.itertuples()}
    combo_map = {}
    for _, r in combos.iterrows():
        combo_map[str(r['nama kombo'])] = [str(r[c]) for c in combos.columns if re.fullmatch(r'Produk \d+', str(c)) and pd.notna(r[c])]

    ex = df[['_id','tanggal','Outlet','is_ojol','produk_list','qty_list']].explode(['produk_list','qty_list'])
    ex = ex.rename(columns={'produk_list':'produk','qty_list':'qty'})
    ex['produk'] = ex['produk'].astype(str).str.strip()
    ex['qty'] = pd.to_numeric(ex['qty'], errors='coerce').fillna(0).astype(int)
    ex = ex[ex.qty > 0].copy()
    ex['kategori'] = ex['produk'].map(lambda p: 'kombo' if p in combo_map or p.lower().startswith('kombo') else category_map.get(p, 'lainnya'))
    struk = ex.groupby('_id').agg(qty_struk=('qty','sum'), n_produk_struk=('produk','nunique'))
    ex = ex.merge(struk, left_on='_id', right_index=True, how='left')
    single = ex[ex.kategori != 'kombo'].copy(); single['sumber'] = 'satuan'
    combo = ex[ex.kategori == 'kombo'].copy()
    combo['produk'] = combo['produk'].map(combo_map)
    combo = combo.explode('produk')
    combo = combo[combo.produk.notna()].copy()
    combo['kategori'] = combo['produk'].map(category_map); combo['sumber'] = 'kombo'
    full = pd.concat([single, combo], ignore_index=True)
    if full.empty:
        return None, 'Tidak ada produk yang dapat dianalisis setelah paket kombo diuraikan.'
    sf = full.groupby('_id').agg(qty_struk=('qty','sum'), n_produk_struk=('produk','nunique'))
    full = full.drop(columns=['qty_struk','n_produk_struk']).merge(sf,left_on='_id',right_index=True,how='left')
    full['is_weekend'] = (full.tanggal.dt.dayofweek >= 5).astype(int)
    full['is_gajian'] = ((full.tanggal.dt.day >= 25) | (full.tanggal.dt.day <= 2)).astype(int)
    full['is_medokan'] = full.Outlet.astype(str).str.contains('Medokan',case=False).astype(int)
    end_outlet = full.groupby('Outlet').tanggal.max()
    ref_end = full.groupby('produk').Outlet.agg(lambda x: end_outlet[x.unique()].max())
    full['ref_akhir'] = full.produk.map(ref_end)
    g = full.groupby('produk')
    fit = pd.DataFrame({'qty_total':g.qty.sum(),'n_transaksi':g._id.nunique(),'hari_terjual':g.tanggal.nunique(),
        'tgl_pertama':g.tanggal.min(),'tgl_terakhir':g.tanggal.max()})
    fit['qty_satuan'] = full[full.sumber=='satuan'].groupby('produk').qty.sum()
    fit['qty_via_kombo'] = full[full.sumber=='kombo'].groupby('produk').qty.sum()
    fit[['qty_satuan','qty_via_kombo']] = fit[['qty_satuan','qty_via_kombo']].fillna(0)
    fit['tgl_akhir_acuan'] = ref_end
    fit['rentang_hari'] = (fit.tgl_akhir_acuan-fit.tgl_pertama).dt.days+1
    fit['qty_per_hari_terjual'] = fit.qty_total/fit.hari_terjual.clip(lower=1)
    fit['frekuensi_hari'] = fit.hari_terjual/fit.rentang_hari.clip(lower=1)
    fit['harga_toko'] = fit.index.map(price_map)
    per_struk = full.drop_duplicates(['produk','_id'])
    fit['rata_ukuran_keranjang'] = per_struk.groupby('produk').qty_struk.mean()
    fit['porsi_solo'] = per_struk.assign(solo=(per_struk.n_produk_struk==1).astype(int)).groupby('produk').solo.mean()
    for name,col in [('porsi_ojol','is_ojol'),('porsi_medokan','is_medokan'),('porsi_weekend','is_weekend'),('porsi_gajian','is_gajian')]:
        fit[name] = (full.qty*full[col]).groupby(full.produk).sum()/fit.qty_total
    fit['porsi_via_kombo'] = fit.qty_via_kombo/fit.qty_total
    # CV bulanan berbobot per outlet
    monthly = full.assign(bln=full.tanggal.dt.to_period('M')).groupby(['produk','Outlet','bln']).qty.sum()
    cvs=[]
    for product in fit.index:
        vals=[]; weights=[]
        try: by_outlet=monthly.loc[product].groupby(level=0)
        except KeyError: by_outlet=[]
        for outlet, series in by_outlet:
            series=series.droplevel(0)
            end=end_outlet[outlet].to_period('M')
            series=series.reindex(pd.period_range(series.index.min(),end,freq='M'),fill_value=0)
            if len(series)>=3 and series.mean()>0:
                vals.append(series.std(ddof=0)/series.mean()); weights.append(series.sum())
        cvs.append(float(np.average(vals,weights=weights)) if vals else np.nan)
    fit['cv_bulanan']=cvs
    # Tren 90 hari per outlet agar cakupan cabang berbeda tidak bias
    po=full.groupby(['produk','Outlet']).agg(qty=('qty','sum'),pertama=('tanggal','min'))
    po['akhir_o']=[end_outlet[o] for _,o in po.index]
    po['rentang']=(po.akhir_o-po.pertama).dt.days+1
    endmap=full.Outlet.map(end_outlet)
    recent=full[full.tanggal >= endmap-pd.Timedelta(days=89)].groupby(['produk','Outlet']).qty.sum()
    po['qty90']=recent.reindex(po.index).fillna(0)
    po['jendela']=np.minimum(90,po.rentang)
    agg=po.groupby('produk')[['qty','qty90','rentang','jendela']].sum()
    fit['rasio_tren_90']=(agg.qty90/agg.jendela.clip(lower=1))/(agg.qty/agg.rentang.clip(lower=1))
    fit['kategori']=fit.index.map(category_map).fillna('lainnya')
    fit['ukuran']=fit.index.to_series().str.extract(r' (s|m|l)$',expand=False).str.upper().where(fit.kategori=='pizza')
    fit['alasan_dikecualikan']=''
    fit.loc[fit.qty_total<MIN_QTY,'alasan_dikecualikan'] += f'Jumlah terjual kurang dari {MIN_QTY}; '
    fit.loc[fit.hari_terjual<MIN_HARI_TERJUAL,'alasan_dikecualikan'] += f'Hari penjualan kurang dari {MIN_HARI_TERJUAL}; '
    fit['ikut_klaster']=fit.alasan_dikecualikan.eq('').astype(int)
    features=['qty_total','n_transaksi','hari_terjual','qty_per_hari_terjual','frekuensi_hari','harga_toko','rata_ukuran_keranjang','porsi_solo','porsi_ojol','porsi_medokan','porsi_via_kombo','porsi_weekend','porsi_gajian','cv_bulanan','rasio_tren_90']
    X=fit.loc[fit.ikut_klaster==1,features].copy()
    if len(X)<4:
        return {'fit':fit,'hasil':pd.DataFrame(),'pca':pd.DataFrame(),'silhouette':np.nan,'k':0,'jumlah_transaksi':len(df)}, 'Produk yang memenuhi syarat belum cukup untuk dibagi ke beberapa kelompok.'
    X['cv_bulanan']=X.cv_bulanan.fillna(X.cv_bulanan.median())
    skew=X.skew(numeric_only=True)
    logcols=[c for c in X if skew[c]>1 and X[c].min()>=0]
    Xt=X.copy(); Xt[logcols]=np.log1p(Xt[logcols])
    # Periode pendek dapat membuat CV bulanan tidak terdefinisi; imputasi median,
    # dan nol jika seluruh kolom belum memiliki nilai valid.
    Xt = Xt.replace([np.inf, -np.inf], np.nan)
    Xt = Xt.fillna(Xt.median(numeric_only=True)).fillna(0)
    corr=Xt.corr().abs().fillna(0); used=list(Xt.columns)
    while len(used)>2:
        sub=corr.loc[used,used].where(~np.eye(len(used),dtype=bool)); pairs=sub.stack()
        if pairs.empty or pairs.max()<.90: break
        a,b=pairs.idxmax()
        required={'qty_total','harga_toko'}
        if a in required and b in required: break
        drop=b if a in required else a if b in required else (a if sub[a].mean()>=sub[b].mean() else b)
        used.remove(drop)
    scaler=StandardScaler(); Z=scaler.fit_transform(Xt[used])
    maxk=min(7,len(X)-1); candidates=[]
    for k in range(2,maxk+1):
        model=KMeans(n_clusters=k,n_init=100,random_state=42)
        labels=model.fit_predict(Z)
        sizes=np.bincount(labels)
        if sizes.min() < 2 or len(np.unique(labels)) < 2:
            continue
        try: sil=silhouette_score(Z,labels)
        except Exception: continue
        candidates.append((sil,k,model,labels))
    if not candidates:
        return {'fit':fit,'hasil':pd.DataFrame(),'pca':pd.DataFrame(),'silhouette':np.nan,'k':0,'jumlah_transaksi':len(df)}, 'Jumlah produk atau variasi penjualan belum cukup untuk membentuk kelompok yang layak.'
    # Silhouette digunakan sebagai pemilih praktis saat dashboard menghitung ulang; notebook lengkap tetap memuat validasi multi-metrik.
    sil,k,model,labels=max(candidates,key=lambda x:(x[0],-x[1]))
    assigned=pd.Series(labels+1,index=X.index,name='kelompok')
    fit['kelompok']=np.nan; fit.loc[assigned.index,'kelompok']=assigned
    # Nama kelompok dijelaskan berdasarkan profil, bukan nama statis.
    profile=fit.loc[assigned.index].groupby('kelompok')[['qty_total','porsi_ojol','porsi_solo','rasio_tren_90','porsi_via_kombo']].mean()
    order=profile.qty_total.sort_values(ascending=False).index.tolist()
    remap={old:i+1 for i,old in enumerate(order)}
    fit.loc[assigned.index,'kelompok']=assigned.map(remap)
    fit['nama_kelompok']='Belum dikelompokkan'
    names={}
    for old,new in remap.items():
        r=profile.loc[old]
        if r.porsi_via_kombo>=.30: name='Banyak Terjual Lewat Paket'
        elif r.porsi_ojol>=.60: name='Dominan Pesanan Online'
        elif r.porsi_solo>=.45: name='Sering Dibeli Sendiri'
        elif r.rasio_tren_90>=1.25: name='Menunjukkan Kenaikan'
        elif r.qty_total>=profile.qty_total.median(): name='Penjualan Relatif Tinggi'
        else: name='Penjualan Relatif Rendah'
        names[new]=name
        fit.loc[fit.kelompok==new,'nama_kelompok']=name
    pca=PCA(n_components=2,random_state=42).fit_transform(Z)
    pca_df=pd.DataFrame(pca,columns=['Posisi 1','Posisi 2'],index=X.index)
    pca_df['Kelompok']=fit.loc[X.index,'nama_kelompok']
    pca_df['Produk']=pca_df.index
    result={'fit':fit,'hasil':fit.loc[X.index].copy(),'pca':pca_df,'silhouette':float(sil),'k':int(k),'jumlah_transaksi':len(df),'jumlah_dummy':int(df.is_dummy.sum()),'jumlah_aktual':int((~df.is_dummy).sum()),'fitur':used,'var_pca':PCA(n_components=2,random_state=42).fit(Z).explained_variance_ratio_}
    return result, None
