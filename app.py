import io, json, math
import numpy as np
import pandas as pd
import streamlit as st
from web_helpers import (read_image,png,preview,keypair,public,private,metadata,package,unpack,
                         warmup,timed,evaluate,sensitivity,robustness,core,metrics)

st.set_page_config(page_title='Method 3 | Lorenz Image Encryption',page_icon='🔐',layout='wide')
IMG=['png','jpg','jpeg','bmp','tif','tiff','ppm','pgm','webp','avif']
st.sidebar.title('Chaos Image Encryption')
st.sidebar.caption('Research lab · Method 03')
page=st.sidebar.radio('Navigasi',['Demo & evaluasi','Key generator','Enkripsi','Dekripsi','Evaluasi citra','Benchmark viewer'])
st.sidebar.divider()
st.sidebar.markdown('**3D Lorenz · RK4**\n\nRSA-3072/OAEP atau X25519/ECDH\n\nHKDF-SHA256 · 2-round diffusion')
if st.sidebar.button('Bersihkan hasil dan key yang dibuat'):
    for k in list(st.session_state):
        if k.startswith('result_'): del st.session_state[k]
    st.rerun()
st.sidebar.caption('Prototipe penelitian. Jalankan lokal; jangan unggah private key produksi.')
st.title('Method 3 — 3D Lorenz')
st.caption('Hybrid asymmetric chaos image encryption | Pak Idris')

@st.cache_resource(show_spinner=False)
def initialize():
    warmup(); return True

def run(label,fn,key):
    st.session_state.pop(key,None)
    try:
        with st.spinner(label):
            initialize(); st.session_state[key]=fn()
    except Exception as exc: st.error(f'Proses gagal: {type(exc).__name__}: {exc}')

def kind_input(key):
    return st.radio('Mode kriptografi',['rsa','ecc'],format_func=lambda x:'RSA-3072 / OAEP' if x=='rsa' else 'ECC / X25519',horizontal=True,key=key)

def fmt(v):
    if isinstance(v,(bool,np.bool_)): return 'Ya' if v else 'Tidak'
    if isinstance(v,(float,np.floating)):
        if math.isinf(v): return '∞' if v>0 else '-∞'
        if math.isnan(v): return 'N/A'
        return f'{v:.6f}'
    return str(v)

def dl(label,data,name,mime,key): st.download_button(label,data,file_name=name,mime=mime,key=key)
def views(images):
    for col,(name,a) in zip(st.columns(len(images)),images):
        with col:
            st.markdown(f'**{name}**'); st.image(preview(a),use_container_width=True)
            st.caption(f'{a.shape[1]} × {a.shape[0]} · {ImageMode(a)}')
def ImageMode(a): return 'L' if a.ndim==2 else ('LA' if a.shape[2]==2 else 'RGB')

def downloads(c,m,prefix):
    cols=st.columns(3)
    with cols[0]: dl('Cipher PNG',png(c),'encrypted.png','image/png',prefix+'png')
    with cols[1]: dl('Metadata JSON',json.dumps(m,indent=2),'encrypted.json','application/json',prefix+'json')
    with cols[2]: dl('Paket ZIP',package(c,m),'encrypted-package.zip','application/zip',prefix+'zip')

def show_eval(a,c,d,r):
    views([('Original',a),('Encrypted',c),('Decrypted',d)])
    if r['pixel_equal']: st.success('Lossless: semua nilai elemen citra kembali identik.')
    else: st.warning('Citra hasil dekripsi tidak identik dengan original.')
    for col,(label,v) in zip(st.columns(4),[('Entropy cipher',r['entropy_encrypted']),('MSE',r['mse_decrypted']),('PSNR (dB)',r['psnr_decrypted_db']),('SSIM',r['ssim_decrypted'] )]):
        col.metric(label,fmt(v))
    st.subheader('Histogram intensitas')
    st.line_chart(pd.DataFrame({'Original':np.bincount(a.ravel(),minlength=256),'Encrypted':np.bincount(c.ravel(),minlength=256)},index=pd.Index(range(256),name='Intensitas')))
    st.subheader('Metrik lengkap')
    st.dataframe(pd.DataFrame([{'Metrik':k,'Nilai':fmt(v)} for k,v in r.items()]),hide_index=True,use_container_width=True)
    dl('Unduh metrik CSV',pd.DataFrame([r]).to_csv(index=False),'metrics.csv','text/csv','eval_'+page)

def table_rows(rows,name):
    frame=pd.DataFrame(rows); st.dataframe(frame,hide_index=True,use_container_width=True)
    dl('Unduh '+name,frame.to_csv(index=False),name+'.csv','text/csv','dl_'+name)

if page=='Demo & evaluasi':
    st.header('Enkripsi, dekripsi & analisis satu citra')
    st.write('Buat pasangan key sementara dan jalankan round-trip lengkap. Cocok untuk demo dan pilot kecil.')
    with st.form('demo_form'):
        kind=kind_input('demo_kind'); f=st.file_uploader('Citra original',type=IMG)
        trials=st.selectbox('Trial sensitivitas plaintext dan key',[0,1,3,10],index=2)
        attack=st.checkbox('Uji 13 gangguan ciphertext (eksperimen tambahan)')
        submit=st.form_submit_button('Jalankan demo',type='primary')
    if submit:
        def job():
            if not f: raise ValueError('Upload citra terlebih dahulu.')
            a,mode=read_image(f.getvalue()); sk,pk=keypair(kind); priv=private(sk)
            (c,m),enc=timed(lambda:core.encrypt(a,kind,public(pk))); d,dec=timed(lambda:core.decrypt(c,m,priv))
            r=evaluate(a,c,d); r.update(total_encrypt_ms=enc,total_decrypt_ms=dec)
            return dict(a=a,c=c,d=d,m=m,r=r,sk=sk,pk=pk,name=f.name,kind=kind,
                        diff=sensitivity(a,c,m,priv,trials) if trials else [],rob=robustness(a,c,m,priv) if attack else [])
        run('Menjalankan Lorenz dan evaluasi…',job,'result_demo')
    if (v:=st.session_state.get('result_demo')) is not None:
        st.caption(f"Hasil terakhir: {v['name']} · {v['kind'].upper()}")
        show_eval(v['a'],v['c'],v['d'],v['r']); downloads(v['c'],v['m'],'demo_')
        dl('Decrypted PNG',png(v['d']),'decrypted.png','image/png','demo_dec')
        with st.expander('Key untuk pengujian ulang (simpan secara privat)'):
            dl('Public key',v['pk'],'public.pem','application/x-pem-file','demo_pk')
            dl('Private key (tidak dienkripsi)',v['sk'],'private.pem','application/x-pem-file','demo_sk')
        if v['diff']:
            st.subheader('Differential analysis'); st.caption('Plaintext: ubah satu bit dengan session key dan nonce tetap. Key: ubah satu bit session key dengan citra dan nonce tetap.')
            st.dataframe(pd.DataFrame(v['diff']).groupby('kind')[['npcr_percent','uaci_percent']].mean(),use_container_width=True)
            table_rows(v['diff'],'differential_trials')
        if v['rob']:
            st.subheader('Robustness analysis'); st.warning('Jalur eksperimen membypass verifikasi integritas untuk mengukur recovery. Dekripsi normal tetap menolak ciphertext yang dimodifikasi.')
            table_rows(v['rob'],'robustness_metrics')
        st.caption('Timing demo mencakup enkripsi/dekripsi dan autentikasi, tanpa keygen/JIT warm-up. Tidak identik dengan timing benchmark CLI.')
elif page=='Key generator':
    st.header('Generate public / private key')
    kind=kind_input('key_kind')
    if st.button('Generate key pair',type='primary'):
        run('Membuat pasangan key…',lambda:(kind,*keypair(kind)),'result_keys')
    if (v:=st.session_state.get('result_keys')) is not None:
        st.success(f'Key pair {v[0].upper()} siap diunduh.')
        dl('Unduh public.pem',v[2],'public.pem','application/x-pem-file','key_pub')
        dl('Unduh private.pem',v[1],'private.pem','application/x-pem-file','key_priv')
        st.warning('Private key tidak dienkripsi. Jangan dibagikan atau dimasukkan ke GitHub.')
elif page=='Enkripsi':
    st.header('Enkripsi dengan public key penerima')
    with st.form('enc_form'):
        kind=kind_input('enc_kind'); f=st.file_uploader('Original image',type=IMG); k=st.file_uploader('Public key PEM',type=['pem','key'])
        submit=st.form_submit_button('Enkripsi citra',type='primary')
    if submit:
        def job():
            if not f or not k: raise ValueError('Citra dan public key wajib diisi.')
            a,_=read_image(f.getvalue()); (c,m),ms=timed(lambda:core.encrypt(a,kind,public(k.getvalue())))
            return (f.name,a,c,m,ms)
        run('Mengenkripsi…',job,'result_enc')
    if (v:=st.session_state.get('result_enc')) is not None:
        name,a,c,m,ms=v; st.caption(f'Hasil terakhir: {name} · {m["crypto"].upper()}'); views([('Original',a),('Encrypted',c)])
        st.metric('Waktu enkripsi (ms)',fmt(ms)); st.metric('Entropy cipher',fmt(metrics.entropy(c))); downloads(c,m,'enc_')
elif page=='Dekripsi':
    st.header('Dekripsi dengan private key penerima')
    with st.form('dec_form'):
        source=st.radio('Format input',['Paket ZIP','PNG + JSON'],horizontal=True)
        z=st.file_uploader('Paket hasil enkripsi (jika ZIP)',type=['zip']); f=st.file_uploader('Cipher image (jika PNG + JSON)',type=['png']); m=st.file_uploader('Metadata (jika PNG + JSON)',type=['json'])
        k=st.file_uploader('Private key PEM',type=['pem','key']); submit=st.form_submit_button('Dekripsi citra',type='primary')
    if submit:
        def job():
            if not k: raise ValueError('Private key wajib diisi.')
            if source=='Paket ZIP':
                if not z: raise ValueError('Upload ZIP hasil enkripsi.')
                c,meta=unpack(z.getvalue()); name=z.name
            else:
                if not f or not m: raise ValueError('Upload cipher PNG dan metadata JSON.')
                c,_=read_image(f.getvalue(),strict=True); meta=metadata(m.getvalue()); name=f.name
            d,ms=timed(lambda:core.decrypt(c,meta,private(k.getvalue())))
            return (name,c,d,ms)
        run('Memverifikasi integritas dan mendekripsi…',job,'result_dec')
    if (v:=st.session_state.get('result_dec')) is not None:
        name,c,d,ms=v; st.caption('Hasil terakhir: '+name); st.success('Integritas dan pemeriksaan rekonstruksi berhasil.'); views([('Cipher',c),('Recovered',d)])
        st.metric('Waktu dekripsi (ms)',fmt(ms)); dl('Unduh decrypted PNG',png(d),'decrypted.png','image/png','dec_dl')
elif page=='Evaluasi citra':
    st.header('Evaluasi tiga citra yang sudah tersedia')
    st.caption('NPCR/UACI sensitivitas membutuhkan eksperimen terkontrol; gunakan menu demo untuk metrik tersebut.')
    with st.form('eval_form'):
        a=st.file_uploader('Original',type=IMG); c=st.file_uploader('Encrypted PNG',type=['png']); d=st.file_uploader('Decrypted PNG',type=['png']); submit=st.form_submit_button('Hitung metrik',type='primary')
    if submit:
        def job():
            if not all((a,c,d)): raise ValueError('Ketiga citra wajib diisi.')
            x=read_image(a.getvalue())[0]; y=read_image(c.getvalue(),True)[0]; z=read_image(d.getvalue(),True)[0]; return x,y,z,evaluate(x,y,z)
        run('Menghitung statistik…',job,'result_eval')
    if (v:=st.session_state.get('result_eval')) is not None: show_eval(*v)
else:
    st.header('Benchmark viewer')
    st.write('Jalankan benchmark dataset besar melalui CLI yang sudah memiliki checkpoint/resume. Upload CSV hasilnya ke sini untuk melihat grafik dan membandingkan metode.')
    files=st.file_uploader('CSV raw atau ringkasan benchmark',type=['csv'],accept_multiple_files=True)
    if files:
        try:
            frames=[pd.read_csv(io.BytesIO(f.getvalue())).assign(source=f.name) for f in files]
            df=pd.concat(frames,ignore_index=True)
            if not {'method','dataset','crypto'}.issubset(df.columns): raise ValueError('CSV harus memiliki kolom method, dataset, crypto.')
            for col in ('method','dataset','crypto'):
                values=sorted(df[col].dropna().astype(str).unique()); sel=st.multiselect(col,values,default=values,key='filter_'+col); df=df[df[col].astype(str).isin(sel)]
            summary='metric' in df.columns and 'mean' in df.columns
            if summary and any('metric' not in x.columns or 'mean' not in x.columns for x in frames): raise ValueError('Jangan campur CSV raw dengan ringkasan dalam satu upload.')
            st.dataframe(df,hide_index=True,use_container_width=True)
            if summary:
                opts=sorted(df.metric.dropna().unique()); choice=st.selectbox('Metrik',opts) if opts else None
                chart=df[df.metric==choice].copy(); chart['value']=pd.to_numeric(chart['mean'],errors='coerce')
            else:
                opts=[c for c in df.select_dtypes(include='number').columns if c not in ('repeat','height','width','channels')]; choice=st.selectbox('Metrik',opts) if opts else None
                chart=df.copy(); chart['value']=pd.to_numeric(chart[choice],errors='coerce') if choice else np.nan
            if choice and len(chart):
                chart=chart[np.isfinite(chart.value)]
                if summary and chart.duplicated(['method','dataset','crypto']).any(): st.warning('Ada beberapa ringkasan untuk grup yang sama; jangan gabungkan ulang tanpa pembobotan. Grafik tidak ditampilkan.')
                elif not chart.empty:
                    g=chart.groupby(['method','dataset','crypto']).value.mean().reset_index(); g['group']=g['method']+' / '+g['crypto']; st.bar_chart(g.pivot(index='dataset',columns='group',values='value'))
                else: st.info('Tidak ada nilai finite untuk grafik (contoh: PSNR sempurna = ∞).')
            dl('Unduh CSV terfilter',df.to_csv(index=False),'benchmark_filtered.csv','text/csv','bench_dl')
        except Exception as exc: st.error(f'CSV tidak dapat diproses: {exc}')
    st.subheader('Contoh benchmark via CLI')
    st.code('python main.py benchmark --dataset-dir data/sample --dataset synthetic --crypto both --out-dir results/smoke --trials 3 --robustness',language='bash')
    st.caption('Untuk UCID/USC-SIPI dan resume, lihat README. Viewer tidak memulai full benchmark dari browser.')
