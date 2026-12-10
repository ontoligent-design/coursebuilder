import csv
import http.server
import json
import re
import socket
import subprocess
import threading
import webbrowser
import click
from pathlib import Path

from .calendar import build_weeks, _parse_date
from .migrate import extract_state
from .render import render, render_static


@click.group()
def main():
    pass


def _resolve_config(config_path):
    p = Path(config_path) if config_path else Path('cb-config.yaml')
    if not p.exists():
        hint = ('Create cb-config.yaml or specify one with -f.'
                if str(p) == 'cb-config.yaml' else 'File not found.')
        raise click.ClickException(f"Config file '{p}' not found. {hint}")
    return p


# ── init ──────────────────────────────────────────────────────────────────────

@main.command()
@click.option('-f', '--file', 'config_path', default=None,
              type=click.Path(path_type=Path),
              help='Path to course YAML config (default: cb-config.yaml).')
@click.option('--cards', 'cards_path',
              type=click.Path(exists=True, path_type=Path), default=None,
              help='CSV file to pre-populate the card palette.')
@click.option('--from', 'from_path',
              type=click.Path(exists=True, path_type=Path), default=None,
              help='Prior course JSON to migrate cards from.')
@click.option('--no-remap', is_flag=True, default=False,
              help='Place all migrated cards in palette; skip schedule remap.')
@click.option('--force', is_flag=True, default=False,
              help='Overwrite output files if they already exist.')
@click.option('-o', '--output', 'output_path',
              type=click.Path(path_type=Path), default=None,
              help='Override output HTML filename (default: cb.html).')
def init(config_path, cards_path, from_path, no_remap, force, output_path):
    """Generate a new course builder HTML from a YAML config."""
    import yaml
    cfg_path = _resolve_config(config_path)
    with cfg_path.open() as f:
        config = yaml.safe_load(f)
    _validate_config(config)

    output     = output_path or Path('cb.html')
    state_file = Path('cb-state.json')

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

    github = config.get('github', {})
    github_json_path = str(state_file) if github else ''

    html = render(config=config, weeks=weeks, initial_state=initial_state,
                  github_json_path=github_json_path)
    output.write_text(html, encoding='utf-8')
    click.echo(f"Created: {output}")

    if not state_file.exists():
        state_file.write_text(json.dumps(initial_state, indent=2), encoding='utf-8')
        click.echo(f"Created: {state_file}")
    else:
        click.echo(f"Skipped: {state_file} (already exists — your work is safe)")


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
    containers: dict = {
        'palette': [], 'bin': [],
        'c-overview': [], 'c-resources': [], 'c-policies': [],
        'c-assignments': [], 'c-notes': [],
    }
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


# ── serve ─────────────────────────────────────────────────────────────────────

def _make_handler(html_path: Path, state_path: Path):
    # Read version from existing state file so server restarts don't trigger false conflicts
    try:
        _sv = [json.loads(state_path.read_text()).get('_v', 0)] if state_path.exists() else [0]
    except Exception:
        _sv = [0]

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path in ('/', '/cb.html'):
                data = html_path.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif self.path == '/state':
                try:
                    obj = json.loads(state_path.read_bytes()) if state_path.exists() else {}
                except Exception:
                    obj = {}
                obj['_v'] = _sv[0]
                data = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path == '/state':
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length)
                try:
                    data = json.loads(body)
                    if not isinstance(data.get('cards'), dict):
                        raise ValueError('Invalid state: missing cards dict')
                    client_v = data.pop('_v', None)
                    if client_v != _sv[0]:
                        self.send_response(409)
                        self.send_header('Content-Type', 'application/json')
                        self.end_headers()
                        self.wfile.write(json.dumps(
                            {'error': 'conflict', 'serverVersion': _sv[0]}
                        ).encode())
                        return
                    _sv[0] += 1
                    data['_v'] = _sv[0]
                    state_path.write_text(
                        json.dumps(data, indent=2, ensure_ascii=False),
                        encoding='utf-8',
                    )
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({'ok': True, 'version': _sv[0]}).encode())
                except (json.JSONDecodeError, ValueError) as exc:
                    self.send_response(400)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({'error': str(exc)}).encode())
            else:
                self.send_error(404)

        def log_message(self, fmt, *args):
            pass  # keep terminal clean

    return _Handler


@main.command()
@click.option('-f', '--file', 'config_path', default=None,
              type=click.Path(path_type=Path),
              help='Path to course YAML config (default: cb-config.yaml).')
@click.option('--port', default=8765, show_default=True,
              help='Port to listen on.')
@click.option('--no-open', is_flag=True, default=False,
              help='Do not open the browser automatically.')
def serve(config_path, port, no_open):
    """Start a local server for the course builder with auto-save to cb-state.json."""
    _resolve_config(config_path)

    html_path  = Path('cb.html')
    state_path = Path('cb-state.json')

    if not html_path.exists():
        raise click.ClickException(
            f"'{html_path}' not found. Run 'cb init' first."
        )

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('localhost', port))
        except OSError:
            raise click.ClickException(
                f"Port {port} is already in use. Try --port with a different value."
            )

    handler = _make_handler(html_path, state_path)
    server  = http.server.HTTPServer(('localhost', port), handler)
    url     = f'http://localhost:{port}/'

    click.echo(f"Course Builder running at {url}")
    click.echo(f"State file: {state_path}")
    click.echo("Press Ctrl+C to stop.\n")

    if not no_open:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        click.echo("\nServer stopped.")


# ── publish ───────────────────────────────────────────────────────────────────

@main.command()
@click.option('-f', '--file', 'config_path', default=None,
              type=click.Path(path_type=Path),
              help='Path to course YAML config (default: cb-config.yaml).')
@click.option('--state', 'state_path',
              type=click.Path(path_type=Path), default=None,
              help='Path to state JSON (default: cb-state.json).')
@click.option('--docs', 'docs_dir', default='docs',
              help='Destination directory (default: docs/).')
@click.option('--message', '-m', default=None,
              help='Git commit message (default: auto-generated).')
@click.option('--push', is_flag=True, default=False,
              help='Commit and push to remote after writing the file.')
def publish(config_path, state_path, docs_dir, message, push):
    """Generate a read-only published page and write it to docs/index.html."""
    import yaml
    cfg_path = _resolve_config(config_path)
    with cfg_path.open() as f:
        config = yaml.safe_load(f)
    _validate_config(config)

    course_id  = config['course']['id']
    state_file = Path(state_path) if state_path else Path('cb-state.json')

    if not state_file.exists():
        raise click.ClickException(
            f"State file '{state_file}' not found. "
            f"Run 'cb serve' to edit and auto-save, "
            f"or export from the browser using 'Save JSON' and place it here as cb-state.json."
        )

    state = json.loads(state_file.read_text(encoding='utf-8'))
    weeks = build_weeks(config['schedule'])

    out_dir = Path(docs_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / 'index.html'

    html = render_static(config=config, weeks=weeks, state=state)
    output.write_text(html, encoding='utf-8')
    click.echo(f"Published: {output}")

    if push:
        msg = message or f"Publish {course_id}"
        try:
            subprocess.run(['git', 'add', str(out_dir)], check=True)
            subprocess.run(['git', 'commit', '-m', msg], check=True)
            subprocess.run(['git', 'push'], check=True)
            click.echo("Pushed to remote.")
        except subprocess.CalledProcessError as e:
            raise click.ClickException(f"Git command failed: {e}")
