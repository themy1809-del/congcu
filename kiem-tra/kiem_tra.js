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
  { const q=await b.newPage(); const e3=[]; q.on('pageerror',e=>e3.push(e.message)); await q.goto(F('marking-pro.html')); await q.waitForFunction(()=>window.__mark&&window.__mark.mpxInsertURL,null,{timeout:20000});
    const r=await q.evaluate(async()=>{ const M=window.__mark, c=document.createElement('canvas'); c.width=800; c.height=500; const x=c.getContext('2d'); x.fillStyle='#ddd'; x.fillRect(0,0,800,500); const u=c.toDataURL();
      M.loadImageFromSrc(u,'kt'); await new Promise(r=>setTimeout(r,300)); const k=document.createElement('canvas'); k.width=200; k.height=100;
      const m=await M.mpxInsertURL(k.toDataURL(),'chen.png'); m.x2=m.x1+900; M.render(); const out=M.mpxRenderOut('png');
      M.state.marks.push({id:'kt1',type:'arw',st:'solid',color:'#f00',width:5,x1:10,y1:10,x2:200,y2:100}); M.pushHistory(); await M.hxSave(true);
      const a=await M.hxIdx(); const e=a.find(z=>z.id===M.HX.cur); return {img:!!M.state.mpxImgs[m.iid], ar:Math.round(m.ar*100)/100, grown:out.grown, w:out.canvas.width, hx:e?e.n:-1, rg:document.querySelectorAll('.rg').length}; });
    (r.img&&r.ar===2)?ok('Marking Pro: chen anh len ban ve (giu ti le 2:1)'):bad('Marking Pro chen anh: '+JSON.stringify(r));
    (r.grown&&r.w>800)?ok('Marking Pro: xuat anh tu noi nen khi nhan vuot khung ('+r.w+' px)'):bad('Marking Pro xuat noi nen: '+JSON.stringify(r));
    (r.hx===2)?ok('Marking Pro: lich su tu luu, ghi dung so nhan'):bad('Marking Pro lich su: '+JSON.stringify(r));
    (r.rg===6)?ok('Marking Pro: thanh cong cu chia 6 nhom'):bad('Marking Pro nhom cong cu: '+r.rg);
    const r2=await q.evaluate(()=>{ const M=window.__mark, S=M.state; S.mpx.bd.fmt='pre'; S.mpx.bd.pre='W-'; S.mpx.bd.next=7; M.setTool('bdg');
      document.getElementById('cmdIn'); return {t:S.tool}; });
    const pt=await q.evaluate(()=>{ const v=window.__mark.state.view, r=document.getElementById('cv').getBoundingClientRect(); return [r.left+60*v.scale+v.ox, r.top+440*v.scale+v.oy, 60*v.scale]; });
    await q.mouse.click(pt[0],pt[1]); await q.mouse.click(pt[0]+Math.max(40,pt[2]*2),pt[1]);
    const bd=await q.evaluate(()=>window.__mark.state.marks.filter(m=>m.type==='bdg').map(m=>m.text).join(','));
    bd==='W-7,W-8'?ok('Marking Pro: huy hieu danh so tu tang W-7, W-8'):bad('Marking Pro huy hieu: '+bd);
    await q.keyboard.press('Control+k'); await q.keyboard.type('lich su'); const top=await q.$eval('.cmd-it .cmd-nm',e=>e.textContent); await q.keyboard.press('Escape');
    /Lịch sử/.test(top)?ok('Marking Pro: o tim lenh (Ctrl+K) tim khong dau'):bad('Marking Pro tim lenh: '+top);
    e3.length?bad('marking-pro.html loi: '+e3.join(' | ')):ok('marking-pro.html khong loi khi chen anh / luu lich su'); await q.close(); }
  { const q=await b.newPage(); const e4=[]; q.on('pageerror',e=>e4.push(e.message)); await q.goto(F('nha-3d.html')); await q.waitForTimeout(600);
    const r=await q.evaluate(()=>{ const N=window.__n3; localStorage.removeItem('nha3d'); N.demo(); const l=N.S.lv[0]; return {lv:N.S.lv.length, rooms:l.rooms.map(x=>(Math.abs(N.polyArea(x.pts))/1e6).toFixed(2)).join(','), items:l.items.length, obj:N.toOBJ().split('\n').filter(x=>x[0]==='f').length}; });
    r.rooms==='30.00,12.80,11.20'?ok('Nha 3D: tu nhan 3 phong 30 / 12,8 / 11,2 m2'):bad('Nha 3D tu nhan phong: '+r.rooms);
    (r.lv===2&&r.items===8)?ok('Nha 3D: nha mau 2 tang, 8 do noi that'):bad('Nha 3D nha mau: '+JSON.stringify(r));
    r.obj>500?ok('Nha 3D: xuat OBJ ('+r.obj+' mat)'):bad('Nha 3D OBJ: '+r.obj);
    const mg=await q.evaluate(()=>{ localStorage.setItem('nha3d',JSON.stringify({walls:[{id:1,a:[0,0],b:[4000,0]}],ops:[],cfg:{t:200,h:3000,n:3,rf:'flat',rp:30,ro:500}})); return 1; }); await q.reload(); await q.waitForTimeout(500);
    const m=await q.evaluate(()=>{ const S=window.__n3.S; return S.v+'/'+S.lv.length+'/'+S.lv[2].walls.length+'/'+S.lv[0].h; }); m==='2/3/1/3000'?ok('Nha 3D: mo du lieu ban 1.0 (3 tang) dung'):bad('Nha 3D chuyen ban 1.0: '+m);
    e4.length?bad('nha-3d.html loi: '+e4.join(' | ')):ok('nha-3d.html khong loi'); await q.evaluate(()=>localStorage.clear()); await q.close(); }
  { const q=await b.newPage(); const e5=[]; q.on('pageerror',e=>e5.push(e.message)); await q.goto(F('marking-pro.html')); await q.waitForFunction(()=>window.__mark&&window.__mark.fixText,null,{timeout:20000}); await q.waitForTimeout(300);
    const r=await q.evaluate(async()=>{ const M=window.__mark, w=ms=>new Promise(r=>setTimeout(r,ms)), c=document.createElement('canvas'); c.width=600; c.height=400; const x=c.getContext('2d'); x.fillStyle='#b8b0f8'; x.fillRect(0,0,600,400); x.fillStyle='#201a5a'; x.font='bold 36px Arial'; x.textAlign='center'; x.fillText('SEC 33A',300,45);
      M.loadImageFromSrc(c.toDataURL('image/png'),'phang'); await w(300); const a=M.fixText({x:200,y:8,w:200,h:50},'SEC 33C'); await w(200);
      const d=a.cv.getContext('2d').getImageData(0,0,a.W,a.H).data; let mx=0; for(let i=0;i<d.length;i+=4) mx=Math.max(mx,Math.abs(d[i]-184),Math.abs(d[i+1]-176),Math.abs(d[i+2]-248));
      const t=M.state.marks.find(m=>m.type==='text'), o=M.mpxRenderOut('png'), blob=await new Promise(r=>o.canvas.toBlob(r)), png=await M.pngEmbed(blob,await M.embedObj()), bm=await createImageBitmap(png);
      const f=new File([png],'x_marked.png',{type:'image/png'}); M.state.marks=[]; M.loadImageFile(f,false); await w(700); const back=M.state.marks.map(m=>m.text||m.type).join(',');
      const flat=await M.pngProject(new File([blob],'y.png',{type:'image/png'})); M.state.marks.push({id:'r9',type:'red',mode:'black',s:9,x1:1,y1:1,x2:50,y2:50}); const why=M.embedWhy();
      const cv=document.querySelector('canvas').getBoundingClientRect(), wr=document.querySelector('canvas').parentElement.getBoundingClientRect();
      return {mx,size:t.size,x:t.x,same:o.canvas.width+'x'+o.canvas.height,bm:bm.width,back,flat:flat===null,why,gap:Math.abs(cv.height-wr.height)}; });
    (r.mx<=6&&Math.abs(r.size-36)<=3&&Math.abs(r.x-300)<4)?ok('Marking Pro: Thay chu tren anh phang (nen sach, dung co, dung cho)'):bad('Marking Pro thay chu: '+JSON.stringify(r));
    (r.back==='SEC 33C'&&r.bm===600&&r.flat)?ok('Marking Pro: PNG xuat ra mo lai sua duoc'):bad('Marking Pro PNG mo lai: '+JSON.stringify(r));
    r.why==='red'?ok('Marking Pro: co vung Che thi khong kem anh goc'):bad('Marking Pro: LO anh goc khi co vung Che');
    r.same==='600x400'?ok('Marking Pro: nhan nam trong anh thi khong noi vien'):bad('Marking Pro noi vien thua: '+r.same);
    const r2=await q.evaluate(async()=>{ const M=window.__mark, w=ms=>new Promise(r=>setTimeout(r,ms)), c=document.createElement('canvas'); c.width=600; c.height=400; const x=c.getContext('2d'); x.fillStyle='#dddddd'; x.fillRect(0,0,600,400); x.fillStyle='#000'; x.fillRect(100,100,60,30);
      const im=s=>new Promise(r=>{ const i=new Image(); i.onload=()=>{ const k=document.createElement('canvas'); k.width=600; k.height=400; const g=k.getContext('2d'); g.drawImage(i,0,0); r([g.getImageData(130,115,1,1).data[0],g.getImageData(330,215,1,1).data[0]]); }; i.src=s; });
      M.state.marks=[]; M.loadImageFromSrc(c.toDataURL('image/png'),'cat'); await w(300); await M.regDo('cut',{x:90,y:90,w:80,h:50}); const p=M.state.marks.find(m=>m.fix==='cut'); ['x1','x2'].forEach(k=>p[k]+=200); ['y1','y2'].forEach(k=>p[k]+=100);
      M.state.marks.push({id:'n1',type:'text',text:'N1',x:50,y:50,size:20,color:'#f00',align:'center'}); const out={};
      for(const [k,t] of [['png','image/png'],['jpg','image/jpeg'],['webp','image/webp']]){ const o=M.mpxRenderOut(k), bl=await new Promise(r=>o.canvas.toBlob(r,t,0.92)), f=await M.pngEmbed(bl,await M.embedObj(k)), bm=await createImageBitmap(f), j=await M.projRead(new File([f],'a.'+k,{type:t})), px=j?await im(j.image):[]; out[k]=[bm.width,j&&j.marks.map(m=>m.text||m.type).join(','),px[0]>200,px[1]<40].join('/'); }
      M.state.marks=M.state.marks.filter(m=>m.type==='text'); localStorage.setItem('mp_keep','0'); await M.eraDo([[95,115],[165,115]],22); localStorage.removeItem('mp_keep'); const e=await M.embedObj('png'); out.era=(await im(e.image))[0]>200;
      x.fillStyle='#dddddd'; x.fillRect(0,0,600,400); x.fillStyle='#000'; x.fillRect(0,198,600,5); x.fillStyle='#d00000'; x.font='bold 40px Arial'; x.textAlign='center'; x.fillText('72-72',300,214);
      const kp=async fn=>{ M.state.marks=[]; M.loadImageFromSrc(c.toDataURL('image/png'),'giu'); await w(300); await fn(); const i=new Image(); i.src=(await M.embedObj('png')).image; await i.decode(); const k=document.createElement('canvas'); k.width=600; k.height=400; const g=k.getContext('2d'); g.drawImage(i,0,0); const L=g.getImageData(230,200,140,1).data, A=g.getImageData(230,175,140,50).data; let gap=0,red=0; for(let q=0;q<L.length;q+=4) if(L[q]>90) gap++; for(let q=0;q<A.length;q+=4) if(A[q]-A[q+1]>60) red++; return gap+'/'+red; };
      out.keep=[await kp(()=>M.regDo('keep',{x:235,y:176,w:130,h:48})), await kp(()=>M.eraDo([[240,200],[360,200]],26))].join(' ');
      const d=new jspdf.jsPDF(); d.text('A',10,10); d.addPage(); const u=new Uint8Array(d.output('arraybuffer')), z=new TextEncoder().encode(JSON.stringify({marks:[],image:'data:image/png;base64,AA'})), v=M.pdfAdd(u,new Uint8Array([0,...z])), jj=await M.projRead(new File([v],'a.pdf')), pd=await (window.pdfjsLib.getDocument({data:v.slice()}).promise); out.pdf=pd.numPages+'/'+!!jj; return out; });
    ['png','jpg','webp'].forEach(k=>r2[k]==='600/N1/true/true'?ok('Marking Pro: '+k.toUpperCase()+' da cat dan mo lai sua duoc, khong lo phan da xoa'):bad('Marking Pro '+k+' mo lai: '+r2[k]));
    r2.keep==='0/0 0/0'?ok('Marking Pro: tay chu giu nguyen net ke phia duoi (0 cho ho, 0 vet chu)'):bad('Marking Pro giu chu the: '+r2.keep);
    const r3=await q.evaluate(async()=>{ const M=window.__mark, w=ms=>new Promise(r=>setTimeout(r,ms)), c=document.createElement('canvas'); c.width=800; c.height=400; const x=c.getContext('2d'); x.fillStyle='#c02060'; x.fillRect(0,0,800,400); x.textAlign='center'; x.textBaseline='middle'; x.font='bold 34px Arial'; x.fillStyle='#201a5a'; x.fillText('SEC 33A',150,60); x.fillText('SEC 33B',400,60); x.save(); x.translate(650,60); x.rotate(-0.08); x.fillText('SEC 33C',0,0); x.restore(); x.fillStyle='#ffb020'; x.font='bold 24px Arial'; x.fillText('TED1101',400,250);
      M.state.marks=[]; M.loadImageFromSrc(c.toDataURL('image/png'),'lenh'); await w(300); const a=await M.runCmd('tôi muốn thay đổi 33A thành 33C và 33C thành 33A, ngoài ra không thêm gì'), t=M.state.marks.filter(m=>m.type==='text').map(m=>[m.text,m.x>400?'P':'T',Math.abs(m.size-34)<1.5,Math.abs((m.rot||0)-(m.x>400?-0.08:0))<0.02].join('/')).sort().join(' ');
      const z=await M.runCmd('xoá chữ TED9999'), y=await M.runCmd('đổi TED1101 thành TED1201'); return {n:a.n,t,z:z.n,y:y.n,p:JSON.stringify([M.parseCmd('hoán đổi 33A và 33C').J,M.parseCmd('33A -> 33C').J,M.parseCmd('xoá chữ 5-5').J])}; });
    (r3.n===2&&r3.t==='A/P/true/true C/T/true/true')?ok('Marking Pro: ra lenh hoan doi 33A / 33C dung cho, dung co, dung do nghieng, khong dung 33B'):bad('Marking Pro ra lenh: '+JSON.stringify(r3));
    (r3.z===0&&r3.y===1)?ok('Marking Pro: khong co chu thi bao, co chu thi sua'):bad('Marking Pro ra lenh tim chu: '+JSON.stringify(r3));
    const r4=await q.evaluate(async()=>{ const o=[]; for(const [k,s] of [['',22],['bold ',22],['',34],['bold ',34]]){ const c=document.createElement('canvas'); c.width=600; c.height=200; const x=c.getContext('2d'); x.fillStyle='#eee'; x.fillRect(0,0,600,200); x.fillStyle='#d00'; x.font=k+s+'px Arial'; x.fillText('TED1101',200,70); x.fillText('TED1102',200,140); const r=await window.__mark.findText(c,'TED1101'); o.push(r.length===1&&r[0].t.bold===!!k&&Math.abs(r[0].s-s)<1); } return o.join(','); });
    r4==='true,true,true,true'?ok('Marking Pro: phan biet net dam / thuong, TED1101 / TED1102'):bad('Marking Pro net chu: '+r4);
    r3.p==='[[["33A","33C"],["33C","33A"]],[["33A","33C"]],[["5-5",""]]]'?ok('Marking Pro: hieu 3 mau cau lenh'):bad('Marking Pro hieu lenh: '+r3.p);
    r2.era?ok('Marking Pro: Tay bu nen sach'):bad('Marking Pro: Tay chua sach'); r2.pdf==='2/true'?ok('Marking Pro: PDF kem du lieu van doc duoc, mo lai duoc'):bad('Marking Pro PDF: '+r2.pdf);
    r.gap<1?ok('Marking Pro: vung ve cao dung khung'):bad('Marking Pro vung ve lech '+r.gap+' px');
    e5.length?bad('marking-pro.html (4.3) loi: '+e5.join(' | ')):ok('marking-pro.html (4.3) khong loi'); await q.close(); }
  await b.close(); console.log(fail?('\nCON '+fail+' LOI'):'\nDAT HET'); process.exit(fail?1:0); })();
