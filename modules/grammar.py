"""
Decodes raw morphological grammar tags into human-readable labels.

Greek source:  TAGNT (STEPBible) — Robinson's morphology coding
Hebrew source: morphhb (openscriptures) — OSIS morphology coding

Public entry point:
    decode(tag, language) → str   e.g. "Verb · Aor · Act · Ind · 3rd Sg"
"""

# ── Greek (TAGNT / Robinson's Morphology) ─────────────────────────────────────
#
# Format:  POS[-MORPH1[-MORPH2]]
#
# Nouns / Adjectives / Articles / Pronouns:
#   {POS}-{Case}{Number}{Gender}         e.g. N-NSM, A-APF, T-DSN
#
# Verbs (finite):
#   V-{Tense}{Voice}{Mood}-{Person}{Number}   e.g. V-AAI-3S, V-PPI-1P
#
# Verbs (participle):
#   V-{Tense}{Voice}P-{Case}{Number}{Gender}  e.g. V-PAP-NSM, V-2AAP-GPM
#
# Verbs (infinitive):
#   V-{Tense}{Voice}N                         e.g. V-AAN, V-PPN

_GK_POS = {
    'N':    'Noun',     'V':    'Verb',     'A':    'Adj',
    'P':    'Pron',     'T':    'Article',  'CONJ': 'Conj',
    'PREP': 'Prep',     'ADV':  'Adv',      'PRT':  'Particle',
    'D':    'Dem',      'R':    'Rel',      'I':    'Interrog',
    'INJ':  'Interj',   'COND': 'Cond',     'F':    'Indef',
    'S':    'Poss',     'X':    'Indef',    'K':    'Corr',
    'C':    'Recip',    'Q':    'Indef',
}

_GK_CASE   = {'N': 'Nom', 'G': 'Gen', 'D': 'Dat', 'A': 'Acc', 'V': 'Voc'}
_GK_NUMBER = {'S': 'Sg',  'P': 'Pl'}
_GK_GENDER = {'M': 'Masc', 'F': 'Fem', 'N': 'Neut'}

_GK_TENSE  = {
    'P': 'Pres', 'I': 'Impf', 'F': 'Fut',
    'A': 'Aor',  'X': 'Pf',   'Y': 'Plpf',
    '2A': '2Aor', '2X': '2Pf', '2P': '2Plpf',
}
_GK_VOICE  = {
    'A': 'Act', 'M': 'Mid', 'P': 'Pass',
    'D': 'Dep', 'E': 'M/P', 'O': 'Pass',
}
_GK_MOOD   = {
    'I': 'Ind', 'S': 'Subj', 'O': 'Opt',
    'M': 'Imp', 'N': 'Inf',  'P': 'Ptcp',
}
_GK_PERSON = {'1': '1st', '2': '2nd', '3': '3rd'}


def decode_greek(tag):
    """Decode a TAGNT grammar tag into a readable string."""
    if not tag:
        return ''

    # Ignore manuscript-variant annotations that follow a space
    tag = tag.split()[0]

    segments = tag.split('-')
    pos_raw  = segments[0]

    # Invariant POS — no further morphology to decode
    if pos_raw in ('CONJ', 'PREP', 'ADV', 'PRT', 'INJ', 'COND'):
        return _GK_POS.get(pos_raw, pos_raw)

    pos_label = _GK_POS.get(pos_raw, pos_raw)

    if len(segments) < 2:
        return pos_label

    morph1 = segments[1]

    if pos_raw == 'V':
        morph2 = segments[2] if len(segments) > 2 else ''
        return _decode_greek_verb(morph1, morph2)
    else:
        return _decode_greek_nominal(pos_label, morph1)


def _decode_greek_nominal(pos_label, morph):
    """Case · Number · Gender for nouns, adjectives, articles, pronouns."""
    # morph is like 'NSM', 'APF', 'DSN'
    if len(morph) < 3:
        return pos_label
    case   = _GK_CASE.get(morph[0], '')
    number = _GK_NUMBER.get(morph[1], '')
    gender = _GK_GENDER.get(morph[2], '')
    parts  = [p for p in [pos_label, case, number, gender] if p]
    return ' · '.join(parts)


def _decode_greek_verb(morph1, morph2):
    """Tense · Voice · Mood (· Person Number for finite; · Case Number Gender for participles)."""
    # Parse tense — may be two chars for 2nd forms
    if morph1.startswith('2') and len(morph1) >= 3:
        tense_key = morph1[:2]
        rest      = morph1[2:]
    else:
        tense_key = morph1[0] if morph1 else ''
        rest      = morph1[1:]

    tense = _GK_TENSE.get(tense_key, tense_key)
    voice = _GK_VOICE.get(rest[0], '')        if rest       else ''
    mood  = _GK_MOOD.get(rest[1], rest[1])    if len(rest) > 1 else ''

    parts = ['Verb', tense, voice, mood]

    if mood == 'Ptcp' and morph2:
        # Participle: case + number + gender
        case   = _GK_CASE.get(morph2[0], '')          if morph2       else ''
        number = _GK_NUMBER.get(morph2[1], '')         if len(morph2) > 1 else ''
        gender = _GK_GENDER.get(morph2[2], '')         if len(morph2) > 2 else ''
        parts += [p for p in [case, number, gender] if p]
    elif mood == 'Inf':
        pass  # infinitive has no person/number
    elif morph2:
        # Finite verb: person + number
        person = _GK_PERSON.get(morph2[0], '') if morph2       else ''
        number = _GK_NUMBER.get(morph2[1], '') if len(morph2) > 1 else ''
        if person or number:
            parts.append(' '.join(p for p in [person, number] if p))

    return ' · '.join(p for p in parts if p)


# ── Hebrew (morphhb / OSIS morph codes) ───────────────────────────────────────
#
# Codes: https://hb.openscriptures.org/parsing/HebrewMorphologyCodes.html
# One language letter (H = Hebrew, A = Aramaic) starts the whole tag, then:
#   V = verb:      V{stem}{type}{person}{gender}{number}; participles have
#                  V{stem}{type}{gender}{number}{state}
#   N = noun:      N{type}{gender}{number}{state}
#   A = adjective: A{type}{gender}{number}{state}
#   P = pronoun:   P{type}{person}{gender}{number}
#   R = preposition, C = conjunction, T = particle, D = adverb, S = suffix
# Stem letters are case-sensitive (p = Piel, P = Pual) and differ in Aramaic.
#
# Compound tags: "HR/Ncbsa" — slash-separated prefix + main word + suffix.

_HB_STEM = {
    'q': 'Qal',       'N': 'Niphal',     'p': 'Piel',       'P': 'Pual',
    'h': 'Hiphil',    'H': 'Hophal',     't': 'Hithpael',   'o': 'Polel',
    'O': 'Polal',     'r': 'Hithpolel',  'm': 'Poel',       'M': 'Poal',
    'k': 'Palel',     'K': 'Pulal',      'Q': 'Qal pass',   'l': 'Pilpel',
    'L': 'Polpal',    'f': 'Hithpalpel', 'D': 'Nithpael',   'j': 'Pealal',
    'i': 'Pilel',     'u': 'Hothpaal',   'c': 'Tiphil',     'v': 'Hishtaphel',
    'w': 'Nithpalel', 'y': 'Nithpoel',   'z': 'Hithpoel',
}

_ARAMAIC_STEM = {
    'q': 'Peal',       'Q': 'Peil',       'u': 'Hithpeel',   'p': 'Pael',
    'P': 'Ithpaal',    'M': 'Hithpaal',   'a': 'Aphel',      'h': 'Haphel',
    's': 'Saphel',     'e': 'Shaphel',    'H': 'Hophal',     'i': 'Ithpeel',
    't': 'Hishtaphel', 'v': 'Ishtaphel',  'w': 'Hithaphel',  'o': 'Polel',
    'z': 'Ithpoel',    'r': 'Hithpolel',  'f': 'Hithpalpel', 'b': 'Hephal',
    'c': 'Tiphel',     'm': 'Poel',       'l': 'Palpel',     'L': 'Ithpalpel',
    'O': 'Ithpolel',   'G': 'Ittaphal',
}

_HB_ASPECT = {
    'p': 'Pf',        'q': 'wqtl',      'i': 'Impf',
    'w': 'wayyiqtol', 'h': 'Cohort',    'j': 'Juss',
    'v': 'Imp',       'r': 'Ptcp',      's': 'Ptcp pass',
    'a': 'Inf abs',   'c': 'Inf cs',
}

_HB_NOUN = {'c': 'Noun', 'g': 'Gentilic', 'p': 'Proper'}
_HB_ADJ  = {'a': 'Adj', 'c': 'Num', 'g': 'Gentilic', 'o': 'Ordinal'}

_HB_PERSON = {'1': '1st', '2': '2nd', '3': '3rd'}
_HB_GENDER = {'m': 'Masc', 'f': 'Fem', 'c': 'Com', 'b': 'Both'}
_HB_NUMBER = {'s': 'Sg', 'p': 'Pl', 'd': 'Du'}
_HB_STATE  = {'a': 'Abs', 'c': 'Cs', 'd': 'Det'}


# Which part of a compound tag to show: the word itself, not its prefix/suffix
_HB_PRIORITY = {'V': 0, 'N': 1, 'A': 2, 'P': 3, 'R': 4, 'C': 4, 'T': 5, 'D': 5, 'S': 9}


def decode_hebrew(tag):
    """Decode a morphhb OSIS morph tag (Hebrew or Aramaic) into a readable string."""
    if not tag or tag[0] not in 'HA':
        return ''
    stems = _ARAMAIC_STEM if tag[0] == 'A' else _HB_STEM
    segments = [s for s in tag[1:].split('/') if s]
    if not segments:
        return ''

    main = min(segments, key=lambda s: _HB_PRIORITY.get(s[0], 10))
    pos, rest = main[0], main[1:]

    if   pos == 'V': return _decode_hebrew_verb(rest, stems)
    elif pos == 'N': return _hebrew_parts(_HB_NOUN.get(rest[:1], 'Noun'), rest[1:])
    elif pos == 'A': return _hebrew_parts(_HB_ADJ.get(rest[:1], 'Adj'), rest[1:])
    elif pos == 'P': return _decode_hebrew_pronoun(rest)
    elif pos == 'R': return 'Prep'
    elif pos == 'C': return 'Conj'
    elif pos == 'T': return 'Particle'
    elif pos == 'D': return 'Adv'
    elif pos == 'S': return _decode_hebrew_suffix(rest)
    else:            return pos


def _hebrew_parts(label, rest):
    """label + {gender}{number}{state}"""
    tables = (_HB_GENDER, _HB_NUMBER, _HB_STATE)
    return ' · '.join([label] + [t[c] for t, c in zip(tables, rest) if c in t])


def _hebrew_pgn(rest):
    """{person}{gender}{number}; 'x' marks a value that doesn't apply"""
    tables = (_HB_PERSON, _HB_GENDER, _HB_NUMBER)
    return [t[c] for t, c in zip(tables, rest) if c in t]


def _decode_hebrew_verb(rest, stems=_HB_STEM):
    if not rest:
        return 'Verb'
    label = f"Verb · {stems.get(rest[0], rest[0])}"
    if len(rest) < 2:
        return label
    label += f" · {_HB_ASPECT.get(rest[1], rest[1])}"
    if rest[1] in 'rs':  # participles: gender, number, state
        return _hebrew_parts(label, rest[2:])
    return ' · '.join([label] + _hebrew_pgn(rest[2:]))


def _decode_hebrew_pronoun(rest):
    """P{type}{person}{gender}{number}"""
    return ' · '.join(['Pron'] + _hebrew_pgn(rest[1:]))


def _decode_hebrew_suffix(rest):
    """S{type}{person}{gender}{number}"""
    return ' · '.join(['Suf'] + _hebrew_pgn(rest[1:]))


# ── Public entry point ────────────────────────────────────────────────────────

def decode(tag, language):
    """Decode a raw grammar tag for the given language ('Greek' or 'Hebrew')."""
    if not tag:
        return ''
    if language == 'Greek':
        return decode_greek(tag)
    if language == 'Hebrew':
        return decode_hebrew(tag)
    return ''
