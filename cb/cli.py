import csv
import json
import re
import click
from pathlib import Path

from .calendar import build_weeks, _parse_date
from .migrate import extract_state
from .render import render


@click.group()
def main():
    pass


@main.command()
@click.option('-f', '--file', 'config_path', required=True,
              type=click.Path(exists=True, path_type=Path),
              help='Path to course YAML config.')
@click.option('--cards', 'cards_path',
              type=click.Path(exists=True, path_type=Path), default=None,
              help='CSV file to pre-populate the card palette.')
@click.option('--from', 'from_path',
              type=click.Path(exists=True, path_type=Path), default=None,
              help='Prior course JSON to migrate cards from.')
@click.option('--no-remap', is_flag=True, default=False,
              help='Place all migrated cards in palette; skip schedule remap.')
@click.option('--force', is_flag=True, default=False,
              help='Overwrite output file if it already exists.')
@click.option('-o', '--output', 'output_path',
              type=click.Path(path_type=Path), default=None,
              help='Override output filename.')
def init(config_path, cards_path, from_path, no_remap, force, output_path):
    """Generate a new course builder HTML from a YAML config."""
    import yaml
    with config_path.open() as f:
        config = yaml.safe_load(f)
    _validate_config(config)

    course_id = config['course']['id']
    output = output_path or Path(
        config.get('output', {}).get('filename') or f'{course_id}.html'
    )

    if output.exists() and not force:
        raise click.ClickException(
            f"'{output}' already exists. Use --force to overwrite, "
            f"or run from a new directory."
        )

    weeks        = build_weeks(config['schedule'])
    meeting_days = config['schedule']['meeting_days']

    if from_path:
        prior = json.loads(from_path.read_text())
        initial_state = extract_state(
            prior=prior,
            new_config=config,
            weeks=weeks,
            remap=(not no_remap),
        )
    else:
        initial_state = _empty_state(weeks, meeting_days)

    if cards_path:
        _import_csv(cards_path, initial_state)

    html = render(config=config, weeks=weeks, initial_state=initial_state)
    output.write_text(html, encoding='utf-8')
    click.echo(f"Created: {output}")


# ── Validation ────────────────────────────────────────────────────────────────

_VALID_DAYS = {'mon', 'tue', 'wed', 'thu', 'fri'}
_DAY_CORRECTIONS = {
    'monday': 'mon', 'tuesday': 'tue', 'wednesday': 'wed',
    'thursday': 'thu', 'friday': 'fri',
    'mo': 'mon', 'tu': 'tue', 'we': 'wed', 'th': 'thu', 'fr': 'fri',
    'tues': 'tue', 'thurs': 'thu', 'thur': 'thu',
}


def _validate_config(config: dict) -> None:
    for key in ('course', 'schedule'):
        if key not in config:
            raise click.ClickException(f"Missing required config section: '{key}'")

    course = config['course']
    for key in ('id', 'title', 'code', 'semester'):
        if key not in course:
            raise click.ClickException(f"Missing required field: 'course.{key}'")

    if not re.match(r'^[A-Za-z0-9_-]+$', course['id']):
        raise click.ClickException(
            f"course.id '{course['id']}' must contain only letters, "
            f"numbers, hyphens, and underscores."
        )

    sched = config['schedule']
    for key in ('meeting_days', 'start_date', 'end_date'):
        if key not in sched:
            raise click.ClickException(f"Missing required field: 'schedule.{key}'")

    if not sched['meeting_days']:
        raise click.ClickException("schedule.meeting_days must contain at least one day.")

    for day in sched['meeting_days']:
        if day not in _VALID_DAYS:
            suggestion = _DAY_CORRECTIONS.get(day.lower(), '')
            msg = f"Unknown meeting day '{day}'"
            if suggestion:
                msg += f" — did you mean '{suggestion}'?"
            raise click.ClickException(msg)

    start = _parse_date(sched['start_date'])
    end   = _parse_date(sched['end_date'])
    if start >= end:
        raise click.ClickException(
            f"schedule.start_date ({start}) must be before schedule.end_date ({end})."
        )

    parsed_recesses = []
    for r in sched.get('recesses', []):
        rs, re_ = _parse_date(r['start']), _parse_date(r['end'])
        if rs > re_:
            raise click.ClickException(
                f"Recess start ({rs}) must be before or equal to its end ({re_})."
            )
        if rs < start or re_ > end:
            raise click.ClickException(
                f"Recess {rs}–{re_} falls outside the semester range ({start}–{end})."
            )
        parsed_recesses.append((rs, re_))

    for i, (s1, e1) in enumerate(parsed_recesses):
        for s2, e2 in parsed_recesses[i + 1:]:
            if s1 <= e2 and s2 <= e1:
                raise click.ClickException(
                    f"Recesses overlap: {s1}–{e1} and {s2}–{e2}."
                )

    for h in sched.get('holidays', []):
        hd = _parse_date(h['date'])
        if hd < start or hd > end:
            raise click.ClickException(
                f"Holiday '{h.get('label', hd)}' ({hd}) falls outside "
                f"the semester range ({start}–{end})."
            )


# ── State helpers ─────────────────────────────────────────────────────────────

def _empty_state(weeks: list, meeting_days: list) -> dict:
    containers: dict = {'palette': [], 'bin': []}
    for w in weeks:
        if not w.get('recess'):
            for day in meeting_days:
                containers[f"{w['id']}-{day}"] = []
    return {'cards': {}, 'containers': containers, 'nextId': 1}


def _import_csv(path: Path, state: dict) -> None:
    cards      = state['cards']
    containers = state['containers']
    next_id    = state['nextId']

    existing_urls   = {c['url'].strip() for c in cards.values() if c.get('url', '').strip()}
    existing_titles = {c['title'].strip().lower() for c in cards.values()}

    imported = skipped = 0

    with path.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):
            title = (row.get('title') or '').strip()
            url   = (row.get('url')   or '').strip()

            if not title:
                click.echo(f"Warning: row {row_num} skipped — missing title.")
                skipped += 1
                continue
            if url and url in existing_urls:
                skipped += 1
                continue
            if not url and title.lower() in existing_titles:
                skipped += 1
                continue

            card_id = f"c{str(next_id).zfill(3)}"
            next_id += 1
            cards[card_id] = {
                'id':          card_id,
                'title':       title,
                'type':        (row.get('type') or 'lecture').strip(),
                'module':      (row.get('module') or '').strip(),
                'description': (row.get('description') or '').strip(),
                'url':         url,
                'urlLabel':    (row.get('url_label') or row.get('urlLabel') or '').strip(),
            }
            containers['palette'].append(card_id)
            if url:
                existing_urls.add(url)
            existing_titles.add(title.lower())
            imported += 1

    state['nextId'] = next_id
    msg = f"Cards: imported {imported}"
    if skipped:
        msg += f", skipped {skipped} duplicate{'s' if skipped != 1 else ''}"
    click.echo(msg)
