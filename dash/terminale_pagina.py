"""Pagina del terminale per il telefono (servita da `dash/terminale.py`).

Tre viste nella stessa pagina: host (con le sessioni aperte e la chiave del Pi), terminale
(xterm.js servito dal Pi, barra con Esc, Tab, Ctrl, frecce e comandi rapidi) e file (cartelle,
scarica, carica, nuova cartella). Ogni testo che arriva dal Pi va nel DOM con `textContent`,
mai come HTML: i nomi dei file possono contenere di tutto.
"""
from __future__ import annotations

PAGINA = r"""<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,interactive-widget=resizes-content">
<meta name="theme-color" content="#1d1815">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="terminale">
<link rel="apple-touch-icon" href="/icona.png"><link rel="icon" href="/icona.png">
<title>pi-dash · terminale</title>
<link rel="stylesheet" href="/static/xterm.css">
<style>
@font-face{font-family:G;src:url(/fonts/SpaceGrotesk.ttf)}
@font-face{font-family:M;src:url(/fonts/SpaceMono-Regular.ttf)}
:root{--bg:#1d1815;--panel:#2a2320;--cream:#eee4cd;--tan:#a59b8c;--orange:#ee7b50;
      --amber:#f2bb5b;--pink:#e8505b;--line:#5b514a;--vh:100vh;
      --st:env(safe-area-inset-top);--sb:env(safe-area-inset-bottom)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--cream);overscroll-behavior:none}
body{font:16px/1.35 G,system-ui,sans-serif}
button{font:inherit;color:inherit;cursor:pointer}
.lab{font:12px M,monospace;color:var(--tan);letter-spacing:.04em}
.hide{display:none!important}
.vista{max-width:560px;margin:0 auto;padding:calc(12px + var(--st)) 16px calc(24px + var(--sb))}
header{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
#dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--line);margin-right:7px}
h2{font:12px M,monospace;color:var(--tan);letter-spacing:.04em;font-weight:400;margin:22px 0 8px}
.card{background:var(--panel);border-radius:16px;padding:12px 14px;margin-bottom:10px;
      display:grid;grid-template-columns:1fr auto;gap:4px 10px;align-items:center}
.card .nome{font-size:20px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card .sub{font:12px M,monospace;color:var(--tan);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card .az{grid-column:1/-1;display:flex;gap:8px;margin-top:8px}
.btn{border:0;border-radius:12px;padding:11px 14px;background:var(--cream);color:var(--bg);font-weight:600;
     min-height:44px}
.btn.o{background:var(--orange)}.btn.q{background:none;border:1px solid var(--line);color:var(--cream)}
.btn.r{background:none;border:1px solid var(--pink);color:var(--pink)}
.btn.f{flex:1}
.icon{border:0;background:none;color:var(--tan);font:20px M,monospace;width:44px;height:44px;border-radius:12px}
.icon:active{background:var(--panel)}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{border:1px solid var(--line);background:none;border-radius:999px;padding:8px 13px;font:13px M,monospace;color:var(--cream)}
.chip.on{border-color:var(--amber);color:var(--amber)}
#chiave pre{white-space:pre-wrap;word-break:break-all;font:11px M,monospace;color:var(--tan);
            background:var(--panel);border-radius:12px;padding:10px;margin:8px 0;user-select:all;-webkit-user-select:all}
#toast{position:fixed;left:16px;right:16px;bottom:calc(16px + var(--sb));max-width:528px;margin:0 auto;
       background:var(--pink);color:var(--bg);border-radius:12px;padding:12px 14px;font-weight:600;z-index:30;
       transition:opacity .2s;opacity:0;pointer-events:none}
#toast.on{opacity:1}
#toast.ok{background:var(--amber)}
/* terminale */
#v-term{position:fixed;left:0;right:0;top:0;height:var(--vh);display:flex;flex-direction:column;
        padding:calc(6px + var(--st)) 0 0;background:var(--bg)}
.barra{display:flex;align-items:center;gap:4px;padding:0 6px}
.barra .tit{flex:1;min-width:0;font-weight:600;font-size:17px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#rapidi{display:flex;gap:6px;overflow-x:auto;padding:4px 8px 6px;scrollbar-width:none}
#rapidi::-webkit-scrollbar{display:none}
#rapidi .chip{white-space:nowrap;flex:none}
#term{flex:1;min-height:0;padding:2px 4px 0 6px}
#tasti{display:flex;gap:5px;padding:6px 6px calc(6px + var(--sb));overflow-x:auto;scrollbar-width:none;
       background:var(--panel)}
#tasti::-webkit-scrollbar{display:none}
#tasti button{flex:none;min-width:44px;height:40px;border:0;border-radius:9px;background:var(--bg);
              color:var(--cream);font:14px M,monospace;padding:0 10px;touch-action:manipulation}
#tasti button.on{background:var(--amber);color:var(--bg)}
#fine{position:absolute;left:12px;right:12px;bottom:calc(64px + var(--sb));background:var(--panel);
      border:1px solid var(--line);border-radius:14px;padding:12px;display:flex;gap:8px;align-items:center}
#fine span{flex:1}
/* file */
#percorso{display:flex;gap:8px;margin:4px 0 10px}
#percorso input{flex:1;min-width:0}
input,textarea{font:16px G,sans-serif;padding:11px 12px;border-radius:12px;border:1px solid var(--line);
               background:var(--panel);color:var(--cream);width:100%}
textarea{font:14px M,monospace;min-height:96px}
input::placeholder,textarea::placeholder{color:var(--tan)}
.strum{display:flex;gap:8px;margin-bottom:10px}
.riga{display:flex;align-items:center;gap:10px;padding:11px 4px;border-bottom:1px solid var(--panel);
      min-height:48px;cursor:pointer}
.riga:active{background:var(--panel)}
.riga .ic{width:22px;flex:none;color:var(--tan);font:15px M,monospace;text-align:center}
.riga.d .ic{color:var(--amber)}
.riga .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.riga.d .n{font-weight:600}
.riga .m{font:11px M,monospace;color:var(--tan);text-align:right;flex:none}
#barra-car{height:6px;border-radius:3px;background:var(--panel);overflow:hidden;margin-bottom:10px}
#barra-car div{height:100%;width:0;background:var(--orange);transition:width .2s}
/* modulo host */
#modulo{position:fixed;inset:0;background:rgba(10,8,7,.75);z-index:20;display:flex;align-items:flex-end;
        justify-content:center}
#modulo form{background:var(--bg);width:100%;max-width:560px;border-radius:20px 20px 0 0;
             padding:18px 16px calc(18px + var(--sb));max-height:92vh;overflow:auto;display:grid;gap:10px}
#modulo label{display:grid;gap:4px}
.due{display:grid;grid-template-columns:1fr 96px;gap:8px}
.nota{font-size:14px;color:var(--tan);margin:0}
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
 <div class="barra" style="padding:0;margin-bottom:6px"><button class="icon" id="f-indietro" aria-label="indietro">‹</button>
  <span class="tit" id="f-titolo"></span>
  <button class="icon" id="f-term" aria-label="terminale">&gt;_</button></div>
 <form id="percorso"><input id="f-percorso" autocomplete="off" autocapitalize="off" spellcheck="false"
   enterkeyhint="go" placeholder="cartella"><button class="btn q">vai</button></form>
 <div class="strum"><button class="btn q f" id="f-su">↑ su</button>
  <button class="btn q f" id="f-nuova">+ cartella</button>
  <button class="btn o f" id="f-carica">carica</button>
  <input type="file" id="f-input" multiple class="hide"></div>
 <div id="barra-car" class="hide"><div></div></div>
 <div id="f-elenco"></div>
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
  try{S=await api('/api/stato');$('stato').textContent='pi collegato';$('dot').style.background='#f2bb5b';}
  catch(e){$('stato').textContent=e.status===403?'codice mancante: riapri il link con ?t=…':'pi-dash non risponde';
    $('dot').style.background='#e8505b';return false;}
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
    const f=el('button','btn q f','file');f.onclick=()=>file(h.id,'');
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
  term=new Terminal({fontFamily:'M, ui-monospace, Menlo, monospace',fontSize:14,cursorBlink:true,
    scrollback:4000,allowProposedApi:false,macOptionIsMeta:true,
    theme:{background:'#1d1815',foreground:'#eee4cd',cursor:'#ee7b50',cursorAccent:'#1d1815',
      selectionBackground:'#5b514a',black:'#1d1815',red:'#e8505b',green:'#b5c77a',yellow:'#f2bb5b',
      blue:'#7fa7c9',magenta:'#d58fb0',cyan:'#8cc4b8',white:'#eee4cd',brightBlack:'#5b514a',
      brightRed:'#ff7a82',brightGreen:'#cfe08f',brightYellow:'#ffd27f',brightBlue:'#a3c4e0',
      brightMagenta:'#ecaccb',brightCyan:'#a9dccf',brightWhite:'#f6efdf'}});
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
$('t-file').onclick=()=>{if(cur){const h=cur.host;cur=null;file(h,'');}};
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
let fh='',fp='',fvoci=[];
function dim(n){if(n<1024)return n+' B';const u=['kB','MB','GB','TB'];let i=-1;do{n/=1024;i++;}while(n>=1024&&i<3);
  return (n<10?n.toFixed(1):Math.round(n))+' '+u[i];}
function data(s){const d=new Date(s*1000);const p=x=>String(x).padStart(2,'0');
  return p(d.getDate())+'/'+p(d.getMonth()+1)+(d.getFullYear()!==new Date().getFullYear()?'/'+d.getFullYear():' '+p(d.getHours())+':'+p(d.getMinutes()));}
async function file(hid,p){
  fh=hid;const h=trova(hid);$('f-titolo').textContent=h?h.nome:hid;mostra('file');
  $('f-elenco').replaceChildren(el('p','nota','carico…'));
  try{const r=await api('/api/file/elenco?h='+encodeURIComponent(hid)+'&p='+encodeURIComponent(p));
    fp=r.percorso;fvoci=r.voci;$('f-percorso').value=fp;disegnaFile(r.troncato);}
  catch(e){$('f-elenco').replaceChildren(el('p','nota',e.message));if(p)$('f-percorso').value=p;}
}
function figlio(n){return (fp==='/'?'':fp)+'/'+n;}
function disegnaFile(troncato){
  const box=$('f-elenco');box.replaceChildren();
  if(!fvoci.length)box.append(el('p','nota','cartella vuota'));
  for(const v of fvoci){
    const r=el('div','riga '+(v.tipo==='d'?'d':''));
    r.append(el('span','ic',v.tipo==='d'?'▸':v.tipo==='l'?'↪':'·'),el('span','n',v.nome+(v.tipo==='d'?'/':'')),
      el('span','m',v.tipo==='d'?data(v.mod):dim(v.dim)+'\n'+data(v.mod)));
    r.querySelector('.m').style.whiteSpace='pre';
    r.onclick=()=>{if(v.tipo==='d'||v.tipo==='l'&&!v.dim)file(fh,figlio(v.nome));else scarica(v.nome);};
    box.append(r);
  }
  if(troncato)box.append(el('p','nota','cartella con troppe voci: ne vedi solo una parte'));
}
function scarica(nome){
  const a=document.createElement('a');
  a.href='/api/file/scarica?h='+encodeURIComponent(fh)+'&p='+encodeURIComponent(figlio(nome))+'&t='+encodeURIComponent(tok);
  a.download=nome;document.body.append(a);a.click();a.remove();
}
$('f-indietro').onclick=()=>{mostra('home');carica();};
$('f-term').onclick=()=>apri(fh);
$('percorso').onsubmit=e=>{e.preventDefault();$('f-percorso').blur();file(fh,$('f-percorso').value.trim());};
$('f-su').onclick=()=>{if(fp&&fp!=='/')file(fh,fp.replace(/\/[^/]*$/,'')||'/');};
$('f-nuova').onclick=async()=>{const n=prompt('Nome della nuova cartella');if(!n)return;
  try{await api('/api/file/cartella',{h:fh,p:fp,nome:n});file(fh,fp);}catch(e){toast(e.message);}};
$('f-carica').onclick=()=>$('f-input').click();
$('f-input').onchange=async()=>{
  const files=[...$('f-input').files];$('f-input').value='';
  for(const f of files){
    if(fvoci.some(v=>v.nome===f.name)&&!confirm(f.name+' esiste già: sostituirlo?'))continue;
    try{await invia(f);toast(f.name+' caricato',1);}catch(e){toast(f.name+': '+e.message);}
  }
  file(fh,fp);
};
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
