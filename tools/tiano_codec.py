import struct

class Bits:
    def __init__(self, data): self.data=data; self.pos=0
    def get(self,n):
        if self.pos+n>len(self.data)*8: raise ValueError('truncated')
        v=0
        for _ in range(n):
            v=(v<<1)|((self.data[self.pos//8]>>(7-self.pos%8))&1); self.pos+=1
        return v

def decoder(lens):
    table={}; code=0
    for n in range(1,17):
        code <<= 1
        for i,k in enumerate(lens):
            if k==n: table[n,code]=i; code+=1
    assert code==65536, (code,lens)
    def read(b):
        c=0
        for n in range(1,17):
            c=c*2+b.get(1)
            if (n,c) in table: return table[n,c]
        raise ValueError('bad code')
    return read

def decompress(data,pbit=5,trace=None):
    size,original=struct.unpack_from('<II',data); b=Bits(data[8:8+size]); out=bytearray()
    def pt(nn,nbit,special):
        n=b.get(nbit)
        if not n:
            c=b.get(nbit); return lambda b:c
        assert n<=nn
        lens=[]
        while len(lens)<n:
            c=b.get(3)
            if c==7:
                while b.get(1): c+=1
            lens.append(c)
            if len(lens)==special: lens.extend([0]*b.get(2))
        return decoder(lens+[0]*(nn-len(lens)))
    def clens(t):
        n=b.get(9)
        if not n:
            c=b.get(9); return lambda b:c
        lens=[]
        while len(lens)<n:
            c=t(b)
            if c<=2: lens.extend([0]*(1 if c==0 else b.get(4)+3 if c==1 else b.get(9)+20))
            else: lens.append(c-2)
        assert len(lens)==n
        return decoder(lens+[0]*(510-n))
    while len(out)<original:
        count=b.get(16); assert count
        if trace is not None: trace.append([])
        c=clens(pt(19,5,3)); p=pt(31 if pbit==5 else 15,pbit,-1)
        for _ in range(count):
            v=c(b)
            if v<256:
                if trace is not None: trace[-1].append((len(out),v,0))
                out.append(v)
            else:
                n=v-253; q=p(b); dist=(0 if not q else (1<<(q-1))+b.get(q-1))+1
                assert dist<=len(out)
                if trace is not None: trace[-1].append((len(out),v,dist-1))
                for i in range(n): out.append(out[-dist])
            assert len(out)<=original
        if len(out)==original: break
    return bytes(out)

class Writer:
    def __init__(self): self.v=0; self.n=0; self.out=bytearray()
    def put(self,v,n):
        assert 0<=v<1<<n
        self.v=(self.v<<n)|v; self.n+=n
        while self.n>=8:
            self.n-=8; self.out.append(self.v>>self.n); self.v&=(1<<self.n)-1
    def finish(self):
        if self.n: self.put(0,8-self.n)
        return bytes(self.out)

def literal_compress(data):
    w=Writer()
    for i in range(0,len(data),65535):
        block=data[i:i+65535]; w.put(len(block),16)
        w.put(0,5); w.put(10,5) # PT symbol 10 gives eight-bit C lengths
        w.put(256,9) # 256 literal symbols, all eight bits
        w.put(0,5); w.put(0,5) # P constant 0, unused
        for v in block: w.put(v,8)
    raw=w.finish()+b'\0'
    return struct.pack('<II',len(raw),len(data))+raw

def tiano_compress(data, search=256, hints=None, cuts=None, exact=None, provided=None):
    """Greedy LZ + canonical Huffman encoder for PI standard compression."""
    from collections import defaultdict, Counter
    import heapq
    positions=defaultdict(list)
    tokens=[]; i=0
    def remember(p):
        if p+2<len(data): positions[data[p:p+3]].append(p)
    def match(p):
        if p+2>=len(data): return 0,0
        best=2; dist=0; maxlen=min(256,len(data)-p)
        for q in reversed(positions[data[p:p+3]][-search:]):
            if p-q>65536: break
            if data[q+best:q+best+1]!=data[p+best:p+best+1]: continue
            k=3
            while k<maxlen and data[q+k]==data[p+k]: k+=1
            if k>best: best=k;dist=p-q
            if k==maxlen: break
        return (best,dist) if dist else (0,0)
    while provided is None and i<len(data):
        n,d=match(i);remember(i)
        if exact and i in exact:
            c,p=exact[i]; h=c-253; dist=p+1
            if c<256:
                tokens.append((data[i],0));i+=1;continue
            if dist<=i and i+h<=len(data) and data[i:i+h]==data[i-dist:i-dist+h]:
                tokens.append((c,p))
                for q in range(i+1,i+h):remember(q)
                i+=h;continue
        if hints and i in hints:
            h,dist=hints[i]
            if h>=3 and dist<=i and data[i:i+h]==data[i-dist:i-dist+h] and h+2>=n:
                n,d=h,dist
        if n>=3 and i+1<len(data):
            n2,_=match(i+1)
            if n2>n+1: n=0
        if exact and n>=3:
            for q in range(i+1,i+n):
                if q in exact:
                    n=q-i;break
        if n>=3:
            tokens.append((n+253,d-1))
            for p in range(i+1,i+n): remember(p)
            i+=n
        else: tokens.append((data[i],0));i+=1
    def lengths(freq,N):
        lens=[0]*N
        heap=[(v,k,k) for k,v in freq.items() if v]; heapq.heapify(heap)
        if not heap:return lens,0
        if len(heap)==1:return lens,heap[0][2]
        serial=N
        while len(heap)>1:
            a,_,x=heapq.heappop(heap);b,_,y=heapq.heappop(heap)
            heapq.heappush(heap,(a+b,serial,(x,y)));serial+=1
        def visit(t,n):
            if isinstance(t,int):lens[t]=n
            else: visit(t[0],n+1);visit(t[1],n+1)
        visit(heap[0][2],0)
        assert max(lens)<=16
        return lens,None
    def codes(lens):
        result={};c=0
        for n in range(1,17):
            c<<=1
            for i,v in enumerate(lens):
                if v==n:result[i]=(c,n);c+=1
        return result
    w=Writer()
    def putcode(codes,constant,sym):
        if constant is None:w.put(*codes[sym])
        else:assert sym==constant
    def ptwrite(lens,constant,nbit,special):
        if constant is not None:w.put(0,nbit);w.put(constant,nbit);return
        n=max(i for i,v in enumerate(lens) if v)+1
        w.put(n,nbit)
        for i,v in enumerate(lens[:n]):
            w.put(min(v,7),3)
            if v>=7:w.put((1<<(v-7))-1,v-7);w.put(0,1)
            if i+1==special:w.put(0,2)
    if provided is not None:tokens=provided
    starts=[0];pos=0
    for i,(c,p) in enumerate(tokens):
        if i>starts[-1] and (i-starts[-1]>=65535 or (cuts and pos>=cuts[0])):
            starts.append(i)
            if cuts and pos>=cuts[0]:cuts.pop(0)
        pos+=1 if c<256 else c-253
    starts.append(len(tokens))
    for start,end in zip(starts,starts[1:]):
        t=tokens[start:end]; w.put(len(t),16)
        cl,cc=lengths(Counter(c for c,p in t),510)
        pl,pc=lengths(Counter(p.bit_length() for c,p in t if c>=256),31)
        if cc is None:
            n=max(i for i,v in enumerate(cl) if v)+1; seq=[];i=0
            while i<n:
                if cl[i]:seq.append((cl[i]+2,0,0));i+=1;continue
                j=i
                while j<n and not cl[j]:j+=1
                k=j-i;i=j
                while k>=20:
                    z=min(k,531);seq.append((2,z-20,9));k-=z
                if k==19:seq.append((0,0,0));k-=1
                if k>=3:seq.append((1,k-3,4));k=0
                seq.extend([(0,0,0)]*k)
            tl,tc=lengths(Counter(x[0] for x in seq),19);te=codes(tl)
            ptwrite(tl,tc,5,3);w.put(n,9)
            for sym,val,bits in seq: putcode(te,tc,sym);w.put(val,bits)
        else:
            ptwrite([0]*19,0,5,3);w.put(0,9);w.put(cc,9)
        ptwrite(pl,pc,5,-1)
        ce,pe=codes(cl),codes(pl)
        for c,p in t:
            putcode(ce,cc,c)
            if c>=256:
                q=p.bit_length();putcode(pe,pc,q)
                if q:w.put(p-(1<<(q-1)),q-1)
    raw=w.finish()+b'\0'
    return struct.pack('<II',len(raw),len(data))+raw

def optimized_tokens(data, trace, cuts, search=96):
    import math
    from collections import Counter,defaultdict
    # Candidate matches by position and distance-bit class; same class has same cost.
    candidates=[]; positions=defaultdict(list)
    for i in range(len(data)):
        best={}; key=data[i:i+3]; limit=min(256,len(data)-i)
        if limit>=3:
            for j in reversed(positions[key][-search:]):
                d=i-j-1
                if d>=65536:break
                q=d.bit_length(); prev=best.get(q,(2,0))[0]
                if prev>=limit or data[j+prev:j+prev+1]!=data[i+prev:i+prev+1]:continue
                n=3
                while n<limit and data[j+n]==data[i+n]:n+=1
                if n>prev:best[q]=(n,d)
                if n==limit and q<=3:break
            positions[key].append(i)
        candidates.append(best)
    result=[]
    for bi,(lo,hi) in enumerate(zip([0]+cuts,cuts+[len(data)])):
        tr=trace[min(bi,len(trace)-1)]
        cf=Counter(c for _,c,p in tr);pf=Counter(p.bit_length() for _,c,p in tr if c>=256)
        def cost(freq,sym):return max(1,math.log2((sum(freq.values())+len(freq))/max(0.25,freq.get(sym,0))))
        for it in range(3):
            cc=[cost(cf,c) for c in range(510)];pc=[cost(pf,q)+max(0,q-1) for q in range(17)]
            dp=[0.0]*(hi-lo+1);choices=[None]*(hi-lo)
            for i in range(hi-1,lo-1,-1):
                k=i-lo;val=cc[data[i]]+dp[k+1];choice=(data[i],0,1)
                for q,(n,d) in candidates[i].items():
                    n=min(n,hi-i)
                    for l in range(3,n+1):
                        v=cc[l+253]+pc[q]+dp[k+l]
                        if v<val:val=v;choice=(l+253,d,l)
                dp[k]=val;choices[k]=choice
            toks=[];i=lo
            while i<hi:
                c,p,n=choices[i-lo];toks.append((c,p));i+=n
            cf=Counter(c for c,p in toks);pf=Counter(p.bit_length() for c,p in toks if c>=256)
        result.extend(toks)
    return result
