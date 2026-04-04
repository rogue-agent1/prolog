#!/usr/bin/env python3
"""prolog - Minimal Prolog interpreter (facts, rules, unification, backtracking queries)."""

import sys, re, copy

class Var:
    def __init__(self, name): self.name = name
    def __repr__(self): return self.name
    def __eq__(self, o): return isinstance(o, Var) and self.name == o.name
    def __hash__(self): return hash(self.name)

class Term:
    def __init__(self, functor, args=None):
        self.functor = functor; self.args = args or []
    def __repr__(self):
        if not self.args: return self.functor
        return f"{self.functor}({', '.join(str(a) for a in self.args)})"
    def __eq__(self, o): return isinstance(o, Term) and self.functor == o.functor and self.args == o.args
    def __hash__(self): return hash((self.functor, tuple(self.args)))

def tokenize(s):
    tokens = re.findall(r'[A-Z_]\w*|[a-z]\w*|\d+|[(),.:\-]|:-', s)
    return tokens

def parse_term(tokens, pos=0):
    if pos >= len(tokens): return None, pos
    tok = tokens[pos]
    if tok[0].isupper() or tok == '_':
        return Var(tok), pos + 1
    if tok[0].isdigit():
        return Term(tok), pos + 1
    if tok[0].islower():
        name = tok; pos += 1
        if pos < len(tokens) and tokens[pos] == '(':
            pos += 1  # skip (
            args = []
            while pos < len(tokens) and tokens[pos] != ')':
                arg, pos = parse_term(tokens, pos)
                args.append(arg)
                if pos < len(tokens) and tokens[pos] == ',': pos += 1
            pos += 1  # skip )
            return Term(name, args), pos
        return Term(name), pos
    return None, pos

def parse_clause(text):
    text = text.strip().rstrip('.')
    if ':-' in text:
        head_s, body_s = text.split(':-', 1)
        head_tokens = tokenize(head_s.strip())
        head, _ = parse_term(head_tokens)
        body = []
        for part in split_body(body_s.strip()):
            tokens = tokenize(part.strip())
            term, _ = parse_term(tokens)
            if term: body.append(term)
        return head, body
    else:
        tokens = tokenize(text)
        head, _ = parse_term(tokens)
        return head, []

def split_body(s):
    parts = []; depth = 0; current = ''
    for c in s:
        if c == '(': depth += 1
        elif c == ')': depth -= 1
        if c == ',' and depth == 0:
            parts.append(current); current = ''
        else:
            current += c
    if current.strip(): parts.append(current)
    return parts

class Substitution(dict):
    def walk(self, term):
        if isinstance(term, Var):
            if term in self:
                return self.walk(self[term])
            return term
        if isinstance(term, Term):
            return Term(term.functor, [self.walk(a) for a in term.args])
        return term

    def unify(self, t1, t2):
        t1, t2 = self.walk(t1), self.walk(t2)
        if t1 == t2: return True
        if isinstance(t1, Var):
            self[t1] = t2; return True
        if isinstance(t2, Var):
            self[t2] = t1; return True
        if isinstance(t1, Term) and isinstance(t2, Term):
            if t1.functor != t2.functor or len(t1.args) != len(t2.args):
                return False
            for a1, a2 in zip(t1.args, t2.args):
                if not self.unify(a1, a2): return False
            return True
        return False

class Database:
    def __init__(self):
        self.clauses = []  # (head, body)
        self._var_counter = 0

    def add(self, text):
        head, body = parse_clause(text)
        self.clauses.append((head, body))

    def _rename(self, head, body):
        """Rename variables to avoid conflicts."""
        self._var_counter += 1
        suffix = f"_{self._var_counter}"
        mapping = {}
        def rename(term):
            if isinstance(term, Var):
                if term.name not in mapping:
                    mapping[term.name] = Var(term.name + suffix)
                return mapping[term.name]
            if isinstance(term, Term):
                return Term(term.functor, [rename(a) for a in term.args])
            return term
        return rename(head), [rename(b) for b in body]

    def query(self, goals, sub=None, limit=100):
        if sub is None: sub = Substitution()
        if not goals:
            yield Substitution(sub)
            return
        goal = goals[0]
        rest = goals[1:]
        # built-in: \= (not equal)
        if isinstance(goal, Term) and goal.functor == '\\=' and len(goal.args) == 2:
            t1, t2 = sub.walk(goal.args[0]), sub.walk(goal.args[1])
            if t1 != t2:
                yield from self.query(rest, sub, limit)
            return
        for head, body in self.clauses:
            head2, body2 = self._rename(head, body)
            new_sub = Substitution(sub)
            if new_sub.unify(goal, head2):
                yield from self.query(body2 + rest, new_sub, limit)

    def query_text(self, text, limit=10):
        goals = []
        for part in split_body(text.strip().rstrip('.')):
            tokens = tokenize(part.strip())
            term, _ = parse_term(tokens)
            if term: goals.append(term)
        results = []
        original_vars = set()
        for g in goals:
            self._collect_vars(g, original_vars)
        for sub in self.query(goals, limit=limit):
            bindings = {}
            for v in original_vars:
                val = sub.walk(v)
                if val != v:
                    bindings[v.name] = str(val)
            results.append(bindings)
            if len(results) >= limit: break
        return results

    def _collect_vars(self, term, vs):
        if isinstance(term, Var): vs.add(term)
        elif isinstance(term, Term):
            for a in term.args: self._collect_vars(a, vs)

def cmd_demo(args):
    db = Database()
    facts = [
        "parent(tom, bob)", "parent(tom, liz)", "parent(bob, ann)",
        "parent(bob, pat)", "parent(pat, jim)",
        "male(tom)", "male(bob)", "male(jim)",
        "female(liz)", "female(ann)", "female(pat)",
        "father(X, Y) :- parent(X, Y), male(X)",
        "mother(X, Y) :- parent(X, Y), female(X)",
        "grandparent(X, Z) :- parent(X, Y), parent(Y, Z)",
        "ancestor(X, Y) :- parent(X, Y)",
        "ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y)",
    ]
    for f in facts: db.add(f)
    queries = [
        ("parent(tom, X)", "Tom's children"),
        ("father(X, Y)", "All fathers"),
        ("grandparent(tom, X)", "Tom's grandchildren"),
        ("ancestor(tom, X)", "Tom's descendants"),
    ]
    for q, desc in queries:
        results = db.query_text(q)
        print(f"? {q}  — {desc}")
        for r in results:
            print(f"  {', '.join(f'{k}={v}' for k,v in sorted(r.items()))}")
        print()

def cmd_query(args):
    db = Database()
    # load facts from file
    with open(args[0]) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('%'):
                db.add(line)
    q = ' '.join(args[1:])
    results = db.query_text(q)
    if results:
        for r in results:
            if r:
                print(f"  {', '.join(f'{k}={v}' for k,v in sorted(r.items()))}")
            else:
                print("  true")
    else:
        print("  false")

def cmd_repl(args):
    db = Database()
    if args:
        with open(args[0]) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('%'):
                    db.add(line)
    print("Prolog REPL (type 'quit' to exit, end facts with '.', queries with '?')")
    for line in sys.stdin:
        line = line.strip()
        if line in ('quit', 'exit'): break
        if not line: continue
        if line.endswith('?'):
            results = db.query_text(line.rstrip('?'))
            for r in results:
                if r: print(f"  {', '.join(f'{k}={v}' for k,v in sorted(r.items()))}")
                else: print("  true")
            if not results: print("  false")
        else:
            db.add(line.rstrip('.'))
            print("  ok")

CMDS = {
    'demo': (cmd_demo, '— family tree demo'),
    'query': (cmd_query, 'FILE QUERY — query facts file'),
    'repl': (cmd_repl, '[FILE] — interactive REPL'),
}

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print("Usage: prolog <command> [args...]")
        for n, (_, d) in sorted(CMDS.items()):
            print(f"  {n:8s} {d}")
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd not in CMDS: print(f"Unknown: {cmd}", file=sys.stderr); sys.exit(1)
    CMDS[cmd][0](sys.argv[2:])

if __name__ == '__main__':
    main()
