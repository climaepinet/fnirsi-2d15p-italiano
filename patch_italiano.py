#!/usr/bin/env python3
"""Patch FNIRSI 2D15P: sostituisce il CINESE con l'ITALIANO (l'inglese resta).

Uso:  python patch_italiano.py ORIGINALE.bin USCITA.bin

Modifica solo testi e puntatori ai testi: nessuna istruzione, nessuna calibrazione,
nessun byte dell'FPGA. Dimensione e header del file restano identici.
Gli indirizzi qui sotto sono della V2.7.0.7; quelli delle altre versioni, creati da
adatta.py, stanno in versioni/*.json.
Niente lettere accentate: i font del firmware non le contengono (si usa l'apostrofo).
"""
import hashlib, json, pathlib, struct, sys

SHA = 'f35ff1a06f6b295d22b8982c58bb6fc8a02228ff8927e32790f21219e11433ae'
BASE = 0x11000                    # indirizzo flash = offset nel file + BASE
APP_END = 0x6B9C0
# font: S=piccolo, M=normale, L=pulsanti, XL=dialoghi grandi, T=titoli
FONT = {'S': 0x4BEEC, 'M': 0x4FEF0, 'L': 0x51DE8, 'XL': 0x5BC38, 'T': 0x5F8D0}

# offset puntatore cinese -> (offset puntatore inglese, italiano, font, larghezza max px o None)
P = {
 # messaggi
 0xAE34: (0xAE38, 'Attesa trigger...', 'M', 300),
 0xAE3C: (0xAE40, 'Attesa misura auto...', 'M', 300),
 0x10720: (0x10724, 'Avvia', 'M', 50),
 0x13828: (0x1382C, 'Pulisci', 'M', 50),
 0x1639C: (0x163A0, 'Eliminazione...', 'M', 300),
 0x163A4: (0x163A8, "Confermi l'eliminazione?", 'M', 300),
 0x17780: (0x17784, 'Generatore segnali', 'T', 220),
 0x19714: (0x19718, 'USB attivo: tocca lo schermo per uscire.', 'M', 300),
 0x199CC: (0x199D0, 'Salvato', 'M', 300),
 0x199D4: (0x199D8, 'Errore salvataggio', 'M', 300),
 0x199DC: (0x199E0, 'Salvataggio...', 'M', 300),
 0x1A388: (0x1A38C, 'Batteria scarica, spegnimento a breve', 'XL', 300),
 # trigger / canale
 0x48FB0: (0x48FBC, 'Auto', 'M', 34),
 0x48FB4: (0x48FC0, 'Norm', 'M', 34),
 0x48FB8: (0x48FC4, 'Sing', 'M', 34),
 0x48FC8: (0x48FD8, 'Mostra:', 'M', None),
 0x48FCC: (0x48FDC, 'Sonda:', 'M', None),
 0x48FD0: (0x48FE0, 'Lim. BW:', 'M', None),
 0x48FD4: (0x48FE4, 'Accopp.:', 'M', None),
 0x48FE8: (0x48FF0, 'Roll:', 'M', None),
 0x48FEC: (0x48FF4, 'Memoria:', 'M', None),
 0x48FF8: (0x49010, 'Lum. gr.:', 'M', None),
 0x48FFC: (0x49014, 'Griglia:', 'M', None),
 0x49000: (0x49018, 'T. colore:', 'M', None),
 0x49004: (0x4901C, 'Lum. onda:', 'M', None),
 0x49008: (0x49020, 'Tipo onda:', 'M', None),
 0x4900C: (0x49024, 'Persist.:', 'M', None),
 0x49028: (0x49038, 'Calcolo:', 'M', None),
 0x4902C: (0x4903C, 'Sorg. A:', 'M', None),
 0x49030: (0x49040, 'Operat.:', 'M', None),
 0x49034: (0x49044, 'Sorg. B:', 'M', None),
 0x49048: (0x49054, 'Seleziona', 'M', None),
 0x4904C: (0x49058, 'Sel. tutto', 'M', None),
 0x49050: (0x4905C, 'Elimina', 'M', None),
 0x49060: (0x49068, 'Prec.', 'M', 50),
 0x49064: (0x4906C, 'Succ.', 'M', 50),
 0x49070: (0x4907C, 'Canale:', 'M', None),
 0x49074: (0x49080, 'Modo:', 'M', None),
 0x49078: (0x49084, 'Fronte:', 'M', None),
 # schede impostazioni (devono stare in 2 righe)
 0x49088: (0x490BC, 'Oriz.', 'M', None),
 0x4908C: (0x490C0, 'Vert.', 'M', None),
 0x49090: (0x490C4, 'Trigger', 'M', None),
 0x49094: (0x490C8, 'Display', 'M', None),
 0x49098: (0x490CC, 'Misure', 'M', None),
 0x4909C: (0x490D0, 'Cursori', 'M', None),
 0x490A0: (0x490D4, 'Math', 'M', None),
 0x490A8: (0x490DC, 'Immagini', 'M', None),
 0x490AC: (0x490E0, 'Calibra', 'M', None),
 0x490B0: (0x490E4, 'USB', 'M', None),
 0x490B4: (0x490E8, 'Test tasti', 'M', None),
 0x490B8: (0x490EC, 'Impost.', 'M', None),
 # generatore
 0x490F0: (0x49114, 'Seno', 'M', None),
 0x490F4: (0x49118, 'Quadra', 'M', None),
 0x490F8: (0x4911C, 'Rampa', 'M', None),
 0x490FC: (0x49120, 'DC', 'M', None),
 0x49100: (0x49124, 'Rumore', 'M', None),
 0x49104: (0x49128, 'Semionda', 'M', None),
 0x49108: (0x4912C, 'Onda int.', 'M', None),
 0x4910C: (0x49130, 'Scala +', 'M', None),
 0x49110: (0x49134, 'Scala -', 'M', None),
 0x49138: (0x49148, 'Frequenza', 'L', None),
 0x4913C: (0x4914C, 'Ampiezza', 'L', None),
 0x49140: (0x49150, 'Duty', 'L', None),
 0x49144: (0x49154, 'Offset', 'L', None),
 # informazioni e impostazioni
 0x492C4: (0x492D4, 'Info dispositivo', 'M', 300),
 0x492C8: (0x492D8, 'Nome: oscilloscopio da banco 100M 2 canali', 'M', 300),
 0x492CC: (0x492DC, 'Modello: 2D15P', 'M', 300),
 0x492D0: (0x492E0, 'Versione', 'M', 300),
 0x492E4: (0x492FC, 'Lingua', 'M', 84),
 0x492E8: (0x49300, 'Volume', 'M', 84),
 0x492EC: (0x49304, "Luminosita'", 'M', 84),
 0x492F0: (0x49308, 'Autospegn.', 'M', 84),
 0x492F4: (0x4930C, 'Info', 'M', 84),
 0x492F8: (0x49310, 'Ripristino', 'M', 84),
 0x49314: (0x49318, 'Il ripristino annulla tutte le modifiche!', 'M', 277),
 0x4931C: (0x49320, 'OK', 'M', 50),
 0x49324: (0x49328, 'Scollega tutti i canali', 'M', 300),
 0x4932C: (0x49330, 'Calibrazione finita. Tocca per uscire.', 'M', 300),
 0x49334: (0x49338, 'Esci', 'L', 50),
 # multimetro
 0x4933C: (0x49380, 'Tensione DC', 'T', 220),
 0x49340: (0x49384, 'Tensione AC', 'T', 220),
 0x49344: (0x49388, 'Resistenza', 'T', 220),
 0x49348: (0x4938C, "Continuita'", 'T', 220),
 0x4934C: (0x49390, 'Diodo', 'T', 220),
 0x49350: (0x49394, 'Induttanza', 'T', 220),
 0x49354: (0x49398, "Capacita'", 'T', 220),
 0x49358: (0x4939C, 'Corrente DC mA', 'T', 220),
 0x4935C: (0x493A0, 'Corrente AC mA', 'T', 220),
 0x49360: (0x493A4, 'Corrente DC A', 'T', 220),
 0x49364: (0x493A8, 'Corrente AC A', 'T', 220),
 0x49368: (0x493AC, 'Temperatura', 'T', 220),
 0x4936C: (0x493B0, 'Frequenza', 'T', 220),
 0x49370: (0x493B4, 'NCV senza contatto', 'T', 220),
 0x49374: (0x493B8, 'Cerca fase', 'T', 220),
 0x49378: (0x493BC, 'Automatico', 'T', 220),
 0x4937C: (0x493C0, 'Autotest interno', 'T', 220),
 0x49440: (0x49448, 'MIN:', 'L', 55),
 0x49444: (0x4944C, 'MAX:', 'L', 55),
 0x49450: (0x49454, 'Annulla', 'M', 50),
 # misure automatiche
 0x494BC: (0x494F8, 'Tutte', 'M', 50),
 0x494C0: (0x494FC, 'Nessuna', 'M', 50),
 0x494C4: (0x49500, 'Frequenza', 'S', 71),
 0x494C8: (0x49504, 'Periodo', 'S', 71),
 0x494CC: (0x49508, 'Duty +', 'S', 71),
 0x494D0: (0x4950C, 'Duty -', 'S', 71),
 0x494D4: (0x49510, 'Largh. +', 'S', 71),
 0x494D8: (0x49514, 'Largh. -', 'S', 71),
 0x494DC: (0x49518, 'N. salite', 'S', 71),
 0x494E0: (0x4951C, 'N. discese', 'S', 71),
 0x494E4: (0x49520, 'Vrms', 'S', 71),
 0x494E8: (0x49524, 'Media', 'S', 71),
 0x494EC: (0x49528, 'Vp-p', 'S', 71),
 0x494F0: (0x4952C, 'Massimo', 'S', 71),
 0x494F4: (0x49530, 'Minimo', 'S', 71),
}

# testi letti direttamente dal codice: riscritti sul posto (offset, cinese, italiano, slot, font, px)
INPLACE = [
 (0x17000, '保存', 'Salva', 8, 'L', 47),
 (0x17018, '运行', 'Run', 8, 'L', 31),
 (0x17020, '菜单', 'Menu', 8, 'L', 42),
 (0x19400, '确认', 'OK', 8, 'T', 45),
 (0x6AA8B, '测量', 'Misura', 7, 'L', 47),
 (0x6A9E9, '中文', 'Italiano', 9, 'M', 84),   # invade lo slot successivo, liberato sotto
 # pulsanti a interruttore: i puntatori sono nei dati compressi (.data), quindi si riscrive il testo
 (0x6AF25, '开启', 'ON', 7, 'M', 50),          # Roll, Mostra, T. colore, Calcolo, X-Y, USB, Test tasti
 (0x6AE29, '关闭', 'OFF', 7, 'M', 50),         # idem + Lim. BW
 (0x6A95F, '交流', 'AC', 7, 'M', 50),          # Accopp.
 (0x6A966, '直流', 'DC', 7, 'M', 50),
 (0x6AA92, '矢量', 'Linee', 7, 'M', 50),       # Tipo onda
 (0x6B1A8, '点', 'Punti', 6, 'M', 50),         # invade lo slot successivo, liberato sotto
]
DATA = (0x6B720, 0x11E0)          # dati iniziali della RAM, compressi (offset, dimensione estratta)

SPAN = (0x69CC0, 0x6B31C)         # area delle stringhe dell'interfaccia

# forme brevi, usate solo se in un'altra versione manca lo spazio per quella normale
BREVI = {'Italiano': 'Ital.', 'Punti': 'Pti',
         'Batteria scarica, spegnimento a breve': 'Batteria scarica, spegnimento vicino'}

# ordine fisso di collocazione: senza, ogni esecuzione darebbe un file (e uno SHA-256) diverso
ORDINE = (
 'Nome: oscilloscopio da banco 100M 2 canali|Il ripristino annulla tutte le modifiche!|'
 'USB attivo: tocca lo schermo per uscire.|Calibrazione finita. Tocca per uscire.|'
 "Batteria scarica, spegnimento a breve|Confermi l'eliminazione?|"
 'Scollega tutti i canali|Attesa misura auto...|NCV senza contatto|Errore salvataggio|'
 'Generatore segnali|Attesa trigger...|Autotest interno|Info dispositivo|'
 'Eliminazione...|Modello: 2D15P|Salvataggio...|Corrente DC mA|Corrente AC mA|'
 "Corrente DC A|Corrente AC A|Tensione DC|Tensione AC|Temperatura|Continuita'|"
 "Luminosita'|Resistenza|Automatico|Lum. onda:|Cerca fase|Ripristino|Autospegn.|"
 'Sel. tutto|Induttanza|T. colore:|Tipo onda:|Test tasti|N. discese|Lum. gr.:|Onda int.|'
 "N. salite|Persist.:|Seleziona|Frequenza|Capacita'|Semionda|Accopp.:|Ampiezza|Largh. +|"
 'Sorg. B:|Largh. -|Lim. BW:|Versione|Immagini|Sorg. A:|Calcolo:|Operat.:|Memoria:|'
 'Griglia:|Display|Trigger|Cursori|Scala -|Fronte:|Annulla|Nessuna|Scala +|Canale:|'
 'Impost.|Pulisci|Elimina|Salvato|Calibra|Mostra:|Periodo|Massimo|Volume|Duty +|Offset|'
 'Sonda:|Minimo|Lingua|Quadra|Misure|Duty -|Rumore|Roll:|Succ.|Rampa|Prec.|Modo:|Tutte|'
 'Diodo|Vert.|Avvia|Oriz.|Media|Auto|MAX:|MIN:|Math|Vp-p|Vrms|Info|Norm|Seno|Esci|Duty|'
 'Sing|USB|DC|OK'
).split('|')


def cstr(d, o):
    return bytes(d[o:d.index(b'\0', o)])


def glyphs(d, cmap, base=BASE):
    """codepoint -> larghezza in pixel (i descrittori da 8 byte precedono la cmap)."""
    lst, n = struct.unpack_from('<I', d, cmap + 8)[0] - base, struct.unpack_from('<H', d, cmap + 16)[0]
    cps = struct.unpack_from('<%dH' % n, d, lst)
    return {c: struct.unpack_from('<I', d, cmap - 8 * (n - i))[0] >> 20 for i, c in enumerate(cps)}


def unpack(d, s, n):
    """Decompressore armlink (__decompress1), come nel firmware."""
    o = bytearray()
    while len(o) < n:
        t = d[s]; s += 1
        lit, run = t & 7, t >> 4
        if not lit: lit = d[s]; s += 1
        if not run: run = d[s]; s += 1
        o += d[s:s + lit - 1]; s += lit - 1
        if t & 8:
            back = d[s]; s += 1
            for _ in range(run + 2): o.append(o[-back])
        else: o += bytes(run)
    return bytes(o)


def cinese(t):
    return any(0x2E80 < ord(c) < 0xE000 for c in t)


def diretti(d, base, end, span):
    """offset stringa -> istruzioni MOVW/MOVT che la richiamano direttamente dal codice."""
    h = struct.unpack_from('<%dH' % (end // 2), d)
    imm = lambda a, b: (a & 15) << 12 | (a >> 10 & 1) << 11 | (b >> 12 & 7) << 8 | b & 255
    out = {}
    for i in range(0x800, len(h) - 1):
        if h[i] & 0xFBF0 != 0xF240 or h[i + 1] & 0x8000: continue
        for j in range(i + 1, min(i + 16, len(h) - 1)):
            if h[j] & 0xFBF0 == 0xF2C0 and not h[j + 1] & 0x8000 and (h[j + 1] ^ h[i + 1]) & 0xF00 == 0:
                t = (imm(h[j], h[j + 1]) << 16 | imm(h[i], h[i + 1])) - base
                # a meta' di un carattere e' una coincidenza, non un richiamo
                if span[0] <= t < span[1] and d[t] & 0xC0 != 0x80: out.setdefault(t, []).append(i * 2)
                break
    return out


# tutto cio' che cambia da una versione all'altra; 'schede' e 'onde': tabelle (cinese, inglese)
PROFILO = dict(versione='V2.7.0.7', sha=SHA, base=BASE, app_end=APP_END, font=FONT, p=P, inplace=INPLACE,
               data=DATA, span=SPAN, schede=(0x49088, 0x490BC), onde=(0x490F0, 0x49114), lascia=[])
VERSIONI = pathlib.Path(__file__).with_name('versioni')


class Errore(Exception):
    pass


def profili():
    out = {SHA: PROFILO}
    for f in sorted(VERSIONI.glob('*.json')):
        q = json.loads(f.read_text(encoding='utf-8'))
        q['p'] = {a: tuple(v) for a, *v in q['p']}
        out[q['sha']] = q
    return out


def applica(orig, prof):
    """Restituisce (firmware italiano, numero di byte modificati); Errore se un controllo non torna."""
    BASE, APP_END, FONT, P, INPLACE, DATA, SPAN = (prof[k] for k in ('base', 'app_end', 'font', 'p', 'inplace', 'data', 'span'))
    d = bytearray(orig)
    ptr = lambda o: struct.unpack_from('<I', orig, o)[0] - BASE
    G = {k: glyphs(orig, v, BASE) for k, v in FONT.items()}
    err = []

    def width(t, f):
        miss = [c for c in t if ord(c) not in G[f]]
        if miss:
            err.append('glifi mancanti in %s: %r %s' % (f, t, miss)); return 0
        return sum(G[f][ord(c)] for c in t)

    print('%-34s %-34s %4s %4s %4s %4s' % ('ITALIANO', 'INGLESE', 'IT', 'EN', 'CN', 'max'))
    for a, (en, it, f, mx) in P.items():
        cn_s, en_s = cstr(orig, ptr(a)).decode(), cstr(orig, ptr(en)).decode() if en else ''
        if not any(ord(c) > 0x2E80 for c in cn_s): err.append('%#x non e\' cinese: %r' % (a, cn_s))
        if any(ord(c) > 0x7E for c in en_s): err.append('%#x non e\' inglese: %r' % (en, en_s))
        w, we, wc = width(it, f), width(en_s, f), sum(G[f].get(ord(c), 0) for c in cn_s)
        flag = ''
        if mx and w > mx: err.append('troppo largo: %r %d>%d' % (it, w, mx)); flag = ' <<<'
        elif not mx and w > max(we, wc): flag = ' +%d' % (w - max(we, wc))
        if it.endswith(':') and w > 70: err.append('etichetta su due righe: %r' % it)
        if len(it) > max(len(en_s), len(cn_s.encode()), 18): err.append('troppo lungo: %r (%d byte)' % (it, len(it)))
        print('%-34s %-34s %4d %4d %4d %4s%s' % (it[:34], en_s[:34], w, we, wc, mx or '-', flag))
    for o, cn, it, slot, f, mx in INPLACE:
        if cstr(orig, o) != cn.encode(): err.append('%#x: atteso %s' % (o, cn))
        if len(it) + 1 > slot: err.append('slot pieno: ' + it)
        if o < SPAN[0] and any(orig[o + len(cn.encode()):o + slot]): err.append('%#x: dopo %s non c\'e\' spazio' % (o, cn))
        w = width(it, f)
        if w > mx: err.append('troppo largo: %r %d>%d' % (it, w, mx))
        print('%-34s %-34s %4d' % (it, '(sul posto)', w))

    # schede impostazioni: stessa impaginazione del firmware
    for lab, start, pad, gap, x0 in (('IT', prof['schede'][0], 12, 7, 14), ('EN', prof['schede'][1], 10, 5, 12), ('CN', prof['schede'][0], 12, 7, 14)):
        x, row, rows = x0, 0, [[]]
        for i in range(13):
            a = start + 4 * i
            t = P[a][1] if lab == 'IT' and a in P else cstr(orig, ptr(a)).decode()
            w = sum(G['M'].get(ord(c), 0) for c in t) + pad
            if x + w - pad > 392: x = x0; rows.append([])
            rows[-1].append('%s@%d-%d' % (t, x, x + w)); x += w + gap
        print('schede', lab, len(rows), 'righe:', rows)
        if lab == 'IT' and len(rows) > 2: err.append('le schede occupano piu\' di 2 righe')

    # pulsanti forme d'onda: a capo oltre 469 px, massimo 2 righe, schermo largo 480 px
    for lab, start, pad in (('IT', prof['onde'][0], 28), ('EN', prof['onde'][1], 16), ('CN', prof['onde'][0], 28)):
        x, rows = 10, [[]]
        for i in range(9):
            a = start + 4 * i
            t = P[a][1] if lab == 'IT' and a in P else cstr(orig, ptr(a)).decode()
            w = sum(G['M'].get(ord(c), 0) for c in t)
            if x + w > 469: x = 10; rows.append([])
            rows[-1].append('%s@%d-%d' % (t, x, x + w + pad))
            if lab == 'IT' and x + w + pad > 478: err.append('pulsante onda fuori schermo: ' + t)
            x += w + pad + 10
        print('onde', lab, len(rows), 'righe:', rows)
        if lab == 'IT' and len(rows) > 2: err.append('le onde occupano piu\' di 2 righe')

    # spazio liberato: solo stringhe cinesi i cui riferimenti vengono TUTTI spostati
    refs = {}
    for i in range(0x1000, APP_END - 3, 4):
        t = ptr(i)
        if SPAN[0] <= t < SPAN[1]: refs.setdefault(t, set()).add(i)
    keep = {o for o, *_ in INPLACE}
    dal_codice = diretti(orig, BASE, APP_END, SPAN)
    free = set()
    for a in P:
        o = ptr(a); e = orig.index(b'\0', o)
        while orig[o - 1]: o -= 1                       # risale all'inizio (stringhe con coda condivisa)
        if o in keep: continue
        users = {r for t, s in refs.items() if o <= t <= e for r in s}
        if any(o <= t <= e for t in dal_codice): err.append('%#x: testo usato anche dal codice: %s' % (o, cstr(orig, o).decode()))
        elif users <= set(P): free.update(range(o, e + 1))
    posto = []
    for o, cn, it, slot, f, mx in INPLACE:
        if o >= SPAN[0]:
            own = set(range(o, orig.index(b'\0', o) + 1))
            if not set(range(o, o + slot)) <= own | free:
                it, slot = BREVI.get(it, it), len(own)
                if len(it) + 1 > slot: err.append('%#x: non c\'e\' spazio per %r' % (o, it))
                else: print('FORMA BREVE:', it)
            free -= set(range(o, o + slot))
        posto.append((o, cn, it, slot, f, mx))
    INPLACE = posto
    for b in free: d[b] = 0
    for o, _, it, slot, _, _ in INPLACE: d[o:o + slot] = it.encode().ljust(slot, b'\0')

    runs, s = [], sorted(free)
    for b in s:
        if runs and runs[-1][1] == b: runs[-1][1] += 1
        else: runs.append([b, b + 1])
    place, testo = {}, {}
    # riusa le stringhe inglesi identiche, altrimenti best-fit nello spazio libero
    for t in sorted({v[1] for v in P.values()}, key=lambda t: (-len(t), ORDINE.index(t) if t in ORDINE else len(ORDINE), t)):
        same = [ptr(v[0]) for v in P.values() if v[0] and cstr(orig, ptr(v[0])) == t.encode()]
        if same: place[t] = same[0]; continue
        n = len(t) + 1
        fit = [r for r in runs if r[1] - r[0] >= n]
        if not fit and t in BREVI:
            testo[t] = BREVI[t]; n = len(testo[t]) + 1
            fit = [r for r in runs if r[1] - r[0] >= n]
            print('FORMA BREVE:', testo[t])
        if not fit: err.append('spazio esaurito per %r' % t); continue
        r = min(fit, key=lambda r: r[1] - r[0])
        place[t] = r[0]; d[r[0]:r[0] + n] = testo.get(t, t).encode() + b'\0'; r[0] += n
    print('spazio libero %d byte, avanzano %d' % (len(free), sum(b - a for a, b in runs)))
    if err: raise Errore('\n  '.join(err))
    for a, v in P.items(): struct.pack_into('<I', d, a, place[v[1]] + BASE)

    # verifica finale
    allowed = free | {a + k for a in P for k in range(4)} | {o + k for o, _, _, s, _, _ in INPLACE for k in range(s)}
    diff = [i for i in range(len(orig)) if orig[i] != d[i]]
    assert len(d) == len(orig) and set(diff) <= allowed
    for a, v in P.items(): assert cstr(d, struct.unpack_from('<I', d, a)[0] - BASE).decode() == testo.get(v[1], v[1])
    for o, _, it, *_ in INPLACE: assert cstr(d, o) == it.encode(), hex(o)
    for t, s in refs.items():                           # ogni altro testo resta identico
        for r in s - set(P):
            if t not in keep: assert cstr(d, t) == cstr(orig, t), hex(t)
    # nessun puntatore, nemmeno nei dati compressi, deve piu' portare a un testo cinese
    ram = unpack(d, *DATA)
    for nome, buf, a0 in (('flash', d, 0x1000), ('RAM', ram, 0)):
        for i in range(a0, min(len(buf), APP_END) - 3, 4):
            t = struct.unpack_from('<I', buf, i)[0] - BASE
            if SPAN[0] <= t < SPAN[1]:
                s = cstr(d, t).decode()
                assert not cinese(s) or s in prof['lascia'], (nome, hex(i), s)
                if nome == 'RAM': print('interruttori %#x: %s' % (0x20000000 + i, s))
    return bytes(d), len(diff)


def main(src, dst):
    orig = open(src, 'rb').read()
    prof = profili().get(hashlib.sha256(orig).hexdigest())
    if not prof:
        sys.exit('ERRORE: il file non e\' un firmware 2D15P originale tra quelli supportati. Nessuna modifica.')
    try: d, n = applica(orig, prof)
    except Errore as e: sys.exit('ERRORI:\n  %s' % e)
    open(dst, 'wb').write(d)
    print('OK: %s, %d byte modificati, SHA-256 %s' % (prof['versione'], n, hashlib.sha256(d).hexdigest()))


if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    main(sys.argv[1], sys.argv[2])
