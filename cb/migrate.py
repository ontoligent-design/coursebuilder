import click
from typing import Any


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

    raise NotImplementedError


def _meeting_days_from_state(prior: dict) -> list[str]:
    """Infer meeting days from the container keys of a prior course JSON."""
    raise NotImplementedError
