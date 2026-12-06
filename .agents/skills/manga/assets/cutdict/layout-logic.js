// Pure layout logic shared by the page and the checks.
const PW=276,PH=400,PG=[8,6.2,4.9]; // Gutters between columns, within columns, and within stacked rows.
const RAT=[[1/2,1/2],[1/3,2/3],[2/3,1/3],[1/4,3/4],[3/4,1/4],[1/3,1/3,1/3],[1/2,1/4,1/4],[1/4,1/4,1/2],[1/4,1/2,1/4],[1/4,1/4,1/4,1/4]];
const TYPES = [
  {id: 'gi', name: 'Opening emphasis'},
  {id: 'seung', name: 'Early emphasis'},
  {id: 'jeon', name: 'Late emphasis'},
  {id: 'gyeol', name: 'Ending emphasis'},
  {id: 'ends', name: 'Emphasis at both ends'},
  {id: 'up', name: 'Rising emphasis'},
  {id: 'down', name: 'Falling emphasis'},
  {id: 'alt', name: 'Alternating emphasis'},
  {id: 'flat', name: 'Even emphasis'},
  {id: 'multi', name: 'Multiple peaks'}
];
const TYPE_IX=Object.fromEntries(TYPES.map((t,i)=>[t.id,i]));
function parseTree(s){let i=0;function nd(){const ch=s[i++];if(ch==='L')return{leaf:true};const d=ch,ri=+s[i++];i++;const kids=[];while(s[i]!==')')kids.push(nd());i++;return{d,ri,kids};}return nd();}
function build(tree){
  const root=parseTree(tree),rects=[],lv1=[],lv2=[];let cols=0,maxd=0;
  (function place(n,x,y,w,h,dep){
    if(n.leaf){rects.push({x,y,w,h,dep});if(dep>maxd)maxd=dep;return;}
    if(n.d==='c')cols++;
    const r=RAT[n.ri],k=r.length,L=n.d==='r'?h:w,gp=PG[Math.min(dep,2)],av=L-gp*(k-1);let o=0;
    n.kids.forEach((c,j)=>{const s=av*r[j],st=rects.length;
      if(n.d==='r')place(c,x,y+o,w,s,dep+1);else place(c,x+o,y,s,h,dep+1);
      const g=[st,rects.length-1];
      if(dep===0)lv1.push(g);else if(dep===1)lv2.push(g);
      o+=s+gp;});
  })(root,0,0,PW,PH,0);
  const n=rects.length,tot=rects.reduce((a,r)=>a+r.w*r.h,0),sh=rects.map(r=>r.w*r.h/tot);
  const units=rects.map(r=>12*r.w*r.h/(PW*PH)),cls=units.map(u=>u<1.6?0:u<3.4?1:2);
  let sc=0;rects.forEach(r=>{const a=r.w/r.h;sc+=3*(Math.max(0,Math.log(.55/a))+Math.max(0,Math.log(a/2.4)));if(r.w<72||r.h<56)sc+=.25;});
  sc+=.15*cols;[0,1,2].forEach(q=>{const ar=rects.filter((r,i)=>cls[i]===q).map(r=>r.w*r.h);if(ar.length)sc+=.6*Math.log(Math.max(...ar)/Math.min(...ar));}); // Prefer similar areas for cells of the same grade.
  const f=classify(sh);
  return{tree,n,rects,sh,cls,sig:cls.join(''),score:sc,lv1,lv2:lv2.filter(g=>g[1]>g[0]),rootDir:root.d,type:f.type,marks:f.marks,mid:!!f.mid,q:quarters(sh)};
}
function quarters(a){const n=a.length,q=[0,0,0,0];for(let i=0;i<n;i++){const s=i/n,e=(i+1)/n;for(let k=0;k<4;k++){const ov=Math.min(e,(k+1)/4)-Math.max(s,k/4);if(ov>0)q[k]+=a[i]*ov*n;}}return q;}
function spearman(a){const n=a.length,idx=a.map((v,i)=>i).sort((i,j)=>a[i]-a[j]),rk=new Array(n);
  for(let i=0;i<n;){let j=i;while(j+1<n&&Math.abs(a[idx[j+1]]-a[idx[i]])<1e-9)j++;const r=(i+j)/2;for(let k=i;k<=j;k++)rk[idx[k]]=r;i=j+1;}
  const mx=(n-1)/2,my=rk.reduce((s,v)=>s+v,0)/n;let num=0,dx=0,dy=0;for(let i=0;i<n;i++){num+=(i-mx)*(rk[i]-my);dx+=(i-mx)**2;dy+=(rk[i]-my)**2;}return dy?num/Math.sqrt(dx*dy):0;}
function classify(a){
  const n=a.length,mx=Math.max(...a),mn=Math.min(...a),p=a.indexOf(mx),srt=[...a].sort((x,y)=>y-x),dom=srt[0]/srt[1];
  const med=n%2?srt[(n-1)/2]:(srt[n/2-1]+srt[n/2])/2;
  if(mx/mn<1.7)return{type:'flat',marks:[]};
  const inner=Math.max(...a.slice(1,-1)),f=a[0],l=a[n-1];
  if(f>=1.5*med&&l>=1.5*med&&Math.min(f,l)>inner*1.15&&Math.max(f,l)/Math.min(f,l)<=1.6)return{type:'ends',marks:[0,n-1]};
  if(dom>=1.25){const t=p===0?'gi':p===n-1?'gyeol':p/(n-1)<.5?'seung':'jeon';return{type:t,marks:[p],mid:n%2===1&&p===(n-1)/2};}
  const rho=spearman(a);
  if(rho>=.55)return{type:'up',marks:[n-1]};
  if(rho<=-.55)return{type:'down',marks:[0]};
  let prev=0,cmp=0,chg=0;for(let i=1;i<n;i++){const d=a[i]-a[i-1],s=Math.abs(d)<.08*mx?0:Math.sign(d);if(s){if(prev){cmp++;if(s!==prev)chg++;}prev=s;}}
  if(cmp>=n-3&&chg/cmp>=.75)return{type:'alt',marks:[]};
  const marks=[];a.forEach((v,i)=>{if(v>=.8*mx)marks.push(i);});
  return{type:'multi',marks};
}
// Enumerate every two- to four-cell split using the same ratios.
const IN_MINW=42,IN_MINH=30,AMIN=.45,AMAX=3.0,gapAt=l=>Math.max(2.4,PG[2]*Math.pow(.78,l));
function cellsOf(tree,w,h,gap){const out=[];(function pl(n,x,y,w,h){if(n.leaf){out.push([x,y,w,h]);return;}
  const r=RAT[n.ri],k=r.length,L=n.d==='r'?h:w,av=L-gap*(k-1);let o=0;
  n.kids.forEach((c,j)=>{const s=av*r[j];if(n.d==='r')pl(c,x,y+o,w,s);else pl(c,x+o,y,s,h);o+=s+gap;});})(parseTree(tree),0,0,w,h);return out;}
function innerOptions(W,H,gap){
  function gen(w,h,last,B){const res=[];
    if(w>=IN_MINW&&h>=IN_MINH&&w/h>=AMIN&&w/h<=AMAX)res.push({t:'L',rc:[[0,0,w,h]]});
    if(B<2)return res;
    for(const d of ['r','c']){if(d===last)continue;const L=d==='r'?h:w;
      RAT.forEach((r,ri)=>{const k=r.length;if(k>B)return;const av=L-gap*(k-1),sz=r.map(t=>av*t);
        if(sz.some(s=>s<(d==='r'?IN_MINH:IN_MINW)))return;
        let acc=[{t:'',rc:[],st:false}],o=0;
        for(let j=0;j<k&&acc.length;j++){const s=sz[j],cw=d==='r'?w:s,ch=d==='r'?s:h,rem=k-1-j,nxt=[];
          for(const a of acc){const room=B-a.rc.length-rem;if(room<1)continue;
            for(const b of gen(cw,ch,d,room)){const stk=d==='c'&&b.t!=='L';if(stk&&(a.st||j<k-1))continue; // Only the last cell may have stacked rows.
              nxt.push({t:a.t+b.t,st:a.st||stk,rc:a.rc.concat(b.rc.map(q=>d==='r'?[q[0],q[1]+o,q[2],q[3]]:[q[0]+o,q[1],q[2],q[3]]))});}}
          acc=nxt;o+=s+gap;}
        acc.forEach(a=>res.push({t:d+ri+'('+a.t+')',rc:a.rc}));});}
    return res;}
  return gen(W,H,null,4).filter(o=>o.rc.length>1);
}
function shapePen(rc,tree){let c=0;rc.forEach(q=>{const a=q[2]/q[3];c+=3*(Math.max(0,Math.log(.55/a))+Math.max(0,Math.log(a/2.4)));if(q[2]<56||q[3]<44)c+=.25;});
  return c+.15*(tree.split('c').length-1);}
// Penalize a new edge that aligns with a neighboring edge.
function nbPen(n,rc,others){let pen=0;const X0=n.x,X1=n.x+n.w,Y0=n.y,Y1=n.y+n.h,ys=new Set(),xs=new Set();
  rc.forEach(q=>{const x=n.x+q[0],y=n.y+q[1],xe=x+q[2],ye=y+q[3];
    if((Math.abs(x-X0)<.5||Math.abs(xe-X1)<.5)&&ye<Y1-1)ys.add(Math.round(ye));
    if((Math.abs(y-Y0)<.5||Math.abs(ye-Y1)<.5)&&xe<X1-1)xs.add(Math.round(xe));});
  const sd=others.filter(b=>((b.x+b.w<=X0+.5&&X0-(b.x+b.w)<9)||(b.x>=X1-.5&&b.x-X1<9))&&b.y<Y1-1&&b.y+b.h>Y0+1).flatMap(b=>[b.y,b.y+b.h]).filter(v=>v>Y0+1&&v<Y1-1);
  ys.forEach(y=>{if(sd.some(e=>Math.abs(e-y)<12))pen+=.8;});
  const tb=others.filter(b=>((b.y+b.h<=Y0+.5&&Y0-(b.y+b.h)<9)||(b.y>=Y1-.5&&b.y-Y1<9))&&b.x<X1-1&&b.x+b.w>X0+1).flatMap(b=>[b.x,b.x+b.w]).filter(v=>v>X0+1&&v<X1-1);
  xs.forEach(x=>{if(tb.some(e=>Math.abs(e-x)<18))pen+=.8;});
  return pen;}
// Each expanded cell has a depth and a parent.
function view(s,ex){
  const mk=(x,y,w,h,lvl,id,par)=>{const n={x,y,w,h,lvl,id,par,kids:null},o=ex.get(id);
    if(o){n.opt=o;n.kids=cellsOf(o,w,h,gapAt(lvl+1)).map((q,j)=>mk(x+q[0],y+q[1],q[2],q[3],lvl+1,id+'-'+(j+1),n));}return n;};
  const cuts=s.rects.map((r,i)=>mk(r.x,r.y,r.w,r.h,0,String(i+1),null)),leaves=[],pars=[],cr=[];
  const walk=n=>{if(!n.kids){n.i=leaves.length;leaves.push(n);return;}const st=leaves.length;n.kids.forEach(walk);pars.push({n,g:[st,leaves.length-1]});};
  cuts.forEach(c=>{const st=leaves.length;walk(c);cr.push([st,leaves.length-1]);});
  const tot=leaves.reduce((a,r)=>a+r.w*r.h,0),sh=leaves.map(r=>r.w*r.h/tot),cls=leaves.map(r=>{const u=12*r.w*r.h/(PW*PH);return u<1.6?0:u<3.4?1:2;});
  const f=classify(sh),grp=g=>[cr[g[0]][0],cr[g[1]][1]];
  return{s,cuts,leaves,pars,sh,cls,type:f.type,marks:f.marks,mid:!!f.mid,q:quarters(sh),lv1:s.lv1.map(grp),lv2:s.lv2.map(grp)};
}
function codeOf(s,ex){const sub=(tree,id)=>{let k=0;return tree.replace(/L/g,()=>{const cid=id+'-'+(++k),o=ex.get(cid);return o?'L<'+sub(o,cid)+'>':'L';});};
  let k=0;return s.tree.replace(/L/g,()=>{const id=String(++k),o=ex.get(id);return o?'L<'+sub(o,id)+'>':'L';});}
function dist(sig,target){let d=0;for(let i=0;i<target.length;i++)d+=Math.abs(+sig[i]-target[i]);return d;}
if(typeof module!=='undefined')module.exports={build,TYPES,TYPE_IX,dist,PW,PH,PG,classify,innerOptions,view,codeOf,shapePen,nbPen,gapAt,cellsOf};
