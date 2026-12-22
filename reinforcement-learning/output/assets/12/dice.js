// 第 12 讲补充计算。用 Node.js 运行，数字参数依次为 DUDO 轮数与 Liar Die 每层轮数。
// 默认打印首手策略。附加 --all 时也打印所有后续信息集的平均策略。
'use strict';
const all = process.argv.includes('--all');
const vec = n => new Float64Array(n);
const fmt = a => Array.from(a, x=>x.toFixed(5)).join(' ');
function normalize(r,p,off,k) {
  let sum=0;
  for(let a=off;a<off+k;a++) sum+=Math.max(0,r[a]);
  for(let a=off;a<off+k;a++) p[a]=sum?Math.max(0,r[a])/sum:1/k;
}
// 以上一轮报数 x 为分界。接受后角色互换并重掷，因此从大到小解公共子问题。
// 每层的六个私有点数节点共享各报数对应的回应信息集。先传播到达权重，再逆序汇总。
// 固定子问题的边界后做 CFR+ 迭代，按轮次加权平均。回应表第一个动作是质疑。
function liar(N) {
  const v=vec(7);
  for(let x=5;x>=0;x--) {
    const m=6-x, nr=6*m, size=nr+2*m;
    const p=vec(size), r=vec(size), avg=vec(size), pay=vec(nr), cf=vec(m), reach=vec(m);
    const sign=(d,j)=>d+1>=x+1+j?1:-1;
    for(let t=1;t<=N;t++) {
      cf.fill(0);reach.fill(0);
      for(let d=0;d<6;d++) normalize(r,p,d*m,m);
      for(let j=0;j<m;j++) normalize(r,p,nr+2*j,j===m-1?1:2);
      for(let k=0;k<size;k++) avg[k]+=t*p[k];
      for(let d=0;d<6;d++) for(let j=0;j<m;j++) {
        const prob=p[d*m+j]/6;
        reach[j]+=prob;
        cf[j]-=prob*sign(d,j);
      }
      for(let j=0;j<m;j++) {
        const i=nr+2*j, follow=reach[j]*v[x+j+1];
        const mean=p[i]*cf[j]+p[i+1]*follow;
        r[i]=Math.max(0,r[i]+cf[j]-mean);
        if(j<m-1) r[i+1]=Math.max(0,r[i+1]+follow-mean);
      }
      for(let d=0;d<6;d++) {
        let u=0;
        for(let j=0;j<m;j++) {
          const k=d*m+j,i=nr+2*j;
          pay[k]=p[i]*sign(d,j)-p[i+1]*v[x+1+j];
          u+=p[k]*pay[k];
        }
        for(let k=d*m;k<(d+1)*m;k++) r[k]=Math.max(0,r[k]+pay[k]-u);
      }
    }
    for(let k=0;k<size;k++) avg[k]/=N*(N+1)/2;
    let lo=0,hi=0,mean=0;
    for(let j=0;j<m;j++) {
      let challenge=0,follow=0;
      for(let d=0;d<6;d++) {
        challenge+=avg[d*m+j]*sign(d,j)/6;
        follow-=avg[d*m+j]*v[x+j+1]/6;
      }
      lo+= j===m-1 ? challenge : Math.min(challenge,follow);
    }
    const c=[];
    for(let j=0;j<m;j++) c.push(avg[nr+2*j]);
    for(let d=0;d<6;d++) {
      const q=c.map((p,j)=>p*sign(d,j)-(1-p)*v[x+1+j]);
      hi+=Math.max(...q)/6;
      mean+=q.reduce((s,z,j)=>s+z*avg[d*m+j],0)/6;
      if(!x||all) console.log('Liar x',x,'roll',d+1,fmt(avg.slice(d*m,d*m+m)));
    }
    v[x]=mean;
    console.log('Liar after',x,'challenge',fmt(c),'value',mean,'local gap',hi-lo);
  }
}
// DUDO。一个公开历史是递增报数的位掩码 h。按报数强度排序，首个可报数编号为 b[h]。
// 每个信息集将合法报数从低到高存放，非空历史末尾另放质疑。收益以行动者为正方向。
function dudo(N) {
  const H=4096,K=13,L=6*H*K;
  const b=vec(H),size=vec(H),who=vec(H),r=vec(L),p=vec(L),avg=vec(L);
  const reach=[vec(H),vec(H)], v=vec(H),term=vec(36*13);
  for(let h=0;h<H;h++) {
    b[h]=32-Math.clz32(h);size[h]=12-b[h]+(h?1:0);
    who[h]=h?(1-who[h^(1<<(b[h]-1))]):0;
  }
  for(let x=0;x<6;x++) for(let y=0;y<6;y++) for(let j=0;j<12;j++) {
    const face=(j+1)%6, count=1+(j>=6);
    const actual=Number(!x||x===face)+Number(!y||y===face);
    term[(x*6+y)*13+j+1]=actual<count?1:-1;
  }
  let seed=20261222;
  const die=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return Math.floor(seed*6/4294967296);};
  reach[0][0]=reach[1][0]=1;
  for(let t=1;t<=N;t++) {
    const d=[die(),die()], z=(d[0]*6+d[1])*13;
    for(let h=0;h<H;h++) {
      const i=who[h],o=(d[i]*H+h)*K,m=size[h],a=reach[i][h],w=reach[1-i][h];
      normalize(r,p,o,m);
      for(let j=0;j<m;j++) {
        avg[o+j]+=a*p[o+j];
        if(j+b[h]<12) {
          const c=h+(1<<(b[h]+j));
          reach[i][c]=a*p[o+j];reach[1-i][c]=w;
        }
      }
    }
    for(let h=H-1;h>=0;h--) {
      const i=who[h],o=(d[i]*H+h)*K,m=size[h],w=reach[1-i][h];
      let u=0;
      for(let j=0;j<m;j++) {
        const q=j+b[h]===12?term[z+b[h]]:-v[h+(1<<(b[h]+j))];
        u+=p[o+j]*q;
      }
      v[h]=u;
      for(let j=0;j<m;j++) {
        const q=j+b[h]===12?term[z+b[h]]:-v[h+(1<<(b[h]+j))];
        r[o+j]+=w*(q-u);
      }
    }
  }
  for(let x=0;x<6;x++) for(let h=0;h<H;h++) {
    const o=(x*H+h)*K;
    normalize(avg,p,o,size[h]);
    if(!h||all) console.log('DUDO die',x+1,'mask',h,fmt(p.slice(o,o+size[h])));
  }
  // 每个私有点数独立做最佳应对。必须先对未观察到的对方点数加权，再选择本方动作。
  function evaluate(i,br) {
    const w=vec(H*6),u=vec(H);
    w.fill(1/6,0,6);
    for(let h=0;h<H;h++) for(let j=0;j<12-b[h];j++) {
      const c=h+(1<<(b[h]+j));
      for(let y=0;y<6;y++) w[c*6+y]=w[h*6+y]*(i===who[h]?1:p[(y*H+h)*K+j]);
    }
    let total=0;
    for(let x=0;x<6;x++) {
      for(let h=H-1;h>=0;h--) {
        const mine=i===who[h];
        let value=mine&&br?-Infinity:0;
        for(let j=0;j<size[h];j++) {
          let q=0;
          if(j+b[h]<12) q=u[h+(1<<(j+b[h]))];
          else for(let y=0;y<6;y++) q+=w[h*6+y]*term[(x*6+y)*13+b[h]]*(mine?1:-p[(y*H+h)*K+j]);
          if(mine&&br) value=Math.max(value,q);
          else value+=q*(mine?p[(x*H+h)*K+j]:1);
        }
        u[h]=value;
      }
      total+=u[0]/6;
    }
    return total;
  }
  const lo=-evaluate(1,true),hi=evaluate(0,true),actual=evaluate(0,false);
  if(Math.abs(actual+evaluate(1,false))>1e-8||actual<lo-1e-8||actual>hi+1e-8) throw Error('value check');
  console.log('DUDO lower, profile, upper, gap',lo,actual,hi,hi-lo);
}
liar(Number(process.argv[3])||100000);
dudo(Number(process.argv[2])||250000);
