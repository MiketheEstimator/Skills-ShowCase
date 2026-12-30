// Small deterministic canvas illustrations. Render once at high DPI, including offline.
(() => {
  'use strict';
  function draw(canvas) {
    const kind = canvas.dataset.art;
    const ctx = canvas.getContext('2d');
    const w = 960, h = 520;
    canvas.width = 2*w;
    canvas.height = 2*h;
    ctx.scale(2,2);
    let seed = 89;
    function random() {
      seed = Math.imul(1664525,seed)+1013904223 >>> 0;
      return seed/4294967296;
    }
    const {PI,sin,cos,exp,pow,abs} = Math;
    function line(points, color, size=1, fill) {
      ctx.beginPath();
      for (const [x,y] of points) ctx.lineTo(x,y);
      if (fill) {ctx.fillStyle = fill; ctx.fill()}
      ctx.strokeStyle = color;
      ctx.lineWidth = size;
      ctx.stroke();
    }
    function dot(x,y,r,color) {
      ctx.beginPath(); ctx.arc(x,y,r,0,2*PI); ctx.fillStyle=color; ctx.fill();
    }
    function light(x,y,r,color) {
      const g=ctx.createRadialGradient(x,y,0,x,y,r);
      g.addColorStop(0,color); g.addColorStop(1,'transparent');
      ctx.fillStyle=g; ctx.fillRect(x-r,y-r,r*2,r*2);
    }
    const range = (n,fn) => Array.from({length:n},(_,i)=>fn(i));
    function grid(rgb) {
      light(490,250,530,'rgba('+rgb+',.15)');
      for(let x=10;x<w;x+=40) for(let y=0;y<h;y+=40) {
        const a = 'rgba('+rgb+',.075)';
        line([[x,y],[x+40,y],[x+40,y+40]],a,.85);
        if(x%160===10 && y%160===0) {
          line([[x-5,y],[x+5,y]],'rgba('+rgb+',.55)',1.4);
          line([[x,y-5],[x,y+5]],'rgba('+rgb+',.55)',1.4);
        }
      }
    }

    if (kind==='terrain') {
      grid('76,185,157');
      light(620,200,490,'#10685855');
      for (let i=0;i<440;i++) dot(random()*960,random()*395,random()*.9,'#8fffe966');
      const bell = (x,c,s)=>exp(-pow((x-c)/s,2));
      const at = (t,x,z,s,l)=>bell(x,t[0],s)*bell(z,t[1],l)*t[2];
      const noise=range(1200,()=>range(50,()=>random()-.5));
      function smooth(x,z) {
        const j=Math.floor(z),i=Math.floor(x);
        const a=(p)=>noise[i][p]*(i+1-x)+noise[i+1][p]*(x-i);
        return a(j)*(j+1-z)+a(j+1)*(z-j);
      }
      function height(x,z){
        const a=x-80*sin(z*6)-16*sin(z*17+x/40);
        const peaks=at([590,.27,164],a,z,110,.19)+at([365,.34,155],a,z,133,.15)
          +at([820,.17,130],a,z,165,.18)+at([135,.3,84],a,z,99,.2)
          +at([850,.73,151],a,z,186,.22)+at([500,.99,100],a,z,188,.19)
          +at([230,.6,92],a,z,172,.21);
        const rough=sin(x/40+z*17)*13+smooth(x/42,z*9)*47+smooth(x/12,z*19)*16+smooth(x/3,z*40)*4;
        return Math.max(2,peaks+(peaks/200+.2)*rough + 12*sin(x/87+z*23));
      }
      // Successive occluding survey strips recede toward the horizon.
      let previous;
      for(let i=0;i<=124;i++){
        const z=i/124, base=165+218*z+213*z*z;
        const edge=range(481,k=>[k*2,base-height(k*2,z)]);
        const level = Math.min(1,z*6);
        const surface = ctx.createLinearGradient(0,0,0,520);
        surface.addColorStop(0,'#0f3a37'); surface.addColorStop(.67,'#092425');surface.addColorStop(1,'#081618');
        line([...edge,[960,640],[0,640]],'transparent',1,surface);
        if(previous){
          for(let k=0;k<480;k+=4){
            const x=k*2, y=edge[k][1], slope=edge[k+4][1]-y;
            const intensity = Math.max(0,Math.min(1,(base-y)/150));
            const lit = Math.max(.12,Math.min(.98,(.38+slope*.06+intensity*.5)*(.2+.8*level)));
            line(edge.slice(k,k+5),'rgba(80,251,188,'+(lit*(i%5===0?.92:.54))+')',i%5===0?1.25:.8);
            line([previous[k],edge[k]],'rgba(90,232,202,'+lit*.4+')',.8);
            if(i%4===0 || random()<.11) dot(x,y,.6+lit*.68,'rgba(122,255,202,'+lit*.9+')');
          }
        }
        previous=edge;
      }
      // Elevated guideway with a smooth, swept centerline.
      const point=t=>[88+873*t+86*sin(t*PI*2.1),473-295*t-15*sin(t*PI*3.3)+8*cos(t*PI*4)];
      for(let i=0;i<42;i++){
        const t=i/42,[x,y]=point(t), depth=(1-t)*40+24+10*cos(t*28);
        const sz=2+(1-t)*3;
        line([[x-sz,y],[x-sz*.6,y+depth],[x+sz*.7,y+depth],[x+sz,y]],'#a8d7ba88',.65,'#142f2c');
        line([[x-sz,y],[x-sz*.6,y+depth]],'#f9c37888',1.2);
        line([[x-9,y+7],[x+8,y+7]],'#355549',3);
      }
      const route=range(301,i=>point(i/300));
      line(route.map(([x,y])=>[x,y+4]),'#051313',13);
      line(route.map(([x,y])=>[x,y+6]),'#507664',2);
      ctx.shadowColor='#ffa13a';ctx.shadowBlur=40;
      line(route,'#ffb044',6);
      ctx.shadowBlur=12;
      line(route,'#fff3b7',2.4);
      ctx.shadowBlur=0;
      for (const [t,label,dy] of [[.16,'0 km',72],[.52,'6 km',86],[.88,'12 km',82]]) {
        const [x,y]=point(t);
        light(x,y,35,'#ffac39aa');
        dot(x,y,8,'#fff5d0');dot(x,y,5.7,'#825321');dot(x,y,3.8,'#ffbb55');
        line([[x,y-11],[x,y-dy],[x+15,y-dy-15]],'#fff3d899',1);
        ctx.font='500 15px monospace';ctx.fillStyle='#ffedbe';ctx.fillText(label,x+21,y-dy-11);
      }
      return;
    }

    const colors={spec:'255,160,77',evidence:'83,166,255',atlas:'179,128,255',transform:'214,227,122',workbench:'234,107,145',observatory:'64,213,234',cathedral:'240,207,142',constant:'154,196,248'};
    const rgb=colors[kind];
    const c=a=>'rgba('+rgb+','+a+')';
    grid(rgb);
    light(476,267,393,c(.23));
    if(kind==='cathedral'){
      // Gothic pointed arch, rose window tracery, and warm candlelight glow.
      ctx.fillStyle='#0a080b';
      ctx.fillRect(0,0,w,h);
      light(480,220,390,'rgba(240,207,142,.18)');
      light(480,435,230,'rgba(201,138,74,.22)');
      // Subtle stone masonry lines
      for(let y=40;y<h;y+=48) line([[0,y],[w,y]],'rgba(200,155,78,.06)',1);
      // Flanking lancet arches
      for(const cx of [255,705]){
        ctx.beginPath();
        ctx.moveTo(cx-68,495);
        ctx.lineTo(cx-68,265);
        ctx.quadraticCurveTo(cx-68,175,cx,130);
        ctx.quadraticCurveTo(cx+68,175,cx+68,265);
        ctx.lineTo(cx+68,495);
        ctx.strokeStyle=c(.42); ctx.lineWidth=2.2; ctx.stroke();
        line([[cx,152],[cx,490]],c(.22),1.2);
        line([[cx-46,275],[cx-46,490]],c(.22),1);
        line([[cx+46,275],[cx+46,490]],c(.22),1);
        light(cx,408,72,'rgba(255,196,105,.24)');
        // Candle flame silhouette
        dot(cx,412,5.5,'#ffcf76'); dot(cx,409,2.6,'#fff8dc');
        line([[cx,418],[cx,456]],'#c2b493',3);
      }
      // Central grand pointed arch
      ctx.beginPath();
      ctx.moveTo(340,510);
      ctx.lineTo(340,248);
      ctx.quadraticCurveTo(340,108,480,42);
      ctx.quadraticCurveTo(620,108,620,248);
      ctx.lineTo(620,510);
      ctx.fillStyle='#0d090e'; ctx.fill();
      ctx.strokeStyle=c(.88); ctx.lineWidth=3.5; ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(362,510);
      ctx.lineTo(362,256);
      ctx.quadraticCurveTo(362,130,480,72);
      ctx.quadraticCurveTo(598,130,598,256);
      ctx.lineTo(598,510);
      ctx.strokeStyle=c(.45); ctx.lineWidth=1.6; ctx.stroke();
      // Rose window inside central arch
      const ry=216;
      light(480,ry,142,'rgba(240,207,142,.26)');
      ctx.beginPath(); ctx.arc(480,ry,84,0,2*PI); ctx.strokeStyle=c(.85); ctx.lineWidth=3; ctx.stroke();
      ctx.beginPath(); ctx.arc(480,ry,66,0,2*PI); ctx.strokeStyle=c(.48); ctx.lineWidth=1.4; ctx.stroke();
      ctx.beginPath(); ctx.arc(480,ry,22,0,2*PI); ctx.strokeStyle=c(.82); ctx.lineWidth=2; ctx.stroke();
      for(let i=0;i<12;i++){
        const a=i*PI/6;
        line([[480+cos(a)*22,ry+sin(a)*22],[480+cos(a)*84,ry+sin(a)*84]],c(.62),1.5);
        dot(480+cos(a)*54,ry+sin(a)*54,7,'rgba(181,68,58,.42)');
        dot(480+cos(a)*75,ry+sin(a)*75,3.2,'#f6e7c0');
      }
      dot(480,ry,9,'#f0cf8e'); dot(480,ry,4,'#fff8e6');
      // Center nave candles
      for(const [cx,cy] of [[440,425],[480,404],[520,425]]){
        light(cx,cy-12,56,'rgba(255,190,96,.32)');
        line([[cx,cy],[cx,495]],'#d6c7a8',4);
        dot(cx,cy-8,5,'#ffbc58'); dot(cx,cy-11,2.4,'#fff9e0');
      }
    } else if(kind==='constant'){
      // Reference gauge block, precision ticks, and subtle drifting calibration curve.
      for(let x=90;x<=870;x+=30){
        const major=x%90===0;
        line([[x,major?386:396],[x,major?414:404]],c(major?.7:.28),major?1.5:1);
      }
      line([[90,400],[870,400]],c(.38),1.4);
      // Nominal reference line (dashed)
      ctx.setLineDash([7,8]);
      line([[80,256],[880,256]],'rgba(255,255,255,.48)',1.5);
      ctx.setLineDash([]);
      // Slowly drifting measured trace
      const drift=[];
      for(let i=0;i<=180;i++){
        const t=i/180, x=80+t*800;
        const y=256+sin(t*PI*4)*48*exp(-pow(t-.52,2)*3.8)-pow(t,2.2)*56+sin(t*PI*14)*4;
        drift.push([x,y]);
      }
      ctx.shadowColor='rgba(154,196,248,.65)'; ctx.shadowBlur=16;
      line(drift,'#b8d8ff',3);
      ctx.shadowBlur=0;
      // Central archival gauge block (isometric brass/slate prism)
      const cx=480, cy=256;
      light(cx,cy,180,c(.22));
      line([[cx-92,cy-30],[cx,cy-72],[cx+92,cy-30],[cx,cy+12],[cx-92,cy-30]],c(.9),2.2,'#192738');
      line([[cx-92,cy-30],[cx-92,cy+22],[cx,cy+64],[cx,cy+12],[cx-92,cy-30]],c(.7),2,'#111c29');
      line([[cx+92,cy-30],[cx+92,cy+22],[cx,cy+64],[cx,cy+12],[cx+92,cy-30]],c(.78),2,'#1d2f44');
      // Concentric metrology reticle
      for(const [r,al] of [[126,.22],[102,.38]]){
        ctx.beginPath(); ctx.arc(cx,cy,r,0,2*PI); ctx.strokeStyle=c(al); ctx.lineWidth=1.2; ctx.stroke();
      }
      // Drift delta marker
      const px=668, py=256+sin(.735*PI*4)*48*exp(-pow(.735-.52,2)*3.8)-pow(.735,2.2)*56;
      line([[px,256],[px,py]],'#ffc16f',2);
      dot(px,256,4.5,'#fff'); dot(px,py,6,'#ffc16f'); dot(px,py,3,'#fff7df');
      ctx.font='500 13px monospace'; ctx.fillStyle='rgba(214,232,255,.82)';
      ctx.fillText('Δ 0.0031',px+12,py+4);
      ctx.fillText('PELL · 0001',104,108);
    } else if(kind==='transform'){
      // Delimited table transforming into structured JSON braces and verified rows.
      const leftX=175,topY=135,rowH=44,colW=76;
      for(let r=0;r<=5;r++){
        const y=topY+r*rowH;
        line([[leftX,y],[leftX+colW*3,y]],c(r===0?.95:.42),r===0?2.4:1.1);
      }
      for(let k=0;k<=3;k++){
        const x=leftX+k*colW;
        line([[x,topY],[x,topY+rowH*5]],c(k===0||k===3?.85:.38),k===0||k===3?2:1);
      }
      ctx.fillStyle=c(.2);
      ctx.fillRect(leftX,topY,colW*3,rowH);
      for(let r=1;r<5;r++){
        for(let k=0;k<3;k++){
          const x=leftX+k*colW+14,y=topY+r*rowH+22;
          line([[x,y],[x+32+((r+k)%2)*16,y]],r===2&&k===1?'#fff7d1':c(.72),3.5);
        }
      }
      for(let r=0;r<4;r++){
        const y1=topY+rowH+r*rowH+22,y2=152+r*62;
        ctx.strokeStyle=c(.52);ctx.lineWidth=1.5;ctx.beginPath();
        ctx.moveTo(leftX+colW*3+10,y1);
        ctx.bezierCurveTo(475,y1,485,y2,555,y2);
        ctx.stroke();
        dot(leftX+colW*3+10,y1,4,c(.9));
        dot(555,y2,4.5,'#f7ffd0');
      }
      ctx.lineJoin='round';ctx.lineCap='round';
      line([[585,122],[568,122],[568,236],[552,252],[568,268],[568,382],[585,382]],'#f7ffd0',5);
      line([[765,122],[782,122],[782,236],[798,252],[782,268],[782,382],[765,382]],'#f7ffd0',5);
      for(let r=0;r<4;r++){
        const y=152+r*62;
        line([[590,y-18],[760,y-18],[760,y+18],[590,y+18],[590,y-18]],c(.75),1.8,'#1b2116');
        line([[608,y],[648,y]],'#fff7d1',4);
        line([[664,y],[722+((r%2)*20),y]],c(.88),4);
      }
      light(675,252,135,c(.26));
    } else if(kind==='evidence' || kind==='spec'){
      // Axonometric planes on a drafting grid.
      const spec=kind==='spec';
      const project=(x,y,z=0)=>[480+(x-y)*.92,254+(x+y)*.465-z];
      const path=(z,list,...colors)=>line(list.map(([x,y])=>project(x,y,z)),...colors);
      const rect=(z,x,y,a,b,...colors)=>path(z,[[x,y],[x+a,y],[x+a,y+b],[x,y+b],[x,y]],...colors);
      for(let k=-4;k<=4;k++){
        path(-123,[[-470,k*80],[470,k*80]],c(.18),1);
        path(-123,[[k*80,-470],[k*80,470]],c(.18),1);
      }
      const a=spec?124:166,b=spec?124:121;
      for(const x of [-a,a])for(const y of [-b,b]){
        ctx.setLineDash([5,7]);
        line([project(x,y,-170),project(x,y,168)],c(.65),1.6);
        ctx.setLineDash([]);
      }
      const base=spec?'#271911':'#0b1c35';
      for(const z of [-88,0,88]){
        const shine=ctx.createLinearGradient(293,90,600,405);
        shine.addColorStop(0,c(.82));shine.addColorStop(.46,c(.18));shine.addColorStop(1,c(.42));
        for(let i=10;i>=0;i-=2)rect(z-i,-a,-b,a*2,b*2,c(.78),2.3,base);
        rect(z,-a,-b,a*2,b*2,c(1),3,shine);
        path(z,[[-a,b],[a,b],[a,-b]],'#fff7e9',2);
        if(spec) {
          for(let x=-96;x<=96;x+=24) {
            path(z,[[x,-a],[x,a]],c(.4),1);
            path(z,[[-a,x],[a,x]],c(.4),1);
          }
          for(const x of [-104,104])for(const y of [-104,104])dot(...project(x,y,z),4,'#ffdea2');
        }else{
          rect(z,-134,-86,45,48,c(1),2,c(.55));
          for(let i=0;i<7;i++){
            const left=i<2?-68:-134;
            path(z,[[left,-83+i*26],[i===6?0:128,-83+i*26]],i<2?'#bceaff':c(.92),i===0?7:4);
          }
        }
      }
      if(spec){
        ctx.lineJoin='round';ctx.lineCap='round';
        for(const s of [-1,1]){
          path(90,[[40*s,-60],[40*s,-44],[63*s,-39],[63*s,-13],[84*s,0],[63*s,13],[63*s,39],[40*s,44],[40*s,60]],'#ffedd3',9);
        }
        path(90,[[15,-57],[-15,57]],'#ffedd3',9);
        for (let d=0;d<4;d++){
          const side=d<2?1:-1,y=240+(d%2)*93;
          const x=480+side*225;
          line([[x,y],[x+side*65,y-36],[x+side*173,y-36]],c(.82),2);
          dot(x+side*174,y-36,6,'#ffbd81');
        }
      }else{
        const x=694,y=210;
        light(x,y,141,c(.55));
        dot(x,y,65,'#96edff');dot(x,y,62,'#133453');dot(x,y,54,'#15559b');
        ctx.lineJoin='round';ctx.lineCap='round';
        line([[x-24,y],[x-6,y+17],[x+27,y-18]],'#d9ffff',10);
      }
    } else if(kind==='atlas'){
      const nodes=range(5,i=>range([5,8,4,8,5][i],j=>[140+170*i,260+(j-([5,8,4,8,5][i]-1)/2)*47]));
      for(let i=0;i<4;i++){
        for(const [x,y] of nodes[i])for(const [u,v] of nodes[i+1]){
          if(random()>.5)continue;
          ctx.strokeStyle=c(.49);ctx.lineWidth=1.35;ctx.beginPath();ctx.moveTo(x,y);
          ctx.bezierCurveTo(x+105,y,u-105,v,u,v);ctx.stroke();
        }
      }
      for(const [x,y] of nodes.flat()){
        light(x,y,44,c(.63));dot(x,y,9,c(1));dot(x,y,6,'#eddfff');
      }
    }else{
      const count=kind==='workbench'?9:6;
      for(let j=0;j<count;j++){
        const path=[];
        for(let i=0;i<530;i++){
          const t=i*PI/265, r=kind==='workbench'?140+54*sin(3*t+j*.17):122+68*sin(2*t+j*.25);
          const x=480+cos(t+j*.12)*r*1.57;
          const y=255+sin(t+j*.12)*r;
          path.push([x,y]);
          const a=random()-.5;
          dot(x+a*44,y+(random()-.5)*44,random()*2.1,c(.64));
        }
        line(path,c(.6),1.3);
        const [x,y]=path[67*j%530];
        light(x,y,46,c(.84));dot(x,y,5,'white');
      }
    }
  }
  document.querySelectorAll('canvas[data-art]').forEach(draw);
})();
