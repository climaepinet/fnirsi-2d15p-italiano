#!/usr/bin/env python3
"""Adatta la traduzione a una nuova versione del firmware 2D15P.

Uso:  python adatta.py RIFERIMENTO.bin NUOVO.bin USCITA.bin [--testi da_tradurre.json]

RIFERIMENTO e' un firmware originale gia' supportato, NUOVO quello originale appena uscito.
Ritrova da solo testi, puntatori e font. Se trova testi nuovi si ferma e scrive
da_tradurre.json: completa i campi "it" (null = lascia in cinese) e rilancia con --testi.
Se qualcosa non torna si ferma senza creare il firmware.

Il risultato va SEMPRE provato sullo strumento prima di pubblicarlo.
"""
import argparse, difflib, hashlib, json, pathlib, re, statistics, struct, sys

import patch_italiano as pi
from patch_italiano import Errore, applica, cinese, cstr, diretti, glyphs, unpack

APP = 0x1000                      # inizio del programma nel file, dopo l'header
ASCII = range(0x20, 0x7F)


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def header(d):
    """Controlla la struttura del file e restituisce la fine del programma."""
    if len(d) < 0x2000 or not d.startswith(b'APP_2D15P_'): raise Errore('non e\' un firmware FNIRSI 2D15P')
    off, size, last, foff, fsize, flast = *struct.unpack_from('<3I', d, 0x20), *struct.unpack_from('<3I', d, 0x4C)
    if off != APP or last != off + size - 1 or foff <= last or flast != foff + fsize - 1 or len(d) != foff + fsize:
        raise Errore('header diverso dal previsto: file incompleto o formato cambiato')
    if any(d[0x58:APP]): raise Errore('nell\'header ci sono campi nuovi (forse un codice di controllo): serve un\'analisi manuale')
    return off + size


def testo(b):
    """True se i byte sono un testo UTF-8 stampabile."""
    try: t = b.decode()
    except UnicodeDecodeError: return False
    return len(b) > 1 and all(c in '\r\n\t\x7f' or ord(c) >= 0x20 for c in t)


def stringhe(d, span):
    o = span[0]
    while o < span[1]:
        e = d.index(b'\0', o)
        if e > o: yield o, d[o:e]
        o = e + 1


def tutte(d, pat, a, b):
    o = d.find(pat, a, b)
    while o >= 0:
        yield o
        o = d.find(pat, o + 1, b)


def trova_span(rif, span, d, end):
    """Area dei testi: attorno ai testi noti che compaiono una volta sola."""
    hit = []
    for _, s in stringhe(rif, span):
        if len(s) >= 6:
            pos = list(tutte(d, b'\0' + s + b'\0', APP, end))
            if len(pos) == 1: hit.append((pos[0] + 1, len(s)))
    if len(hit) < 100: raise Errore('riconosciuti solo %d testi noti: versione troppo diversa' % len(hit))
    m = statistics.median(p for p, _ in hit)
    hit = [h for h in hit if abs(h[0] - m) < 0x4000]
    a, b = min(p for p, _ in hit), max(p + n + 1 for p, n in hit)
    while True:                                          # allarga ai testi confinanti
        s = d.rindex(b'\0', 0, a - 1) + 1
        if not testo(d[s:a - 1]): break
        a = s
    while b < end:
        e = d.index(b'\0', b)
        if not testo(d[b:e]): break
        b = e + 1
    return a, b, len(hit)


def trova_base(d, end, span):
    """Indirizzo di caricamento: quello con cui piu' parole puntano all'inizio di un testo."""
    parole = set(struct.unpack_from('<%dI' % ((end - APP) // 4), d, APP))
    inizi = [o for o, _ in stringhe(d, span)]
    voti = sorted(((sum(o + b in parole for o in inizi), b) for b in range(0, 0x200000, 0x800)), reverse=True)
    if voti[0][0] < 100 or voti[1][0] * 2 > voti[0][0]: raise Errore('indirizzo di caricamento non riconosciuto')
    return voti[0][1]


def trova_font(rif, prof, d, base, end):
    """Ogni font si riconosce dalle larghezze dei caratteri latini."""
    firma = lambda g: tuple(g.get(c) for c in ASCII)
    trovati = {}
    for o in range(APP, end - 20, 4):
        if u32(d, o) == 0x20 and u32(d, o + 8) == o + 20 + base and u32(d, o + 12) == 0 and d[o + 18:o + 20] == b'\3\0':
            trovati.setdefault(firma(glyphs(d, o, base)), []).append(o)
    out = {}
    for k, o in prof['font'].items():
        c = trovati.get(firma(glyphs(rif, o, prof['base'])), [])
        if len(c) != 1: raise Errore('font %s: trovate %d corrispondenze' % (k, len(c)))
        out[k] = c[0]
    return out


def trova_data(d, base, end, span):
    """Dati iniziali della RAM: voce (sorgente, 0x20000000, dimensione, decompressore)."""
    c = [(u32(d, o) - base, u32(d, o + 8)) for o in range(APP, end - 16, 4)
         if u32(d, o + 4) == 0x20000000 and span[1] <= u32(d, o) - base < end
         and 0 < u32(d, o + 8) < 0x40000 and APP <= u32(d, o + 12) - base < end]
    if len(c) != 1: raise Errore('dati iniziali della RAM: trovate %d corrispondenze' % len(c))
    try: unpack(d[:end], *c[0])
    except IndexError: raise Errore('i dati iniziali della RAM non si decomprimono')
    return c[0]


def puntatori(d, base, end, span):
    """[(posizione, testo puntato)] in ordine di posizione."""
    out = []
    for i in range(APP, end - 3, 4):
        t = u32(d, i) - base
        if span[0] <= t < span[1]: out.append((i, cstr(d, t)))
    return out


def letterali(d, fine):
    """Testi cinesi incorporati nel codice (allineati a 4 byte)."""
    for m in re.finditer(rb'(?:[\xe4-\xe9][\x80-\xbf]{2}){2,20}\0', d[:fine]):
        if m.start() >= APP and m.start() % 4 == 0: yield m.start(), m.group()[:-1].decode()


def adatta(rif, prof, d, versione, testi):
    """Restituisce (profilo, testi da tradurre, note)."""
    end = header(d)
    a, b, n = trova_span(rif, prof['span'], d, end)
    span = (a, b)
    base = trova_base(d, end, span)
    font = trova_font(rif, prof, d, base, end)
    data = trova_data(d, base, end, span)
    print('programma fino a %#x, indirizzo %#x, testi %#x-%#x (%d riconosciuti)' % (end, base, a, b, n))
    err, note = [], []

    # allinea le due sequenze di puntatori in base al testo a cui portano
    pr, pn = puntatori(rif, prof['base'], prof['app_end'], prof['span']), puntatori(d, base, end, span)
    mappa = {}
    for x, y, k in difflib.SequenceMatcher(None, [s for _, s in pr], [s for _, s in pn], autojunk=False).get_matching_blocks():
        for i in range(k): mappa[pr[x + i][0]] = pn[y + i][0]
    P = {}
    for o, (en, it, f, mx) in prof['p'].items():
        cn = cstr(rif, u32(rif, o) - prof['base']).decode()
        if o not in mappa: note.append('non piu\' presente: %s (%s)' % (cn, it)); continue
        if en and (en not in mappa or mappa[en] - mappa[o] != en - o):
            err.append('%s (%s): il testo inglese abbinato non e\' al suo posto' % (cn, it)); continue
        P[mappa[o]] = (mappa[en] if en else None, it, f, mx)
    tab = {}
    for nome, k in (('schede', 13), ('onde', 9)):        # le tabelle devono essere rimaste intere
        c, e = prof[nome]
        voci = [x + 4 * i for x in (c, e) for i in range(k)]
        if any(v not in mappa or mappa[v] - v != mappa.get(c, 0) - c for v in voci): err.append('la tabella "%s" e\' cambiata' % nome)
        else: tab[nome] = (mappa[c], mappa[e])

    # testi riscritti sul posto
    lett = dict(letterali(d, a))
    inplace = []
    for o, cn, it, slot, f, mx in prof['inplace']:
        if o < prof['span'][0]: pos = [x for x, t in lett.items() if t == cn]
        else: pos = [x + 1 for x in tutte(d, b'\0' + cn.encode() + b'\0', a - 1, b)]
        if len(pos) == 1: inplace.append((pos[0], cn, it, slot, f, mx))
        elif pos: err.append('%s (%s): trovato %d volte' % (cn, it, len(pos)))
        else: note.append('non piu\' presente: %s (%s)' % (cn, it))

    # tutto il cinese ancora raggiungibile e non tradotto
    noti = {s.decode() for _, s in stringhe(rif, prof['span']) if cinese(s.decode('utf-8', 'replace'))}
    usati = {cstr(rif, u32(rif, o) - prof['base']).decode() for o in prof['p']} | {x[1] for x in prof['inplace']}
    diagnostica = noti - usati                           # messaggi di guasto, lasciati in cinese da sempre
    fatti, ram, cod = {x[0] for x in inplace}, unpack(d, *data), diretti(d, base, end, span)
    nuovi = {}
    def nuovo(cn, dove, o): nuovi.setdefault(cn, []).append((dove, o))
    for i, (o, s) in enumerate(pn):
        t = s.decode('utf-8', 'replace')
        if cinese(t) and o not in P: nuovo(t, 'puntatore', o)
    for i in range(0, len(ram) - 3, 4):
        t = u32(ram, i) - base
        if a <= t < b and t not in fatti and cinese(cstr(d, t).decode('utf-8', 'replace')): nuovo(cstr(d, t).decode(), 'posto', t)
    for t in cod:
        s = cstr(d, t).decode('utf-8', 'replace')
        if cinese(s) and t not in fatti and not any(x.endswith(s) for x in diagnostica): nuovo(s, 'posto', t)
    vecchi = {t for _, t in letterali(rif, prof['span'][0])}
    for o, t in lett.items():
        if o not in fatti and (t not in vecchi or t in usati): nuovo(t, 'posto', o)

    for cn, dove in nuovi.items():
        for k, o in dove:
            if k == 'posto' and o >= a and d[o - 1]: err.append('richiamo ambiguo a meta\' di un testo: %s (%#x)' % (cn, o))
    if err: raise Errore('\n  '.join(err))

    G = {k: glyphs(d, o, base) for k, o in font.items()}
    memoria = {}
    for o, v in prof['p'].items(): memoria.setdefault(cstr(rif, u32(rif, o) - prof['base']).decode(), v[1:])
    for x in prof['inplace']: memoria.setdefault(x[1], (x[2], x[4], x[5]))
    lascia, manca, indice = list(prof['lascia']), {}, {o: i for i, (o, _) in enumerate(pn)}
    for cn, dove in nuovi.items():
        v = testi.get(cn)
        if v is not None and v.get('it', '') is None: lascia.append(cn); continue
        if not v or not v.get('it'):
            it, f, mx = memoria.get(cn, ('', 'M', None))
            voce = {'it': '', 'font': f, 'max': mx or sum(G[f].get(ord(c), 0) for c in cn)}
            if it: voce['suggerimento'] = it
            posti = [o for k, o in dove if k == 'posto']
            if posti: voce['byte_max'] = len(cn.encode())
            for k, o in dove:
                if k == 'puntatore':
                    i = indice[o]
                    voce['vicino_a'] = [s.decode('utf-8', 'replace') for _, s in pn[max(0, i - 3):i + 4]]; break
            manca[cn] = voce; continue
        if v['font'] not in font: err.append('%s: font sconosciuto %r' % (cn, v['font'])); continue
        for k, o in dove:
            if k == 'puntatore': P[o] = (None, v['it'], v['font'], v['max'])
            elif o not in {x[0] for x in inplace}: inplace.append((o, cn, v['it'], len(cn.encode()) + 1, v['font'], v['max']))
    if err: raise Errore('\n  '.join(err))
    q = dict(versione=versione, sha=hashlib.sha256(d).hexdigest(), base=base, app_end=end, font=font, p=P,
             inplace=inplace, data=data, span=span, lascia=lascia, **tab)
    return q, manca, note


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ('riferimento', 'nuovo', 'uscita'): ap.add_argument(x, type=pathlib.Path)
    ap.add_argument('--testi', type=pathlib.Path)
    arg = ap.parse_args()
    if arg.uscita.exists() and any(arg.uscita.samefile(x) for x in (arg.riferimento, arg.nuovo)):
        sys.exit('ERRORE: il file di uscita sovrascriverebbe un originale.')
    rif, d = arg.riferimento.read_bytes(), arg.nuovo.read_bytes()
    prof = pi.profili().get(hashlib.sha256(rif).hexdigest())
    if not prof: sys.exit('ERRORE: il riferimento non e\' un firmware originale supportato.')
    if hashlib.sha256(d).hexdigest() in pi.profili(): sys.exit('Versione gia\' supportata: usa patch_italiano.py.')
    m = re.search(r'V\d+(?:\.\d+)+', arg.nuovo.name)
    if not m: sys.exit('ERRORE: nel nome del nuovo file manca la versione (per esempio 2D15P_V2.8.0.1.bin).')
    testi = json.loads(arg.testi.read_text(encoding='utf-8')) if arg.testi else {}
    try:
        q, manca, note = adatta(rif, prof, d, m[0], testi)
        for x in note: print('NOTA:', x)
        if manca:
            f = arg.uscita.with_name('da_tradurre.json')
            if arg.testi: manca = {**testi, **manca}     # non perdere quanto gia' tradotto
            f.write_text(json.dumps(manca, ensure_ascii=False, indent=1), encoding='utf-8')
            sys.exit('FERMO: ci sono testi nuovi da tradurre. Completa %s e rilancia con --testi.' % f)
        out, n = applica(d, q)
    except (Errore, AssertionError) as e: sys.exit('FERMO, nessun firmware creato:\n  %s' % e)
    pi.VERSIONI.mkdir(exist_ok=True)
    f = pi.VERSIONI / (m[0] + '_' + q['sha'][:8] + '.json')
    f.write_text(json.dumps({**q, 'p': [[o, *v] for o, v in q['p'].items()]}, ensure_ascii=False, indent=1), encoding='utf-8')
    arg.uscita.write_bytes(out)
    print('OK: %s, %d byte modificati, SHA-256 %s\nProfilo: %s' % (m[0], n, hashlib.sha256(out).hexdigest(), f))
    print('ORA PROVALO SULLO STRUMENTO prima di pubblicarlo.')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
    main()
