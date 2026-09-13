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
# Tags are prefixed H (Hebrew), then:
#   V = verb:      HV{stem}{aspect}{person}{gender}{number}
#   N = noun:      HN{type}{gender}{number}{state}
#   A = adjective: HA{gender}{number}{state}
#   P = pronoun, R = preposition, C = conjunction, T = particle, D = adverb
#
# Compound tags: "HR/Ncbsa" — slash-separated prefix + main word; take the last.

_HB_STEM = {
    'q': 'Qal',      'Q': 'Qal',      'N': 'Niphal',  'P': 'Piel',
    'u': 'Pual',     'H': 'Hiphil',   'h': 'Hophal',  'D': 'Hithpael',
    't': 'Hithpael', 'o': 'Polel',    'O': 'Polal',   'r': 'Hithpolel',
    'f': 'Poel',     'F': 'Poal',     'e': 'Hithpoel',
}

_HB_ASPECT = {
    'p': 'Pf',        'q': 'wqtl',      'i': 'Impf',
    'w': 'wayyiqtol', 'a': 'Imp',       'r': 'Ptcp',
    's': 'Ptcp pass', 'f': 'Inf cs',    'x': 'Inf abs',
    'j': 'Juss',      'c': 'Cohort',
}

_HB_PERSON = {'1': '1st', '2': '2nd', '3': '3rd'}
_HB_GENDER = {'m': 'Masc', 'f': 'Fem', 'c': 'Com', 'b': 'Both'}
_HB_NUMBER = {'s': 'Sg', 'p': 'Pl', 'd': 'Du'}
_HB_STATE  = {'a': 'Abs', 'c': 'Cs', 'd': 'Det'}


def decode_hebrew(tag):
    """Decode a morphhb OSIS morph tag into a readable string."""
    if not tag:
        return ''

    # Compound tags encode prefix+word or word+suffix, e.g.:
    #   "HR/Ncfsa"     — preposition prefix + noun (show noun)
    #   "HVqrmsc/Sp1cs" — verb + pronominal suffix (show verb)
    #   "HC/To"        — conjunction + particle
    # Strategy: find the most informative (lexically richest) segment.
    # Priority: V > N > A > P > R/C/T/D  (verbs & nouns beat prefixes)
    segments = tag.split('/')

    POS_PRIORITY = {'V': 0, 'N': 1, 'A': 2, 'P': 3,
                    'R': 4, 'C': 4, 'T': 5, 'D': 5, 'S': 9}

    def _seg_priority(seg):
        if seg.startswith('H') and len(seg) > 1:
            return POS_PRIORITY.get(seg[1], 8)
        if len(seg) > 1 and seg[0] in POS_PRIORITY:
            # bare segment like "Ncfsa" — treat as H-stripped noun/verb/etc.
            return POS_PRIORITY.get(seg[0], 8)
        return 10  # single-letter prefix or unknown

    best = min(segments, key=_seg_priority)
    main_seg = best

    # Strip H prefix if present; bare segments (e.g. "Ncfsa") need no stripping
    if main_seg.startswith('H'):
        main_seg = main_seg[1:]

    tag = main_seg
    if not tag:
        return ''

    if not tag:
        return ''

    pos  = tag[0]
    rest = tag[1:]

    if   pos == 'V': return _decode_hebrew_verb(rest)
    elif pos == 'N': return _decode_hebrew_noun(rest)
    elif pos == 'A': return _decode_hebrew_adj(rest)
    elif pos == 'P': return _decode_hebrew_pronoun(rest)
    elif pos == 'R': return 'Prep'
    elif pos == 'C': return 'Conj'
    elif pos == 'T': return 'Particle'
    elif pos == 'D': return 'Adv'
    elif pos == 'S': return _decode_hebrew_suffix(rest)
    else:            return pos


def _decode_hebrew_verb(rest):
    """HV{stem}{aspect}{person}{gender}{number}"""
    if not rest:
        return 'Verb'

    stem   = _HB_STEM.get(rest[0], rest[0])
    aspect = _HB_ASPECT.get(rest[1], rest[1]) if len(rest) > 1 else ''
    parts  = ['Verb', stem, aspect]

    # Finite verbs: person + gender + number (indices 2-4)
    # Participles / infinitives may have gender + number but no person
    if len(rest) >= 5:
        person = _HB_PERSON.get(rest[2], '')
        gender = _HB_GENDER.get(rest[3], '')
        number = _HB_NUMBER.get(rest[4], '')
        parts += [p for p in [person, gender, number] if p]
    elif len(rest) >= 4:
        gender = _HB_GENDER.get(rest[2], '')
        number = _HB_NUMBER.get(rest[3], '')
        parts += [p for p in [gender, number] if p]

    return ' · '.join(p for p in parts if p)


def _decode_hebrew_noun(rest):
    """HN{type}{gender}{number}{state}  (type: c=common, p=proper)"""
    if not rest:
        return 'Noun'

    label = 'Noun' if rest[0] == 'c' else 'Proper'
    parts = [label]

    # rest[1]=gender, rest[2]=number, rest[3]=state
    if len(rest) >= 4:
        gender = _HB_GENDER.get(rest[1], '')
        number = _HB_NUMBER.get(rest[2], '')
        state  = _HB_STATE.get(rest[3], '')
        parts += [p for p in [gender, number, state] if p]
    elif len(rest) >= 3:
        gender = _HB_GENDER.get(rest[1], '')
        number = _HB_NUMBER.get(rest[2], '')
        parts += [p for p in [gender, number] if p]

    return ' · '.join(p for p in parts if p)


def _decode_hebrew_adj(rest):
    """HA{gender}{number}{state}"""
    if not rest:
        return 'Adj'

    parts = ['Adj']
    if len(rest) >= 3:
        gender = _HB_GENDER.get(rest[0], '')
        number = _HB_NUMBER.get(rest[1], '')
        state  = _HB_STATE.get(rest[2], '')
        parts += [p for p in [gender, number, state] if p]

    return ' · '.join(p for p in parts if p)


def _decode_hebrew_pronoun(rest):
    """HP{person}{gender}{number}"""
    parts = ['Pron']
    if len(rest) >= 3:
        person = _HB_PERSON.get(rest[0], '')
        gender = _HB_GENDER.get(rest[1], '')
        number = _HB_NUMBER.get(rest[2], '')
        parts += [p for p in [person, gender, number] if p]
    return ' · '.join(p for p in parts if p)


def _decode_hebrew_suffix(rest):
    """Pronominal suffix: HS{person}{gender}{number}"""
    parts = ['Suf']
    if len(rest) >= 3:
        person = _HB_PERSON.get(rest[0], '')
        gender = _HB_GENDER.get(rest[1], '')
        number = _HB_NUMBER.get(rest[2], '')
        parts += [p for p in [person, gender, number] if p]
    return ' · '.join(p for p in parts if p)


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
