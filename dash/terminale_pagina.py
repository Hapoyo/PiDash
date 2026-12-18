"""Pagina del terminale per il telefono (servita da `dash/terminale.py`).

Tre viste nella stessa pagina: host (con le sessioni aperte e la chiave del Pi), terminale
(xterm.js servito dal Pi, barra con Esc, Tab, Ctrl, frecce e comandi rapidi) e file (cartelle,
briciole, filtro, scarica, carica, nuova cartella). Ogni testo che arriva dal Pi va nel DOM con `textContent`,
mai come HTML: i nomi dei file possono contenere di tutto.
"""
from __future__ import annotations

PAGINA = r"""<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,interactive-widget=resizes-content">
<meta name="theme-color" content="#000000">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="terminale">
<link rel="apple-touch-icon" href="/icona.png"><link rel="icon" href="/icona.png">
<title>pi-dash · terminale</title>
<link rel="stylesheet" href="/static/xterm.css">
<style>
@font-face{font-family:G;src:url(/fonts/Inter.ttf)}
@font-face{font-family:M;src:url(/fonts/Inter.ttf)}
:root{--bg:#000000;--panel:#1c1c1e;--cream:#f2f2f7;--tan:#8e8e93;--orange:#ff9f0a;
      --amber:#ffd60a;--pink:#ff453a;--blue:#0a84ff;--green:#30d158;--line:#3a3a3c;--vh:100vh;
      --st:env(safe-area-inset-top);--sb:env(safe-area-inset-bottom);
      --sl:env(safe-area-inset-left);--sr:env(safe-area-inset-right)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--cream);overscroll-behavior:none}
body{font:400 17px/1.35 G,-apple-system,system-ui,sans-serif}
button{font:inherit;color:inherit;cursor:pointer}
.lab{font:400 13px M,sans-serif;color:var(--tan);letter-spacing:0}
.hide{display:none!important}
.vista{max-width:560px;margin:0 auto;padding:calc(12px + var(--st)) calc(16px + var(--sr)) calc(24px + var(--sb)) calc(16px + var(--sl))}
header{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;min-height:44px}
#dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--line);margin-right:7px}
h2{font:400 13px M,sans-serif;color:var(--tan);letter-spacing:0;margin:24px 0 8px 4px}
.card{background:var(--panel);border-radius:18px;padding:14px 16px;margin-bottom:10px;
      display:grid;grid-template-columns:1fr auto;gap:4px 10px;align-items:center}
.card .nome{font-size:20px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card .sub{font:400 13px M,sans-serif;color:var(--tan);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card .az{grid-column:1/-1;display:flex;gap:8px;margin-top:8px}
.btn{border:0;border-radius:14px;padding:11px 16px;background:var(--blue);color:#fff;font-weight:600;
     min-height:44px}
.btn.o{background:var(--orange);color:#000}.btn.q{background:rgba(10,132,255,.16);color:var(--blue)}
.btn.r{background:rgba(255,69,58,.16);color:var(--pink)}
.btn:active,.chip:active{opacity:.6}
.btn.f{flex:1}
.icon{border:0;background:none;color:var(--blue);font:400 22px M,sans-serif;width:44px;height:44px;border-radius:22px}
.icon:active{background:var(--panel)}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{border:0;background:var(--panel);border-radius:999px;padding:0 16px;min-height:44px;font:400 15px M,sans-serif;color:var(--cream)}
.chip.on{background:rgba(10,132,255,.2);color:var(--blue)}
#chiave pre{white-space:pre-wrap;word-break:break-all;font:400 12px ui-monospace,Menlo,monospace;color:var(--tan);
            background:var(--panel);border-radius:14px;padding:10px;margin:8px 0;user-select:all;-webkit-user-select:all}
#toast{position:fixed;left:16px;right:16px;bottom:calc(16px + var(--sb));max-width:528px;margin:0 auto;
       background:var(--pink);color:#fff;border-radius:16px;padding:14px 16px;font-weight:600;z-index:30;
       transition:opacity .2s;opacity:0;pointer-events:none}
#toast.on{opacity:1}
#toast.ok{background:var(--green);color:#000}
/* terminale */
#v-term{position:fixed;left:0;right:0;top:0;height:var(--vh);display:flex;flex-direction:column;
        padding:var(--st) var(--sr) 0 var(--sl);background:var(--bg)}
.barra{display:flex;align-items:center;gap:4px;padding:0 6px;min-height:48px;background:rgba(28,28,30,.72);
       -webkit-backdrop-filter:saturate(180%) blur(20px);backdrop-filter:saturate(180%) blur(20px)}
#v-file .barra{background:none;-webkit-backdrop-filter:none;backdrop-filter:none}
.barra .tit{flex:1;min-width:0;font-weight:600;font-size:17px;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#rapidi{display:flex;gap:6px;overflow-x:auto;padding:4px 8px 6px;scrollbar-width:none}
#rapidi::-webkit-scrollbar{display:none}
#rapidi .chip{white-space:nowrap;flex:none}
#term{flex:1;min-height:0;padding:2px 4px 0 6px}
#tasti{display:flex;gap:5px;padding:6px 6px calc(6px + var(--sb));overflow-x:auto;scrollbar-width:none;
       background:rgba(28,28,30,.72);-webkit-backdrop-filter:saturate(180%) blur(20px);
       backdrop-filter:saturate(180%) blur(20px)}
#tasti::-webkit-scrollbar{display:none}
#tasti button{flex:none;min-width:44px;height:44px;border:0;border-radius:12px;background:#2c2c2e;
              color:var(--cream);font:400 15px M,sans-serif;padding:0 12px;touch-action:manipulation}
#tasti button:active{background:#3a3a3c}
#tasti button.on{background:var(--blue);color:#fff}
#fine{position:absolute;left:12px;right:12px;bottom:calc(68px + var(--sb));background:var(--panel);
      border-radius:18px;padding:12px;display:flex;gap:8px;align-items:center}
#fine span{flex:1}
/* file */
#v-file{min-height:var(--vh)}
#f-testa{position:sticky;top:0;z-index:5;margin:calc(-12px - var(--st)) -16px 0;padding:var(--st) 12px 0;
         background:rgba(0,0,0,.72);-webkit-backdrop-filter:saturate(180%) blur(20px);backdrop-filter:saturate(180%) blur(20px)}
#f-testa .barra{padding:0;background:none;-webkit-backdrop-filter:none;backdrop-filter:none}
#f-bricio{display:flex;align-items:center;overflow-x:auto;scrollbar-width:none;padding:0 4px 4px;margin:0 -4px}
#f-bricio::-webkit-scrollbar{display:none}
#f-bricio .bc{flex:none;border:0;background:none;color:var(--tan);font:400 15px G,sans-serif;min-height:40px;padding:0 6px;border-radius:10px}
#f-bricio .bc.on{color:var(--cream);font-weight:600}
#f-bricio .bc:active{background:var(--panel)}
#f-bricio .sep{flex:none;color:var(--line)}
#f-spin{height:2px;margin:0 -12px;overflow:hidden;opacity:0;transition:opacity .15s}
#f-spin.on{opacity:1}
#f-spin i{display:block;height:100%;width:30%;background:var(--blue);animation:spin 1s ease-in-out infinite}
@keyframes spin{from{transform:translateX(-100%)}to{transform:translateX(340%)}}
#f-filtro{margin:10px 0 2px}
#f-elenco.av{animation:av .14s ease-out}
#f-elenco.ind{animation:ind .14s ease-out}
@keyframes av{from{opacity:0;transform:translateX(14px)}}
@keyframes ind{from{opacity:0;transform:translateX(-14px)}}
@media(prefers-reduced-motion:reduce){#f-elenco.av,#f-elenco.ind{animation:none}}
input,textarea{font:400 17px G,sans-serif;min-height:44px;padding:11px 14px;border-radius:14px;border:0;
               background:var(--panel);color:var(--cream);width:100%}
textarea{font:400 15px ui-monospace,Menlo,monospace;min-height:96px}
input:focus,textarea:focus{outline:2px solid var(--blue)}
input::placeholder,textarea::placeholder{color:var(--tan)}
.strum{display:flex;gap:8px;margin-bottom:10px}
.riga{display:flex;align-items:center;gap:12px;padding:6px 4px;border-bottom:1px solid var(--line);
      min-height:52px;cursor:pointer}
.riga:active{background:var(--panel)}
.riga svg{width:24px;height:24px;flex:none;fill:var(--tan)}
.riga.d svg{fill:var(--blue)}
.riga .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.riga.d .n{font-weight:600}
.riga .m{font:400 12px/1.3 M,sans-serif;color:var(--tan);text-align:right;flex:none;white-space:pre}
.vuoto{text-align:center;padding:40px 0}
.vuoto .btn{margin-top:12px}
#f-piu{position:fixed;right:calc(20px + var(--sr));bottom:calc(20px + var(--sb));width:56px;height:56px;border:0;
       border-radius:28px;background:var(--blue);color:#fff;font:300 32px/1 G,sans-serif;z-index:10;
       box-shadow:0 4px 16px rgba(0,0,0,.5)}
#f-piu:active{opacity:.7}
#f-menu{position:fixed;inset:0;z-index:20;background:rgba(0,0,0,.45);display:flex;align-items:flex-end;justify-content:center}
#f-menu div{width:100%;max-width:560px;display:grid;gap:8px;padding:16px 16px calc(16px + var(--sb));
            background:rgba(28,28,30,.85);-webkit-backdrop-filter:blur(20px);backdrop-filter:blur(20px);border-radius:24px 24px 0 0}
#barra-car{height:6px;border-radius:3px;background:var(--panel);overflow:hidden;margin:10px 0}
#barra-car div{height:100%;width:0;background:var(--blue);transition:width .2s}
/* modulo host */
#modulo{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:20;display:flex;align-items:flex-end;
        justify-content:center}
#modulo form{background:#1c1c1e;width:100%;max-width:560px;border-radius:24px 24px 0 0;
             padding:20px 16px calc(18px + var(--sb));max-height:92vh;overflow:auto;display:grid;gap:12px}
#modulo label{display:grid;gap:4px}
.due{display:grid;grid-template-columns:1fr 96px;gap:8px}
.nota{font-size:15px;color:var(--tan);margin:0}
</style></head><body>

<div id="v-home" class="vista">
 <header><span class="lab"><span id="dot"></span><span id="stato">collego…</span></span>
  <span class="lab">pi-dash · terminale</span></header>
 <div id="aperte-box" class="hide"><h2>terminali aperti</h2><div id="aperte" class="chips"></div></div>
 <h2>dispositivi</h2>
 <div id="host"></div>
 <button class="btn q" id="aggiungi" style="width:100%">+ aggiungi dispositivo</button>
 <div id="chiave"><h2>chiave del pi</h2>
  <p class="nota" id="chiave-nota"></p>
  <pre id="chiave-testo" class="hide"></pre>
  <button class="btn q hide" id="crea-chiave">crea la chiave</button>
 </div>
</div>

<div id="v-term" class="hide">
 <div class="barra"><button class="icon" id="t-indietro" aria-label="indietro">‹</button>
  <span class="tit" id="t-titolo"></span>
  <button class="icon" id="t-file" aria-label="file">▤</button>
  <button class="icon" id="t-chiudi" aria-label="chiudi" style="color:var(--pink)">✕</button></div>
 <div id="rapidi"></div>
 <div id="term"></div>
 <div id="fine" class="hide"><span id="fine-testo"></span>
  <button class="btn o" id="fine-riapri">riapri</button></div>
 <div id="tasti">
  <button data-k="esc">esc</button><button data-k="tab">tab</button>
  <button data-mod="ctrl">ctrl</button><button data-mod="alt">alt</button>
  <button data-k="su">↑</button><button data-k="giu">↓</button>
  <button data-k="sx">←</button><button data-k="dx">→</button>
  <button data-t="|">|</button><button data-t="~">~</button><button data-t="/">/</button>
  <button data-t="-">-</button><button data-k="cc">^C</button><button data-k="incolla">incolla</button>
  <button data-k="tastiera">⌨</button>
 </div>
</div>

<div id="v-file" class="vista hide">
 <div id="f-testa">
  <div class="barra"><button class="icon" id="f-indietro" aria-label="indietro">‹</button>
   <span class="tit" id="f-titolo"></span>
   <button class="icon" id="f-cerca" aria-label="cerca">⌕</button>
   <button class="icon" id="f-term" aria-label="terminale">&gt;_</button></div>
  <div id="f-bricio"></div>
  <div id="f-spin"><i></i></div>
 </div>
 <input id="f-filtro" class="hide" type="search" autocomplete="off" autocapitalize="off" spellcheck="false"
   placeholder="filtra">
 <div id="barra-car" class="hide"><div></div></div>
 <div id="f-elenco"></div>
 <button id="f-piu" aria-label="aggiungi">+</button>
 <input type="file" id="f-input" multiple class="hide">
 <div id="f-menu" class="hide"><div>
  <button class="btn q" id="f-carica">carica file</button>
  <button class="btn q" id="f-nuova">nuova cartella</button>
  <button class="btn q" id="f-vai">vai a un percorso…</button></div></div>
</div>

<div id="modulo" class="hide"><form id="m-form" autocomplete="off">
 <div class="lab" id="m-titolo">nuovo dispositivo</div>
 <label><span class="lab">nome</span><input id="m-nome" maxlength="24" placeholder="barca"></label>
 <div class="due"><label><span class="lab">indirizzo</span><input id="m-ind" autocapitalize="off"
   spellcheck="false" inputmode="url" placeholder="192.168.1.20 o barca.local"></label>
  <label><span class="lab">porta</span><input id="m-porta" inputmode="numeric" value="22"></label></div>
 <label><span class="lab">utente</span><input id="m-utente" autocapitalize="off" spellcheck="false" placeholder="pi"></label>
 <label><span class="lab">comandi rapidi (uno per riga)</span><textarea id="m-comandi" autocapitalize="off"
   spellcheck="false" placeholder="htop&#10;df -h&#10;sudo systemctl status pi-dash"></textarea></label>
 <p class="nota">Nessuna password viene salvata: la scrivi nel terminale quando serve. Con
  «copia la chiave» la scrivi una volta sola, poi entri senza e funzionano anche i file.</p>
 <div class="strum" style="margin:0"><button class="btn f" id="m-salva">salva</button>
  <button type="button" class="btn q f" id="m-annulla">annulla</button></div>
 <div class="strum" style="margin:0"><button type="button" class="btn q f" id="m-copia">copia la chiave</button>
  <button type="button" class="btn r f" id="m-togli">elimina</button></div>
</form></div>
<div id="toast"></div>

<script src="/static/xterm.js"></script><script src="/static/addon-fit.js"></script>
<script>
"use strict";
const $=id=>document.getElementById(id);
const qs=new URLSearchParams(location.search);
let tok=qs.get('t')||'';
try{if(tok)localStorage.setItem('pidash-term',tok);else tok=localStorage.getItem('pidash-term')||'';}catch(e){}
const pausa=ms=>new Promise(r=>setTimeout(r,ms));
let S={host:[],sessioni:[],chiave:'',max_sessioni:4};
let vista='home';

function toast(t,ok){const e=$('toast');e.textContent=t;e.className='on'+(ok?' ok':'');
  clearTimeout(toast.t);toast.t=setTimeout(()=>e.className='',ok?1800:4200);}
class Err extends Error{constructor(m,s){super(m);this.status=s;}}
async function api(path,body){
  const o={headers:{'X-Token':tok},cache:'no-store'};
  if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify(body);}
  const r=await fetch(path,o);
  let d={};try{d=await r.json();}catch(e){}
  if(!r.ok)throw new Err(d.errore||('errore '+r.status),r.status);
  return d;
}
function el(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
function mostra(v){vista=v;for(const x of['home','term','file'])$('v-'+x).classList.toggle('hide',x!==v);
  if(v!=='term')document.documentElement.style.overflow='';}
const trova=id=>S.host.find(h=>h.id===id);
const sotto=h=>h.locale?'questo pi · shell locale':(h.utente?h.utente+'@':'')+h.indirizzo+(h.porta!==22?':'+h.porta:'');

// --- host ------------------------------------------------------------------
async function carica(){
  try{S=await api('/api/stato');$('stato').textContent='pi collegato';$('dot').style.background='#30d158';}
  catch(e){$('stato').textContent=e.status===403?'codice mancante: riapri il link con ?t=…':'pi-dash non risponde';
    $('dot').style.background='#ff453a';return false;}
  disegnaHome();return true;
}
function disegnaHome(){
  const box=$('host');box.replaceChildren();
  for(const h of S.host){
    const c=el('div','card');
    c.append(el('div','nome',h.nome));
    const ed=el('button','icon',h.locale?'':'✎');ed.setAttribute('aria-label','modifica');
    if(h.locale)ed.disabled=true;else ed.onclick=()=>modulo(h);
    c.append(ed,el('div','sub',sotto(h)));
    const az=el('div','az');
    const t=el('button','btn o f','terminale');t.onclick=()=>apri(h.id);
    const f=el('button','btn q f','file');f.onclick=()=>entra_file(h.id);
    az.append(t,f);c.append(az);box.append(c);
  }
  const ap=$('aperte');ap.replaceChildren();
  for(const s of S.sessioni){const b=el('button','chip'+(s.finita?'':' on'),s.titolo+(s.finita?' · chiuso':' ↩'));
    b.onclick=()=>riprendi(s);ap.append(b);}
  $('aperte-box').classList.toggle('hide',!S.sessioni.length);
  const k=S.chiave;
  $('chiave-nota').textContent=k?'Per entrare senza password, «copia la chiave» dal modulo del dispositivo, oppure incolla questa riga in ~/.ssh/authorized_keys:'
    :'Il pi non ha ancora una chiave ssh: serve per i file e per entrare senza password.';
  $('chiave-testo').textContent=k;$('chiave-testo').classList.toggle('hide',!k);
  $('crea-chiave').classList.toggle('hide',!!k);
}
$('crea-chiave').onclick=async()=>{try{S=await api('/api/chiave',{});disegnaHome();toast('chiave creata',1);}catch(e){toast(e.message);}};
let mod=null;
function modulo(h){
  mod=h||null;$('m-titolo').textContent=h?'modifica '+h.nome:'nuovo dispositivo';
  $('m-nome').value=h?h.nome:'';$('m-ind').value=h?h.indirizzo:'';$('m-porta').value=h?h.porta:22;
  $('m-utente').value=h?h.utente:'';$('m-comandi').value=h?h.comandi.join('\n'):'';
  $('m-togli').classList.toggle('hide',!h);$('m-copia').classList.toggle('hide',!h);
  $('modulo').classList.remove('hide');
}
$('aggiungi').onclick=()=>modulo(null);
$('m-annulla').onclick=()=>$('modulo').classList.add('hide');
$('modulo').onclick=e=>{if(e.target.id==='modulo')$('modulo').classList.add('hide');};
$('m-form').onsubmit=async e=>{e.preventDefault();
  const d={nome:$('m-nome').value,indirizzo:$('m-ind').value,porta:$('m-porta').value.trim()||'22',
    utente:$('m-utente').value,comandi:$('m-comandi').value};
  if(mod)d.id=mod.id;
  try{S=await api('/api/host',d);$('modulo').classList.add('hide');disegnaHome();toast('salvato',1);}
  catch(x){toast(x.message);}
};
$('m-togli').onclick=async()=>{if(!mod||!confirm('Eliminare '+mod.nome+'?'))return;
  try{S=await api('/api/host/togli',{id:mod.id});$('modulo').classList.add('hide');disegnaHome();}catch(x){toast(x.message);}};
$('m-copia').onclick=()=>{if(!mod)return;$('modulo').classList.add('hide');apri(mod.id,'chiave');};

// --- terminale ---------------------------------------------------------------
let term=null,fit=null,cur=null,coda='',invio=false;
const M={ctrl:false,alt:false};
async function prepara(){
  if(term)return;
  try{await document.fonts.load('14px M');}catch(e){}
  term=new Terminal({fontFamily:'ui-monospace, Menlo, "SF Mono", Consolas, monospace',fontSize:14,cursorBlink:true,
    scrollback:4000,allowProposedApi:false,macOptionIsMeta:true,
    theme:{background:'#000000',foreground:'#f2f2f7',cursor:'#ff9f0a',cursorAccent:'#000000',
      selectionBackground:'#3a3a3c',black:'#000000',red:'#ff453a',green:'#30d158',yellow:'#ffd60a',
      blue:'#0a84ff',magenta:'#bf5af2',cyan:'#64d2ff',white:'#f2f2f7',brightBlack:'#636366',
      brightRed:'#ff6961',brightGreen:'#4cd964',brightYellow:'#ffe066',brightBlue:'#409cff',
      brightMagenta:'#da8fff',brightCyan:'#70d7ff',brightWhite:'#ffffff'}});
  fit=new FitAddon.FitAddon();term.loadAddon(fit);term.open($('term'));
  term.onData(d=>{
    if(M.ctrl&&d.length===1){const c=d.toUpperCase().charCodeAt(0);
      if(c>=64&&c<=95)d=String.fromCharCode(c-64);else if(d===' ')d='\x00';mods('ctrl',false);}
    if(M.alt){d='\x1b'+d;mods('alt',false);}
    manda(d);
  });
  term.onResize(({cols,rows})=>{clearTimeout(prepara.t);prepara.t=setTimeout(()=>{
    if(cur&&!cur.finita)api('/api/term/dimensioni',{s:cur.id,cols,rows}).catch(()=>{});},150);});
}
function adatta(){
  const vv=window.visualViewport;
  document.documentElement.style.setProperty('--vh',(vv?vv.height:innerHeight)+'px');
  if(vista==='term'){window.scrollTo(0,0);if(fit)try{fit.fit();}catch(e){}}
}
if(window.visualViewport){visualViewport.addEventListener('resize',adatta);visualViewport.addEventListener('scroll',adatta);}
addEventListener('resize',adatta);
function mods(k,v){M[k]=v;document.querySelector('[data-mod="'+k+'"]').classList.toggle('on',v);}
function manda(d){if(!cur||cur.finita)return;coda+=d;if(!invio)svuota();}
async function svuota(){invio=true;
  while(coda&&cur){const d=coda,s=cur;coda='';
    try{await api('/api/term/scrivi',{s:s.id,dati:d});}catch(e){if(e.status===404)break;await pausa(300);coda=d+coda;}}
  invio=false;}
function b64(s){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return u;}
async function leggi(s){
  let errori=0;
  while(cur===s){
    try{
      const r=await api('/api/term/leggi?s='+encodeURIComponent(s.id)+'&da='+s.pos);
      if(cur!==s)return;
      errori=0;
      if(r.perso&&s.pos>0)term.write('\r\n\x1b[2m[… parte dell\'uscita non è più in memoria]\x1b[0m\r\n');
      if(r.dati)term.write(b64(r.dati));
      s.pos=r.fine;
      if(r.finita){finita(s,r.codice);return;}
    }catch(e){
      if(cur!==s)return;
      if(e.status===404){finita(s,null);return;}
      if(++errori===3)toast('connessione col pi persa: riprovo…');
      await pausa(Math.min(5000,500*errori));
    }
  }
}
function finita(s,codice){s.finita=true;
  $('fine-testo').textContent='terminale chiuso'+(codice!=null&&codice!==0?' (codice '+codice+')':'');
  $('fine').classList.remove('hide');}
function rapidi(h){const r=$('rapidi');r.replaceChildren();
  for(const c of(h?h.comandi:[])){const b=el('button','chip',c);
    b.addEventListener('pointerdown',e=>e.preventDefault());b.onclick=()=>{manda(c+'\r');term.focus();};r.append(b);}
  r.classList.toggle('hide',!r.childElementCount);}
async function entra(s){
  await prepara();
  cur=s;coda='';
  const h=trova(s.host);
  $('t-titolo').textContent=s.titolo;$('fine').classList.add('hide');
  $('t-file').classList.toggle('hide',!h);
  rapidi(h);mostra('term');document.documentElement.style.overflow='hidden';
  term.reset();adatta();term.focus();
  api('/api/term/dimensioni',{s:s.id,cols:term.cols,rows:term.rows}).catch(()=>{});
  leggi(s);
}
async function apri(hid,modo){
  await prepara();mostra('term');adatta();
  try{const r=await api('/api/term/apri',{host:hid,modo:modo||'shell',cols:term.cols,rows:term.rows});
    entra({id:r.id,titolo:r.titolo,host:r.host,pos:0,finita:false,modo:modo||'shell'});}
  catch(e){toast(e.message);mostra('home');carica();}
}
function riprendi(s){entra({id:s.id,titolo:s.titolo,host:s.host,pos:0,finita:s.finita});}
$('t-indietro').onclick=()=>{cur=null;mostra('home');carica();};
$('t-chiudi').onclick=async()=>{const s=cur;if(!s)return;
  if(!s.finita&&!confirm('Chiudere il terminale?'))return;
  cur=null;try{await api('/api/term/chiudi',{s:s.id});}catch(e){}mostra('home');carica();};
$('t-file').onclick=()=>{if(cur){const h=cur.host;cur=null;entra_file(h);}};
$('fine-riapri').onclick=()=>{if(cur){const h=cur.host,m=cur.modo;api('/api/term/chiudi',{s:cur.id}).catch(()=>{});cur=null;apri(h,m);}};
const TASTI={esc:'\x1b',tab:'\t',cc:'\x03'};
for(const b of $('tasti').children){
  b.addEventListener('pointerdown',e=>e.preventDefault());   // la tastiera del telefono resta aperta
  b.addEventListener('mousedown',e=>e.preventDefault());
  b.onclick=async()=>{
    const k=b.dataset.k,m=b.dataset.mod,t=b.dataset.t;
    if(m){mods(m,!M[m]);return;}
    if(t){manda(t);return;}
    if(k==='tastiera'){term.focus();return;}
    if(k==='incolla'){try{const x=await navigator.clipboard.readText();if(x)manda(x);}
      catch(e){toast('incolla: tieni premuto sul terminale e scegli «incolla»');}term.focus();return;}
    if(['su','giu','dx','sx'].includes(k)){
      const app=term.modes&&term.modes.applicationCursorKeysMode;
      manda((app?'\x1bO':'\x1b[')+{su:'A',giu:'B',dx:'C',sx:'D'}[k]);return;}
    if(TASTI[k]){manda(M.alt?'\x1b'+TASTI[k]:TASTI[k]);mods('alt',false);mods('ctrl',false);}
  };
}

// --- file ------------------------------------------------------------------
let fh='',fp='',fvoci=[],fgen=0,ftroncato=false;
const FC=new Map();           // elenchi già visti: si mostrano subito, poi si aggiornano
const ricorda=hid=>{try{return localStorage.getItem('pidash-fp-'+hid)||'';}catch(e){return '';}};
const ricordaSalva=(hid,p)=>{try{localStorage.setItem('pidash-fp-'+hid,p);}catch(e){}};
function dim(n){if(n<1024)return n+' B';const u=['kB','MB','GB','TB'];let i=-1;do{n/=1024;i++;}while(n>=1024&&i<3);
  return (n<10?n.toFixed(1):Math.round(n))+' '+u[i];}
function data(s){const d=new Date(s*1000);const p=x=>String(x).padStart(2,'0');
  return p(d.getDate())+'/'+p(d.getMonth()+1)+(d.getFullYear()!==new Date().getFullYear()?'/'+d.getFullYear():' '+p(d.getHours())+':'+p(d.getMinutes()));}
function genitore(p){const lead=p.startsWith('/')?'/':'',parti=p.split('/').filter(Boolean);
  if(parti.length>1)return lead+parti.slice(0,-1).join('/');return lead&&parti.length?'/':null;}
function entra_file(hid){file(hid,ricorda(hid),'avanti',false,true);}
async function file(hid,p,dir,fresco,ripiega){
  const gen=++fgen;
  if(hid!==fh){fh=hid;fp='';fvoci=[];$('f-elenco').replaceChildren();}
  if(p!==fp)chiudiFiltro();
  const h=trova(hid);$('f-titolo').textContent=h?h.nome:hid;mostra('file');
  const k=hid+'\0'+p;let mostrato=false;
  if(!fresco&&FC.has(k)){applica(FC.get(k),dir);mostrato=true;}
  $('f-spin').classList.add('on');
  try{
    const r=await api('/api/file/elenco?h='+encodeURIComponent(hid)+'&p='+encodeURIComponent(p));
    if(gen!==fgen)return;
    FC.set(k,r);FC.set(hid+'\0'+r.percorso,r);ricordaSalva(hid,r.percorso);
    applica(r,mostrato?null:dir);
  }catch(e){
    if(gen!==fgen)return;
    if(ripiega&&p){ricordaSalva(hid,'');return file(hid,'',dir);}
    if(mostrato){toast(e.message);}
    else{const b=el('div','vuoto');b.append(el('p','nota',e.message));
      const rp=el('button','btn q','riprova');rp.onclick=()=>file(hid,p,dir,true);b.append(rp);
      $('f-elenco').replaceChildren(b);}
  }finally{if(gen===fgen)$('f-spin').classList.remove('on');}
}
function applica(r,dir){
  fp=r.percorso;fvoci=r.voci;ftroncato=r.troncato;
  disegnaBricio();disegnaFile();
  if(dir){const b=$('f-elenco');b.classList.remove('av','ind');void b.offsetWidth;b.classList.add(dir==='indietro'?'ind':'av');}
}
function disegnaBricio(){
  const b=$('f-bricio');b.replaceChildren();
  const lead=fp.startsWith('/')?'/':'',parti=fp.split('/').filter(Boolean);
  const segs=lead?[['/','/']]:[];
  parti.forEach((n,i)=>segs.push([n,lead+parti.slice(0,i+1).join('/')]));
  segs.forEach(([n,p],i)=>{
    if(i&&!(lead&&i===1))b.append(el('span','sep','›'));
    const c=el('button','bc'+(i===segs.length-1?' on':''),n);
    c.onclick=()=>{if(p!==fp)file(fh,p,'indietro');};b.append(c);});
  b.scrollLeft=b.scrollWidth;
}
const figlio=n=>(fp==='/'?'':fp)+'/'+n;
function icona(cartella){
  const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
  s.setAttribute('viewBox','0 0 24 24');
  p.setAttribute('d',cartella?'M3 6.5A2.5 2.5 0 0 1 5.5 4h4l2 2.5h7A2.5 2.5 0 0 1 21 9v8.5a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z'
    :'M6 3h8l5 5v11a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z');
  s.append(p);return s;}
function disegnaFile(){
  const box=$('f-elenco'),q=$('f-filtro').value.trim().toLowerCase();box.replaceChildren();
  const voci=q?fvoci.filter(v=>v.nome.toLowerCase().includes(q)):fvoci;
  if(!voci.length){const b=el('div','vuoto');b.append(el('p','nota',q?'nessun risultato':'cartella vuota'));box.append(b);}
  for(const v of voci){
    const cart=v.tipo==='d'||v.tipo==='l'&&!v.dim;
    const r=el('div','riga'+(cart?' d':''));r.setAttribute('role','button');
    r.append(icona(cart),el('span','n',v.nome),el('span','m',cart?data(v.mod):dim(v.dim)+'\n'+data(v.mod)));
    r.onclick=()=>{if(cart)file(fh,figlio(v.nome),'avanti');else scarica(v.nome);};
    box.append(r);
  }
  if(ftroncato)box.append(el('p','nota','cartella con troppe voci: ne vedi solo una parte'));
}
function scarica(nome){
  const a=document.createElement('a');
  a.href='/api/file/scarica?h='+encodeURIComponent(fh)+'&p='+encodeURIComponent(figlio(nome))+'&t='+encodeURIComponent(tok);
  a.download=nome;document.body.append(a);a.click();a.remove();
}
function su(){const g=genitore(fp);if(g!==null)file(fh,g,'indietro');else{mostra('home');carica();}}
function apriFiltro(){$('f-filtro').classList.remove('hide');$('f-filtro').focus();}
function chiudiFiltro(){$('f-filtro').value='';$('f-filtro').classList.add('hide');}
$('f-indietro').onclick=su;
$('f-term').onclick=()=>apri(fh);
$('f-cerca').onclick=()=>{if($('f-filtro').classList.contains('hide'))apriFiltro();else{chiudiFiltro();disegnaFile();}};
$('f-filtro').oninput=disegnaFile;
$('f-filtro').onkeydown=e=>{if(e.key==='Enter')e.target.blur();};
$('f-piu').onclick=()=>$('f-menu').classList.remove('hide');
$('f-menu').onclick=e=>{if(e.target.id==='f-menu'||e.target.tagName==='BUTTON')$('f-menu').classList.add('hide');};
$('f-vai').onclick=()=>{const p=prompt('Percorso della cartella',fp);if(p&&p.trim())file(fh,p.trim(),'avanti');};
$('f-nuova').onclick=async()=>{const n=prompt('Nome della nuova cartella');if(!n)return;
  try{await api('/api/file/cartella',{h:fh,p:fp,nome:n});file(fh,fp,null,true);}catch(e){toast(e.message);}};
$('f-carica').onclick=()=>$('f-input').click();
$('f-input').onchange=async()=>{
  const files=[...$('f-input').files];$('f-input').value='';
  for(const f of files){
    if(fvoci.some(v=>v.nome===f.name)&&!confirm(f.name+' esiste già: sostituirlo?'))continue;
    try{await invia(f);toast(f.name+' caricato',1);}catch(e){toast(f.name+': '+e.message);}
  }
  file(fh,fp,null,true);
};
// gesti: scorri da sinistra verso destra = cartella superiore; tira giù dalla cima = filtro
let tx=0,ty=0,ty0=0;
$('v-file').addEventListener('touchstart',e=>{const t=e.touches[0];tx=t.clientX;ty=t.clientY;ty0=scrollY;},{passive:true});
$('v-file').addEventListener('touchend',e=>{const t=e.changedTouches[0],dx=t.clientX-tx,dy=t.clientY-ty;
  if(tx<80&&dx>70&&Math.abs(dy)<50)su();
  else if(ty0<=0&&dy>70&&Math.abs(dx)<40&&$('f-filtro').classList.contains('hide'))apriFiltro();},{passive:true});
function invia(f){return new Promise((ok,ko)=>{
  const x=new XMLHttpRequest(),bar=$('barra-car');
  x.open('POST','/api/file/carica?h='+encodeURIComponent(fh)+'&p='+encodeURIComponent(fp)+'&n='+encodeURIComponent(f.name));
  x.setRequestHeader('X-Token',tok);x.setRequestHeader('Content-Type','application/octet-stream');
  bar.classList.remove('hide');bar.firstChild.style.width='0';
  x.upload.onprogress=e=>{if(e.lengthComputable)bar.firstChild.style.width=(100*e.loaded/e.total)+'%';};
  x.onload=()=>{bar.classList.add('hide');if(x.status===200)ok();else{let m='errore '+x.status;
    try{m=JSON.parse(x.responseText).errore||m;}catch(e){}ko(new Error(m));}};
  x.onerror=()=>{bar.classList.add('hide');ko(new Error('connessione interrotta'));};
  x.send(f);
});}

// --- avvio -----------------------------------------------------------------
(async()=>{
  adatta();
  if(!tok){$('stato').textContent='codice mancante: inquadra il qr sul dashboard';return;}
  const ok=await carica();
  const h=decodeURIComponent(location.hash.slice(1));
  if(ok&&h&&trova(h)){history.replaceState(null,'',location.pathname+location.search);apri(h);}
  setInterval(()=>{if(vista==='home'&&!document.hidden&&$('modulo').classList.contains('hide'))carica();},5000);
})();
</script></body></html>
"""
