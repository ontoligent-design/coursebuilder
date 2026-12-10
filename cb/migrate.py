import re
import click

_CELL_RE = re.compile(r'^(w\d+)-([a-z]+)$')
_DAY_ORDER = ['mon', 'tue', 'wed', 'thu', 'fri']


def extract_state(
    prior: dict,
    new_config: dict,
    weeks: list,
    remap: bool = True,
) -> dict:
    """Extract card state from a prior course JSON for use in a new course.

    If remap is True and meeting days match, attempt to remap card-to-cell
    assignments by week/day key (w01-mon -> w01-mon). Cards that exceed the
    new schedule length fall to the palette.

    If remap is False, or meeting days differ, all cards go to the palette.
    """
    prior_days = _meeting_days_from_state(prior)
    new_days = new_config['schedule']['meeting_days']

    if remap and prior_days != new_days:
        click.echo(
            f"Warning: meeting days don't match "
            f"({','.join(prior_days)} → {','.join(new_days)}). "
            f"All cards placed in palette. Use --no-remap to suppress this warning."
        )
        remap = False

    # Build new container skeleton
    containers: dict = {
        'palette': [], 'bin': [],
        'c-overview': [], 'c-resources': [], 'c-policies': [],
        'c-assignments': [], 'c-notes': [],
    }
    for w in weeks:
        if not w.get('recess'):
            for day in new_days:
                containers[f"{w['id']}-{day}"] = []

    # Regenerate card IDs from scratch
    old_cards = prior.get('cards', {})
    old_containers = prior.get('containers', {})

    new_cards: dict = {}
    old_to_new: dict = {}
    next_id = 1

    for old_id, old_card in old_cards.items():
        new_id = f"c{str(next_id).zfill(3)}"
        next_id += 1
        new_cards[new_id] = {
            'id':          new_id,
            'title':       old_card.get('title', ''),
            'type':        old_card.get('type', 'lecture'),
            'module':      old_card.get('module', ''),
            'description': old_card.get('description', ''),
            'url':         old_card.get('url', ''),
            'urlLabel':    old_card.get('urlLabel', ''),
        }
        old_to_new[old_id] = new_id

    def _remap(old_ids: list) -> list:
        return [old_to_new[oid] for oid in old_ids if oid in old_to_new]

    if remap:
        for key, old_ids in old_containers.items():
            if key == 'bin':
                continue
            if key == 'palette':
                containers['palette'].extend(_remap(old_ids))
            elif key in containers:
                containers[key] = _remap(old_ids)
            else:
                # Week beyond new schedule → palette
                containers['palette'].extend(_remap(old_ids))
    else:
        for key, old_ids in old_containers.items():
            if key != 'bin':
                containers['palette'].extend(_remap(old_ids))

    # Cell labels/notes are keyed by cell key (w01-wed); remap same as containers
    new_cell_keys = set(containers.keys()) - {'palette', 'bin'}
    new_week_ids  = {w['id'] for w in weeks if not w.get('recess')}

    old_cell_labels = prior.get('cellLabels', {})
    old_cell_notes  = prior.get('cellNotes',  {})
    old_week_notes  = prior.get('weekNotes',  {})

    if remap:
        cell_labels = {k: v for k, v in old_cell_labels.items() if k in new_cell_keys and v}
        cell_notes  = {k: v for k, v in old_cell_notes.items()  if k in new_cell_keys and v}
        week_notes  = {k: v for k, v in old_week_notes.items()  if k in new_week_ids  and v}
    else:
        cell_labels = {}
        cell_notes  = {}
        week_notes  = {}

    return {
        'cards':       new_cards,
        'containers':  containers,
        'cellLabels':  cell_labels,
        'cellNotes':   cell_notes,
        'weekNotes':   week_notes,
        'nextId':      next_id,
    }


def _meeting_days_from_state(prior: dict) -> list[str]:
    """Infer meeting days from the container keys of a prior course JSON."""
    days_seen = set()
    for key in prior.get('containers', {}):
        m = _CELL_RE.match(key)
        if m:
            days_seen.add(m.group(2))
    return [d for d in _DAY_ORDER if d in days_seen]
