import json
from jinja2 import Environment, PackageLoader, select_autoescape

from .calendar import DAY_LABEL


def render(config: dict, weeks: list, initial_state: dict) -> str:
    """Render the course builder HTML template."""
    env = Environment(
        loader=PackageLoader('cb', 'templates'),
        autoescape=False,
    )
    template = env.get_template('course_builder.html.j2')

    course = config['course']
    meeting_days = config['schedule']['meeting_days']
    course_id = course['id']

    return template.render(
        course=course,
        storage_key=f"cb-{course_id}-v1",
        meeting_days=meeting_days,
        day_labels=[DAY_LABEL[d] for d in meeting_days],
        weeks_json=json.dumps(weeks),
        modules_json=json.dumps(config.get('modules', [])),
        meeting_days_json=json.dumps(meeting_days),
        initial_state_json=json.dumps(initial_state),
    )
