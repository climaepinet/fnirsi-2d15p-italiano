#!/usr/bin/env python3
"""Aggiunge o aggiorna una versione in index.html, confrontando i due firmware.

Uso:  python genera_pagina.py ORIGINALE.bin ITALIANO.bin --provato

--provato conferma che il firmware italiano e' stato installato e provato sullo strumento.
Nella pagina finiscono solo i byte modificati, non il firmware.
"""
import hashlib, json, pathlib, re, sys

from patch_italiano import profili

arg = [a for a in sys.argv[1:] if a != '--provato']
if len(arg) != 2: sys.exit(__doc__)
if '--provato' not in sys.argv: sys.exit('Prima prova il firmware sullo strumento, poi rilancia con --provato.')
src = pathlib.Path(arg[0])
a, b = src.read_bytes(), pathlib.Path(arg[1]).read_bytes()
if len(a) != len(b): sys.exit('ERRORE: i due file hanno dimensioni diverse.')
if a == b: sys.exit('ERRORE: i due file sono identici.')
prima = hashlib.sha256(a).hexdigest()
prof = profili().get(prima)
if not prof: sys.exit('ERRORE: il primo file non e\' un originale supportato.')

runs = []
for i, (x, y) in enumerate(zip(a, b)):
    if x == y: continue
    if runs and runs[-1][0] + len(runs[-1][1]) == i: runs[-1][1].append(y)
    else: runs.append((i, bytearray([y])))

nuova = {'versione': prof['versione'], 'nome': src.name, 'dimensione': len(a), 'prima': prima,
         'dopo': hashlib.sha256(b).hexdigest(), 'modifiche': [[i, r.hex()] for i, r in runs]}
page = pathlib.Path(__file__).with_name('index.html')
html = page.read_text(encoding='utf-8')
m = re.search(r'/\*DATI\*/const VERSIONI = (\[.*?\]);/\*FINE\*/', html, re.S)
if not m: sys.exit('ERRORE: segnaposto non trovato in index.html.')
dati = [v for v in json.loads(m[1]) if v['prima'] != prima] + [nuova]
dati.sort(key=lambda v: [int(n) for n in re.findall(r'\d+', v['versione'])], reverse=True)
html = html[:m.start(1)] + json.dumps(dati, separators=(',', ':')).replace('<', '\\u003c') + html[m.end(1):]
page.write_text(html, encoding='utf-8', newline='\n')
print('OK: %s, %d byte in %d zone. Versioni nella pagina: %s' % (
    nuova['versione'], sum(len(r) for _, r in runs), len(runs), ', '.join(v['versione'] for v in dati)))
