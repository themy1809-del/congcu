// Kiem tra nhanh: node kiem-tra/kiem_tra.js   (can Playwright + Chromium)
// 1) moi phep tinh trong tinh-toan.html chay duoc voi so vi du, 2) cac so doi chieu da biet, 3) 3 cong cu con lai mo khong loi.
const {chromium}=require('playwright'); const path=require('path');
const F=f=>'file://'+path.resolve(__dirname,'..','cong-cu',f);
(async()=>{ const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}); let fail=0; const bad=m=>{ fail++; console.log('LOI  '+m); }, ok=m=>console.log('DAT  '+m);
  const p=await b.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); await p.goto(F('tinh-toan.html'));
  const r=await p.evaluate(()=>{ const T=window.__kt, out=[]; for(const k of Object.keys(T.CALC)){ T.go(T.CALC[k].g,k); if(!T.CALC[k].auto) document.getElementById('demo').click(); const e=document.getElementById('err').textContent; if(!T.last||e) out.push(k+': '+e); } return {n:Object.keys(T.CALC).length,out}; });
  r.out.length?bad('phep tinh loi: '+r.out.join(' | ')):ok(r.n+' phep tinh chay voi so vi du');
  const C=(k,v,N)=>p.evaluate(([k,v,N])=>{ const o=window.__kt.CALC[k].calc(v,N||12); return {kv:o.kv.map(x=>x[1]),rows:o.rows,chk:o.chk&&o.chk.map(c=>c[3])}; },[k,v,N]);
  const near=(a,b)=>Math.abs(a-b)<0.011, chk=(ten,a,b)=>near(a,b)?ok(ten+' = '+a):bad(ten+': ra '+a+', can '+b);
  let o=await C('obl',{h2:2649,h:523,d:2126,z:45,t:12},8); chk('Cat cheo ong L1 (trung app mau)',o.rows[1][3],2337.65); chk('Cat cheo ong L5',o.rows[5][3],834.35); chk('Cat cheo ong X8',o.rows[8][1],6679.03);
  o=await C('tee',{D:6000,d:5000,H:5500,t:0}); const o2=await C('kTee',{D:6000,d:5000,be:90,Lb:5500,Hb:5000,H:9000}); chk('Te vuong: sinh dai tai hong (2 phep phai trung)',o2.chk[9],3841.69);
  o=await C('e3',{h1:2000,h2:1500,h:2000,d:1000},8); chk('Co 3 doan: bung doan giua',o.rows[0][3],671.57);
  o=await C('kE3',{d:1000,A:90,h1:2000,h2:1500,h:2000}); chk('Co 3 doan: tam-tam',o.chk[26],3621.32);
  o=await C('kGore',{D:4000,Lc:1600,a1:11.25}); chk('Dot co: lung',o.chk[0],2395.65);
  o=await C('kCone2',{D0:3200,D1:4600,D2:5400,H1:3000,H2:1800}); chk('Non 2 tang: duong sinh tang duoi',o.chk[7],3080.58);
  const t=await p.evaluate(()=>window.__kt.evalExpr('tan(33)')); chk('tan 33 do',Math.round(t*1e6)/1e6,0.649408);
  errs.length?bad('tinh-toan.html loi trang: '+errs.join(' | ')):ok('tinh-toan.html khong loi trang');
  for(const [f,g] of [['marking-pro.html','__mark'],['thep-3d.html','__t3'],['nha-3d.html','__n3'],['ve-cad.html','__cad'],['pdf-xuong.html','__pdf'],['khoi-3d.html','__k3']]){ const q=await b.newPage(); const e2=[]; q.on('pageerror',e=>e2.push(e.message)); await q.goto(F(f)); await q.waitForTimeout(1200); const has=await q.evaluate(g=>!!window[g],g); (has&&!e2.length)?ok(f+' mo duoc'):bad(f+': '+(e2.join(' | ')||'khong khoi dong')); await q.close(); }
  { const q=await b.newPage(); await q.goto(F('ve-cad.html')); await q.waitForTimeout(300); const r=await q.evaluate(()=>{ const c=window.__cad; c.E=[]; c.setTool('line'); c.point([0,0]); c.mouse=[10,0]; c.cmd('2000'); c.cmd('1000<90'); c.cmd('@-2000,0'); c.cmd('0,0'); const d=c.toDxf(); return {n:c.E.length,len:c.E.map(o=>Math.round(Math.hypot(o.b[0]-o.a[0],o.b[1]-o.a[1]))).join(','),back:c.fromDxf(d).length}; }); (r.n===4&&r.len==='2000,1000,2000,1000'&&r.back===4)?ok('Ve CAD: ve chu nhat bang lenh go so, xuat va doc lai DXF'):bad('Ve CAD: '+JSON.stringify(r)); await q.close(); }
  { const q=await b.newPage(); await q.goto(F('ve-cad.html')); await q.waitForTimeout(300); const r=await q.evaluate(()=>{ const c=window.__cad; const L=(a,b)=>{ c.setTool('line'); c.point(a); c.point(b); c.setTool('sel'); }; c.E=[]; L([0,0],[2000,0]); L([1000,-500],[1000,500]); c.setTool('trim'); c.point([1500,0]); const t=c.E.filter(o=>o.t==='line'&&Math.abs(o.a[1])<1e-6&&Math.abs(o.b[1])<1e-6).map(o=>Math.round(Math.hypot(o.b[0]-o.a[0],o.b[1]-o.a[1]))).join(',');
      c.E=[]; L([0,0],[1000,0]); L([1000,0],[1000,800]); document.getElementById('fr').value='100'; c.setTool('fil'); c.point([500,0]); c.point([1000,400]); return {t,f:c.E.map(o=>o.t==='arc'?'R'+Math.round(o.r):Math.round(Math.hypot(o.b[0]-o.a[0],o.b[1]-o.a[1]))).join(',')}; }); (r.t==='1000'&&r.f==='900,700,R100')?ok('Ve CAD: cat xen va bo goc dung'):bad('Ve CAD cat xen / bo goc: '+JSON.stringify(r)); await q.close(); }
  await b.close(); console.log(fail?('\nCON '+fail+' LOI'):'\nDAT HET'); process.exit(fail?1:0); })();
