import json
from jinja2 import Environment, PackageLoader

from .calendar import DAY_LABEL


def _make_env() -> Environment:
    return Environment(loader=PackageLoader('cb', 'templates'), autoescape=False)


def render(config: dict, weeks: list, initial_state: dict, github_json_path: str = '') -> str:
    """Render the interactive course builder HTML template."""
    env = _make_env()
    template = env.get_template('course_builder.html.j2')

    course = config['course']
    meeting_days = config['schedule']['meeting_days']
    course_id = course['id']
    github = config.get('github', {})

    return template.render(
        course=course,
        storage_key=f"cb-{course_id}-v1",
        meeting_days=meeting_days,
        day_labels=[DAY_LABEL[d] for d in meeting_days],
        weeks_json=json.dumps(weeks),
        modules_json=json.dumps(config.get('modules', [])),
        meeting_days_json=json.dumps(meeting_days),
        initial_state_json=json.dumps(initial_state),
        github_owner=github.get('owner', ''),
        github_repo=github.get('repo', ''),
        github_branch=github.get('branch', 'main'),
        github_json_path=github_json_path,
    )


def render_static(config: dict, weeks: list, state: dict) -> str:
    """Render the read-only published course page."""
    env = _make_env()
    template = env.get_template('course_builder_static.html.j2')

    course = config['course']
    meeting_days = config['schedule']['meeting_days']

    return template.render(
        course=course,
        meeting_days=meeting_days,
        day_labels=[DAY_LABEL[d] for d in meeting_days],
        weeks_json=json.dumps(weeks),
        modules_json=json.dumps(state.get('modules', config.get('modules', []))),
        meeting_days_json=json.dumps(meeting_days),
        state_json=json.dumps(state),
    )
