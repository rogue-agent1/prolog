#!/usr/bin/env python3
"""Tiny Prolog unification engine."""
import sys, re
def parse(s):
    s=s.strip().rstrip('.')
    m=re.match(r'(\w+)\((.+)\)',s)
    if m: return (m.group(1),*[x.strip() for x in m.group(2).split(',')])
    return s
def is_var(x): return isinstance(x,str) and x[0].isupper()
def unify(x,y,s):
    if s is None: return None
    if x==y: return s
    if is_var(x): return unify_var(x,y,s)
    if is_var(y): return unify_var(y,x,s)
    if isinstance(x,tuple) and isinstance(y,tuple):
        if len(x)!=len(y) or x[0]!=y[0]: return None
        for a,b in zip(x[1:],y[1:]): s=unify(a,b,s)
        return s
    return None
def unify_var(v,x,s):
    if v in s: return unify(s[v],x,s)
    if x in s: return unify(v,s[x],s)
    return {**s,v:x}
def resolve(x,s):
    if is_var(x): return resolve(s[x],s) if x in s else x
    if isinstance(x,tuple): return tuple(resolve(a,s) for a in x)
    return x
facts=[parse(l) for l in """parent(tom,bob). parent(tom,liz). parent(bob,ann). parent(bob,pat).""".split('\n') if l.strip()]
query=parse(sys.argv[1]) if len(sys.argv)>1 else parse("parent(tom,X)")
print(f"Query: {query}")
for f in facts:
    s=unify(query,f,{})
    if s is not None:
        resolved={k:resolve(v,s) for k,v in s.items() if is_var(k)}
        print(f"  {resolved}")
